"""M11 safe fixes: the part of the platform layer that may CHANGE something (the DNS cache, the DNS setting, the
network address). Everything here is shared by Windows and Mac and runs no program itself:

- the data types (``NetworkTarget``: the adapter / network service the internet goes through; ``DnsSetting``: its
  DNS servers per family, ``None`` = automatic, from the router),
- the reason codes a fix can come back with (``Unavailable(reason)``),
- strict checks for every value that may ever reach a command line (``parse_server``, ``usable_server``,
  ``checked_servers``), and
- ``NetworkFixes``, the interface each OS backend implements (``netconfig_windows.WindowsFixes``,
  ``netconfig_mac.MacFixes``). Tools never call it directly: only ``core.fixes.engine`` does, after the owner
  confirmed (docs/FIXES.md).

Safety rules every backend follows: build each command from a fixed template whose only variable parts are values
checked here (addresses re-checked right before the command is built, adapter numbers / names taken from the system's
own list); never a shell with built strings; programs by their full system path, never found on PATH; admin rights
only through the OS's own prompt, for that one command; a value the app can't read back exactly makes it refuse to
change anything (it could not put it back).
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

from . import NO_GATEWAY, NOT_SUPPORTED, Unavailable      # noqa: F401  (re-exported for the fixes)

# Reason codes (Unavailable.reason) of the fixes; core.fixes.texts has a plain sentence for each.
ADMIN_DECLINED = 'admin_declined'           # the owner said no to (or closed) the system's admin prompt
COMMAND_FAILED = 'command_failed'           # the system's command ran but reported a failure
TIMED_OUT = 'timed_out'                     # the command did not finish in time: whether it changed something is unknown
TARGET_GONE = 'target_gone'                 # the network adapter / service is not there any more
VPN_ACTIVE = 'vpn_active'                   # the internet goes through a VPN, which manages DNS itself
NOT_DHCP = 'not_dhcp'                       # the address is set by hand, so there is no lease to renew
DNS_UNREADABLE = 'dns_unreadable'           # the current DNS setting could not be read exactly (so it can't be put back)

# What a fix needs, per OS (``NetworkFixes.admin``): no prompt, Windows' UAC prompt, the Mac's password prompt.
ADMIN_NONE, ADMIN_UAC, ADMIN_MAC = 'none', 'uac', 'mac'

_ADDRESS_CHARS = re.compile(r'^[0-9A-Fa-f:.]{2,45}\Z')


@dataclass(frozen=True)
class NetworkTarget:
    """The adapter (Windows) or network service (Mac) the internet goes through.

    ``device``: Windows the interface number (digits), Mac the interface name ('en0'): read from the system now.
    ``name``: Windows the connection's name ('Ethernet', shown only, never in a command); Mac the network service
    name ('Wi-Fi'), used in commands only after it was found again in the system's own list.
    ``key``: what finds it again later, even after a restart: Windows the adapter's GUID, Mac the service name.
    ``dhcp``: it gets its address from the router. ``ipv6``: it has IPv6 on (Windows sets IPv6 DNS only then)."""
    device: str
    name: str
    key: str
    dhcp: bool = True
    ipv6: bool = False


@dataclass(frozen=True)
class DnsSetting:
    """The DNS servers set on one adapter. Per family (IPv4, IPv6): ``None`` = automatic (the router's), else the
    servers set by hand, first one first. ``from_router``: the servers the router gives now (shown only; not part of
    the setting, so not compared)."""
    ipv4: tuple[str, ...] | None = None
    ipv6: tuple[str, ...] | None = None
    from_router: tuple[str, ...] = field(default=(), compare=False)

    @property
    def automatic(self) -> bool:
        return self.ipv4 is None and self.ipv6 is None

    def servers(self) -> tuple[str, ...]:
        """Every server set by hand, IPv4 first."""
        return tuple(self.ipv4 or ()) + tuple(self.ipv6 or ())

    def as_dict(self) -> dict:
        return {'ipv4': list(self.ipv4) if self.ipv4 is not None else None,
                'ipv6': list(self.ipv6) if self.ipv6 is not None else None}

    @staticmethod
    def from_dict(data) -> DnsSetting:
        """From the undo journal (a file the app does not trust): every address checked again; ValueError if not."""
        if not isinstance(data, dict):
            raise ValueError('not a DNS setting')

        def family(value, version):
            if value is None:
                return None
            if not isinstance(value, list) or len(value) > 8:
                raise ValueError('not a server list')
            servers = tuple(parse_server(item) for item in value)
            if any(ipaddress.ip_address(item).version != version for item in servers):
                raise ValueError('wrong address family')
            return servers
        return DnsSetting(family(data.get('ipv4'), 4), family(data.get('ipv6'), 6))


def parse_server(text) -> str:
    """Any valid IPv4 / IPv6 address (no zone, no brackets, no spaces) in its standard form; ValueError if not.
    Used for what the system reports and for what the app puts back."""
    if not isinstance(text, str) or not _ADDRESS_CHARS.match(text):
        raise ValueError('not an address')
    address = ipaddress.ip_address(text)            # raises ValueError (also for leading zeros in IPv4)
    return str(address)


# Why a typed address is refused (core.fixes.texts.BAD_ADDRESS has the words).
EMPTY, NOT_AN_ADDRESS, NOT_USABLE = 'empty', 'not_an_address', 'not_usable'


def usable_server(text: str) -> str:
    """An address the owner typed for a DNS server, in its standard form; ValueError(EMPTY / NOT_AN_ADDRESS /
    NOT_USABLE) when it can't be one. Strict: surrounding spaces are allowed, anything else that is not part of an
    address (spaces inside, ';', '%zone', brackets, names) is refused; so are addresses no DNS server can have (this
    computer itself, 0.0.0.0, multicast, link-local, reserved (which includes 255.255.255.255), IPv4 written as
    IPv6)."""
    text = (text or '').strip()
    if not text:
        raise ValueError(EMPTY)
    try:
        address = ipaddress.ip_address(parse_server(text))
    except ValueError:
        raise ValueError(NOT_AN_ADDRESS) from None
    if (address.is_loopback or address.is_unspecified or address.is_multicast or address.is_link_local
            or address.is_reserved or (address.version == 6 and address.ipv4_mapped is not None)):
        raise ValueError(NOT_USABLE)
    return str(address)


def checked_servers(servers, version: int | None = None) -> tuple[str, ...]:
    """The last check right before a command is built: every item must already be an address in its standard form
    (of ``version`` when given), at most 8. Raises ValueError otherwise, so nothing else can reach a command."""
    servers = tuple(servers)
    if len(servers) > 8:
        raise ValueError('too many servers')
    for item in servers:
        if parse_server(item) != item:
            raise ValueError('not in standard form')
        if version is not None and ipaddress.ip_address(item).version != version:
            raise ValueError('wrong address family')
    return servers


class NetworkFixes:
    """What every OS backend answers. Each method returns its result, or ``Unavailable(reason)``; none raises for an
    ordinary failure. The changing ones (``flush_dns``, ``set_dns``, ``renew``) are called ONLY by
    ``core.fixes.engine.apply`` (a test checks this), which needs the owner's confirmation first."""
    system = 'other'
    admin = {}                  # fix kind ('flush_dns', 'set_dns', 'renew_ip') → ADMIN_*
    combined_families = False   # True: the OS keeps one list for IPv4 and IPv6 (Mac); False: one per family (Windows)
    prompt = ''                 # the sentence the Mac's password prompt shows (set by core.fixes in the app's language)

    def target(self):
        """The NetworkTarget the internet goes through now; Unavailable(NO_GATEWAY / VPN_ACTIVE / NOT_SUPPORTED)."""
        return Unavailable(NOT_SUPPORTED)

    def find(self, saved: NetworkTarget):
        """``saved`` (e.g. from the undo journal) found again in the system's own list, with today's ``device``;
        Unavailable(TARGET_GONE) when it is not there any more."""
        return Unavailable(NOT_SUPPORTED)

    def read_dns(self, target: NetworkTarget):
        """Its DnsSetting now; Unavailable(DNS_UNREADABLE) when it can't be read exactly."""
        return Unavailable(NOT_SUPPORTED)

    def connected(self, target: NetworkTarget) -> bool:
        """It has its address and a router again (checked after renewing)."""
        return False

    def flush_dns(self):
        """Empty the computer's DNS cache. None when done; Unavailable(ADMIN_DECLINED / COMMAND_FAILED)."""
        return Unavailable(NOT_SUPPORTED)

    def set_dns(self, target: NetworkTarget, setting: DnsSetting):
        """Make ``target``'s DNS exactly ``setting``. None when the command reported success."""
        return Unavailable(NOT_SUPPORTED)

    def renew(self, target: NetworkTarget):
        """Ask the router for ``target``'s address again (renew the DHCP lease). None when the command succeeded."""
        return Unavailable(NOT_SUPPORTED)
