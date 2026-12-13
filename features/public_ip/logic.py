"""Public IP and leak check, the part without Qt.

Three questions, one outside connection:

- **Your public IP** (and country): the one outside connection, https://1.1.1.1/cdn-cgi/trace (Cloudflare, the owner's
  choice, 12 December 2026). It sees the public IP address, the time and the program name "Health-Multitool"; it answers
  with ``ip=``, ``loc=`` (country code) and ``warp=`` (whether Cloudflare's own tunnel is on). Nothing else is sent and
  nothing is saved.
- **Does a VPN look on?** Asked of this computer's routing table (``platform.route_to``): the path to that same service
  leaves through a tunnel adapter. A VPN that only carries some traffic cannot be seen this way, and the page says so.
- **Do DNS questions leave through the VPN?** Also from the routing table: for each DNS server the computer uses, which
  adapter its questions would leave through. A server reached through the normal connection while a VPN is on is a "DNS
  leak": the internet provider can see the names of the sites visited. Nothing is sent to find this out.

``run`` is what a background job calls.
"""
from __future__ import annotations

import ipaddress
import socket
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

from core.install import USER_AGENT
from core.platform import ROUTE_LOCAL, ROUTE_NORMAL, ROUTE_VPN, Unavailable
from core.verdict import Status, Verdict

from . import texts

SERVICE_HOST = '1.1.1.1'                            # Cloudflare; the path to it is the path of the check itself
SERVICE_URL = f'https://{SERVICE_HOST}/cdn-cgi/trace'
TIMEOUT = 6.0                                       # seconds the service gets to answer
MAX_DNS_SERVERS = 8                                 # the computer's own DNS servers that are looked at
ROUTE_UNKNOWN = 'unknown'                           # the computer cannot say (an IPv6 server on Windows…)


@dataclass(frozen=True)
class Outside:
    """What the service said about the connection that asked."""
    ip: str
    country: str = ''                               # two-letter code, '' when not given
    warp: str = ''                                  # 'off', 'on', 'plus' or ''


class ServiceProblem(Exception):
    """The service could not be asked or answered oddly; ``code`` is a key of ``texts.FETCH_ERRORS``."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Row:
    key: str                                        # 'ip', 'vpn', 'dns'
    name: str
    value: str
    detail: str
    verdict: Verdict


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    rows: tuple[Row, ...]


# ---------- the outside service ----------

def fetch(url: str = SERVICE_URL, timeout: float = TIMEOUT, opener=urllib.request.urlopen) -> str:
    """The service's answer as text. Raises ServiceProblem with a plain code when it cannot be reached."""
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with opener(request, timeout=timeout) as answer:
            return answer.read(8192).decode('utf-8', 'replace')
    except urllib.error.HTTPError:
        raise ServiceProblem('refused') from None
    except (TimeoutError, socket.timeout):
        raise ServiceProblem('timeout') from None
    except urllib.error.URLError as error:
        reason = error.reason
        if isinstance(reason, (TimeoutError, socket.timeout)):
            raise ServiceProblem('timeout') from None
        raise ServiceProblem('secure' if isinstance(reason, ssl.SSLError) else 'offline') from None
    except (OSError, ValueError):
        raise ServiceProblem('offline') from None


def parse_trace(text: str) -> Outside:
    """The ``key=value`` lines of the service's answer. Raises ServiceProblem('bad_answer') without a valid ``ip``."""
    fields = {}
    for line in text.splitlines():
        key, _, value = line.partition('=')
        if key and _:
            fields[key.strip()] = value.strip()
    try:
        ip = str(ipaddress.ip_address(fields.get('ip', '')))
    except ValueError:
        raise ServiceProblem('bad_answer') from None
    country = fields.get('loc', '')
    warp = fields.get('warp', '')
    return Outside(ip, country if len(country) == 2 and country.isalpha() else '',
                   warp if warp in ('off', 'on', 'plus') else '')


# ---------- this computer's side ----------

def route_of(system, address: str) -> str:
    """ROUTE_VPN / ROUTE_NORMAL / ROUTE_LOCAL, or ROUTE_UNKNOWN when the computer cannot say."""
    found = system.route_to(address)
    return ROUTE_UNKNOWN if isinstance(found, Unavailable) else found


def dns_routes(system) -> list[tuple[str, str]]:
    """(address, route) of each DNS server the computer uses."""
    found = system.dns_servers()
    if isinstance(found, Unavailable):
        return []
    return [(address, route_of(system, address)) for address in found[:MAX_DNS_SERVERS]]


# ---------- judging ----------

def _vpn_row(route: str, warp: bool) -> tuple[Row, bool | None]:
    """The VPN row, and whether a VPN looks on (None = cannot tell)."""
    if route == ROUTE_VPN:
        return Row('vpn', texts.NAMES['vpn'], texts.VPN_ON, texts.VPN_ON_DETAIL, Verdict(Status.GOOD, texts.OK)), True
    if warp:
        return Row('vpn', texts.NAMES['vpn'], texts.VPN_ON, texts.VPN_WARP_DETAIL, Verdict(Status.GOOD, texts.OK)), True
    if route == ROUTE_UNKNOWN:
        return (Row('vpn', texts.NAMES['vpn'], texts.VPN_UNKNOWN, texts.VPN_UNKNOWN_DETAIL,
                    Verdict(Status.LIMITED, texts.VPN_UNKNOWN_DETAIL)), None)
    return Row('vpn', texts.NAMES['vpn'], texts.VPN_OFF, texts.VPN_OFF_DETAIL, Verdict(Status.GOOD, texts.OK)), False


def _dns_row(vpn: bool | None, tunnel: bool, routes) -> tuple[Row, tuple[str, ...]]:
    """The DNS row, and the servers that leak (reached outside the VPN while one is on). ``tunnel`` = the VPN is seen
    in the routing table (a VPN that is only Cloudflare's WARP handles DNS inside its own software: not seen)."""
    name = texts.NAMES['dns']
    lines = '\n'.join(texts.SERVER_LINE.format(address=address, route=texts.ROUTES[route]) for address, route in routes)
    if not routes:
        return Row('dns', name, texts.DNS_UNSURE, texts.NO_DNS, Verdict(Status.LIMITED, texts.NO_DNS)), ()
    if vpn is None:
        return Row('dns', name, texts.DNS_UNSURE, lines, Verdict(Status.LIMITED, texts.DNS_NEEDS_VPN_STATE)), ()
    if not vpn:
        return Row('dns', name, texts.DNS_NO_VPN, lines, Verdict(Status.GOOD, texts.OK)), ()
    if not tunnel:
        return Row('dns', name, texts.DNS_UNSURE, lines, Verdict(Status.LIMITED, texts.DNS_WARP)), ()
    leaking = tuple(address for address, route in routes if route == ROUTE_NORMAL)
    if leaking:
        return Row('dns', name, texts.DNS_OUTSIDE, lines, Verdict(Status.WARNING, texts.DNS_LEAK_SHORT)), leaking
    if any(route != ROUTE_VPN for _, route in routes):
        return Row('dns', name, texts.DNS_UNSURE, lines, Verdict(Status.LIMITED, texts.DNS_UNSURE_WHY)), ()
    return Row('dns', name, texts.DNS_THROUGH_VPN, lines, Verdict(Status.GOOD, texts.OK)), ()


def _ip_row(outside: Outside | None, problem: str) -> Row:
    name = texts.NAMES['ip']
    if outside is None:
        reason = texts.FETCH_ERRORS[problem]
        return Row('ip', name, texts.NOT_READ, '', Verdict(Status.WARNING, reason))
    parts = []
    if outside.country:
        parts.append(texts.COUNTRY.format(country=outside.country))
    if outside.warp in ('on', 'plus'):
        parts.append(texts.WARP_ON)
    return Row('ip', name, outside.ip, ' · '.join(parts), Verdict(Status.GOOD, texts.OK))


def judge(outside: Outside | None, problem: str, vpn_route: str, routes) -> Result:
    """Rows and the verdict from what the service said (``outside``, or None with the ``problem`` code), the route of
    the check itself (``vpn_route``) and the DNS servers' routes."""
    warp = bool(outside and outside.warp in ('on', 'plus'))
    vpn_row, vpn = _vpn_row(vpn_route, warp)
    dns_row, leaking = _dns_row(vpn, vpn_route == ROUTE_VPN, routes)
    ip_row = _ip_row(outside, problem)
    rows = (ip_row, vpn_row, dns_row)
    if leaking:
        text = texts.DNS_LEAK.format(count=len(leaking), servers=', '.join(leaking))
        return Result(Verdict(Status.WARNING, text), rows)
    if outside is None:
        return Result(Verdict(Status.WARNING, texts.FETCH_ERRORS[problem]), rows)
    ip = outside.ip
    if vpn is None:
        return Result(Verdict(Status.LIMITED, texts.SUMMARY_UNKNOWN.format(ip=ip)), rows)
    if not vpn:
        return Result(Verdict(Status.GOOD, texts.SUMMARY_NO_VPN.format(ip=ip)), rows)
    if dns_row.verdict.status == Status.LIMITED:
        return Result(Verdict(Status.LIMITED, texts.SUMMARY_VPN_UNSURE.format(ip=ip)), rows)
    return Result(Verdict(Status.GOOD, texts.SUMMARY_VPN_GOOD.format(ip=ip)), rows)


# ---------- the whole job ----------

def run(system, *, check=None, get=None) -> Result:
    """Read this computer's side, ask the service, judge. ``check()`` may raise Cancelled; ``get`` is the function that
    asks the service (``fetch`` unless a test gives a fake: tests never connect)."""
    vpn_route = route_of(system, SERVICE_HOST)
    routes = dns_routes(system)
    if check:
        check()
    outside, problem = None, ''
    try:
        outside = parse_trace((get or fetch)())
    except ServiceProblem as error:
        problem = error.code
    if check:
        check()
    return judge(outside, problem, vpn_route, routes)
