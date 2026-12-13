"""Traceroute, the part without Qt: the path to a site, one hop at a time, and where it slows down.

How it works: for hop 1, 2, 3… the platform layer (``ctx.platform.probe``) sends a few test packets that are only
allowed to travel that many hops. The router where one runs out answers "time exceeded" and so reveals its address and
how long the round trip took; the site itself answers when the packet is allowed to get all the way there. Nothing is
read from the text of any program, so it works the same in every language of Windows.

Routers that do not answer are normal (many ignore these packets on purpose), never an error. A hop is judged by the
median of its answers; a slow hop only counts as "where it slows down" when the hops after it stay slow too, because a
router that is merely slow to answer *about itself* does not slow the traffic going through it.

``run`` is what a background job calls: look the name up, trace, judge. Slow work: ``ctx.jobs`` runs it.
"""
from __future__ import annotations

import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from ipaddress import ip_address

from core.checks import format_ms
from core.checks import ping as ping_rules
from core.checks.dns import ask, make_resolver, servers_for
from core.checks.names import clean_name  # noqa: F401 (the page uses it from here)
from core.platform import NO_GATEWAY, PROBE_REACHED, PROBE_TIMEOUT, PROBE_UNREACHABLE, Unavailable
from core.verdict import Status, Verdict

from . import texts

MAX_HOPS = 30               # the usual limit of traceroute programs
PROBES_PER_HOP = 3          # test packets per hop, sent at the same time (a median of three ignores one odd answer)
PROBE_TIMEOUT_SECONDS = 1.0
QUIET_STOP = 8              # this many hops in a row without any answer → the path "goes quiet", stop there
JUMP_NOTABLE = 30           # ms: a rise this big that the later hops keep is "where it slows down"

# How a trace ended.
REACHED = 'reached'         # the site answered
BLOCKED = 'blocked'         # a router (or this computer) said there is no way on
QUIET = 'quiet'             # nothing answered for QUIET_STOP hops
LIMIT = 'limit'             # MAX_HOPS hops, still not there
NO_PROBES = 'no_probes'     # the computer will not send test packets (see ``Trace.reason``)

# What a row's note says (keys of ``texts.NOTES``).
ROUTER, JUMP, SITE, STOP, SILENT = 'router', 'jump', 'site', 'stop', 'silent'


@dataclass(frozen=True)
class Hop:
    number: int
    address: str                        # who answered ('' = nobody; the most frequent address when they differ)
    delays: tuple[float, ...]           # ms of each answered test packet
    sent: int
    end: str = ''                       # REACHED / BLOCKED when the trace ended at this hop, else ''

    @property
    def typical(self) -> float | None:
        return statistics.median(self.delays) if self.delays else None


@dataclass(frozen=True)
class Trace:
    hops: tuple[Hop, ...]
    end: str
    reason: str = ''                    # NO_PROBES: the platform's Unavailable reason


@dataclass(frozen=True)
class Row:
    number: int
    address: str
    delay: str                          # "12 ms", "no answer", plus how many were lost
    note: str                           # a plain sentence ('' for none)
    status: Status                      # GOOD = no badge; WARNING / CRITICAL = the hop to look at


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    rows: tuple[Row, ...]


# ---------- the name ----------

def resolve(name: str, system, *, factory=make_resolver, clock=time.perf_counter) -> tuple[str | None, str]:
    """(an IPv4 address, '') or (None, why not): 'nxdomain', 'no_answer' (no IPv4 address), 'ipv6', 'timeout',
    'refused' or 'failed'. An address typed in is used as it is; a name is asked of the computer's own DNS first,
    then of the public ones (the same servers as the DNS tool)."""
    if system.is_ipv4(name):
        return name, ''
    if ':' in name:
        return None, 'ipv6'
    error = 'failed'
    for server in servers_for(system):
        answer = ask(name, server.address, 'A', factory=factory, clock=clock)
        if answer.ok:
            return answer.addresses[0], ''
        if answer.error in ('nxdomain', 'no_answer'):       # a real answer: asking others would say the same
            return None, answer.error
        error = answer.error
    return None, error


# ---------- tracing ----------

def make_hop(number: int, probes) -> Hop:
    """One hop from its test packets' answers (HopProbe)."""
    answered = [p for p in probes if p.kind != PROBE_TIMEOUT]
    addresses = [p.address for p in answered if p.address]
    address = Counter(addresses).most_common(1)[0][0] if addresses else ''
    reached = any(p.kind == PROBE_REACHED for p in answered)
    blocked = any(p.kind == PROBE_UNREACHABLE for p in answered)
    return Hop(number, address, tuple(p.ms for p in answered if p.ms is not None), len(probes),
               REACHED if reached else BLOCKED if blocked else '')


def trace(address: str, system, *, check=None, on_hop=None, progress=None) -> Trace:
    """Probe hop after hop until the site answers, a router says there is no way on, nothing has answered for
    ``QUIET_STOP`` hops or ``MAX_HOPS`` is reached. ``on_hop(hop)`` is called as each hop is done, ``progress(number)``
    as it starts; ``check()`` may raise Cancelled (Cancel is noticed within about a second)."""
    hops: list[Hop] = []
    silent = 0
    pool = ThreadPoolExecutor(max_workers=PROBES_PER_HOP, thread_name_prefix='trace')
    try:
        for number in range(1, MAX_HOPS + 1):
            if check:
                check()
            if progress:
                progress(number)
            futures = [pool.submit(system.probe, address, number, PROBE_TIMEOUT_SECONDS) for _ in range(PROBES_PER_HOP)]
            probes = []
            for future in futures:
                while True:
                    try:
                        probes.append(future.result(timeout=0.1))
                        break
                    except TimeoutError:        # still waiting: a chance to notice Cancel
                        if check:
                            check()
            unavailable = next((p for p in probes if isinstance(p, Unavailable)), None)
            if unavailable is not None:
                return Trace(tuple(hops), NO_PROBES, unavailable.reason)
            hop = make_hop(number, probes)
            hops.append(hop)
            if on_hop:
                on_hop(hop)
            if hop.end:
                return Trace(tuple(hops), hop.end)
            silent = silent + 1 if not hop.delays else 0
            if silent >= QUIET_STOP:
                return Trace(tuple(hops), QUIET)
        return Trace(tuple(hops), LIMIT)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


# ---------- judging ----------

@dataclass(frozen=True)
class Jump:
    hop: Hop
    rise: float                         # ms the delay climbs at this hop and never comes back down from


def find_jump(hops) -> Jump | None:
    """The hop where the delay rises most and stays risen: for each answered hop, the lowest delay of all the hops from
    there on, minus the delay of the hop before. A hop that is only slow to answer about itself (the later hops are
    fast again) does not count. None when nothing rises by ``JUMP_NOTABLE``."""
    answered = [(hop, hop.typical) for hop in hops if hop.typical is not None]
    best, before = None, 0.0
    for index, (hop, delay) in enumerate(answered):
        floor = min(later for _, later in answered[index:])
        rise = floor - before
        if rise >= JUMP_NOTABLE and (best is None or rise > best.rise):
            best = Jump(hop, rise)
        before = delay
    return best


def router_hop(hops, gateway: str | None) -> Hop | None:
    """Your router's hop: the one with the address the computer sends its traffic to; when the computer does not say
    (a VPN…), hop 1 if it has a private address."""
    if gateway:
        return next((hop for hop in hops if hop.address == gateway), None)
    first = hops[0] if hops else None
    if first is not None and first.address:
        try:
            return first if ip_address(first.address).is_private else None
        except ValueError:
            return None
    return None


def _status_of_delay(ms: float, warning: float, critical: float) -> Status:
    return Status.CRITICAL if ms >= critical else Status.WARNING if ms >= warning else Status.GOOD


def _delay_text(hop: Hop) -> str:
    if hop.typical is None:
        return texts.NO_ANSWER
    text = texts.MS.format(ms=format_ms(hop.typical))
    lost = hop.sent - len(hop.delays)
    return text + ' · ' + texts.UNANSWERED.format(lost=lost, sent=hop.sent) if lost else text


def row_of(hop: Hop, note: tuple[str, Status] | None = None) -> Row:
    """One table row. ``note`` = (a key of ``texts.NOTES``, the status to badge it with); without one, a hop that
    answered has no note and one that did not is marked as normal."""
    key, status = note or (SILENT if hop.typical is None else '', Status.GOOD)
    return Row(hop.number, hop.address or texts.NO_ADDRESS, _delay_text(hop), texts.NOTES.get(key, ''), status)


def _rows(hops, notes: dict[int, tuple[str, Status]]) -> tuple[Row, ...]:
    return tuple(row_of(hop, notes.get(hop.number)) for hop in hops)


def judge(name: str, trace_: Trace, gateway: str | None, offline: bool = False) -> Result:
    """The verdict and the rows of a finished trace. ``gateway`` is the router the computer uses (None when it does
    not know one), ``offline`` that the computer knows no route out at all."""
    hops = list(trace_.hops)
    if trace_.end == NO_PROBES:
        return Result(Verdict(Status.LIMITED, texts.REASONS.get(trace_.reason, texts.REASONS['default'])), ())
    while hops and hops[-1].typical is None and not hops[-1].end:
        hops.pop()                                          # the quiet stretch at the end is said in words, not rows
    answered = [hop for hop in hops if hop.typical is not None]
    last = answered[-1] if answered else None
    router = router_hop(hops, gateway)
    notes: dict[int, tuple[str, Status]] = {}
    if router is not None:
        notes[router.number] = (ROUTER, Status.GOOD)

    # nothing at all came back
    if last is None:
        if offline or (hops and hops[0].end == BLOCKED and not hops[0].address):
            return Result(Verdict(Status.CRITICAL, texts.NOT_CONNECTED), ())
        return Result(Verdict(Status.LIMITED, texts.NOTHING_ANSWERED), ())

    # a router says there is no way on
    if trace_.end == BLOCKED:
        stop = hops[-1]
        if not stop.address:
            return Result(Verdict(Status.CRITICAL, texts.NOT_CONNECTED), _rows(hops, notes))
        notes[stop.number] = (STOP, Status.WARNING)
        home = router is not None and stop.number <= router.number
        text = texts.BLOCKED.format(number=stop.number, address=stop.address, name=name) + ' ' + (
            texts.BLOCKED_HOME if home else texts.BLOCKED_BEYOND)
        return Result(Verdict(Status.WARNING, text), _rows(hops, notes))

    # your own network: the router answers slowly
    home_ok = None
    if router is not None and router.typical is not None:
        status = _status_of_delay(router.typical, ping_rules.ROUTER_DELAY_WARNING, ping_rules.ROUTER_DELAY_CRITICAL)
        if status != Status.GOOD:
            notes[router.number] = (ROUTER, status)
            return Result(Verdict(status, texts.HOME_SLOW.format(ms=format_ms(router.typical))), _rows(hops, notes))
        home_ok = texts.HOME_FINE.format(ms=format_ms(router.typical))

    end_ms = last.typical
    status = _status_of_delay(end_ms, ping_rules.PUBLIC_DELAY_WARNING, ping_rules.PUBLIC_DELAY_CRITICAL)
    if trace_.end == REACHED:
        notes[last.number] = (SITE, Status.GOOD)
    if status == Status.GOOD:
        if trace_.end == REACHED:
            return Result(Verdict(Status.GOOD, texts.PATH_GOOD.format(name=name, count=last.number,
                                                                      ms=format_ms(end_ms))), _rows(hops, notes))
        text = texts.TOO_LONG if trace_.end == LIMIT else texts.QUIET
        return Result(Verdict(Status.LIMITED, text.format(name=name, number=last.number, address=last.address,
                                                          count=MAX_HOPS)), _rows(hops, notes))

    # slow: say where
    lead = {REACHED: texts.SLOW, QUIET: texts.SLOW_QUIET, LIMIT: texts.SLOW_LONG}[trace_.end].format(
        name=name, ms=format_ms(end_ms), number=last.number)
    jump = find_jump(hops)
    if jump is None:
        parts = [lead, texts.SLOW_GRADUAL]
    else:
        notes[jump.hop.number] = (JUMP, status)
        parts = [lead, texts.JUMP_AT.format(number=jump.hop.number, address=jump.hop.address,
                                            rise=format_ms(jump.rise))]
        if router is not None and jump.hop.number > router.number:
            parts.append(texts.BEYOND_ROUTER)
    if home_ok:
        parts.append(home_ok)
    return Result(Verdict(status, ' '.join(parts)), _rows(hops, notes))


# ---------- the whole job ----------

def run(name: str, system, *, check=None, on_hop=None, progress=None, factory=make_resolver,
        clock=time.perf_counter) -> Result:
    """Look the name up, trace the path, judge it. ``progress(number)`` is called as each hop starts."""
    address, error = resolve(name, system, factory=factory, clock=clock)
    if address is None:
        status = {'nxdomain': Status.WARNING, 'no_answer': Status.LIMITED, 'ipv6': Status.LIMITED}.get(
            error, Status.WARNING)
        return Result(Verdict(status, texts.RESOLVE_ERRORS[error].format(name=name)), ())
    if check:
        check()
    found = trace(address, system, check=check, on_hop=on_hop, progress=progress)
    gateway = system.default_gateway()
    offline = isinstance(gateway, Unavailable) and gateway.reason == NO_GATEWAY
    return judge(name, found, None if isinstance(gateway, Unavailable) else gateway, offline)
