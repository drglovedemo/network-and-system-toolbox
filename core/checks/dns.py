"""DNS rules shared by the DNS tools and the slow-internet wizard. No Qt, no words: each tool says the findings in its
own words.

Questions go to DNS servers with dnspython (never by reading ``nslookup`` text, which changes with the Windows
language). ``ask`` takes ``factory(address)`` that makes a resolver, so tests can answer without a network.

``run_trials`` asks one name of your computer's own DNS servers and a few public ones, ``TRIES`` times each (the
servers at the same time). ``find`` turns the answers into one ``Finding``: your DNS silent while public ones answer,
slow while a public one is at least ``FASTER_BY`` times faster, or giving answers that share no address with any public
server (big sites rotate addresses, so a shared address counts as a match).
"""
from __future__ import annotations

import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from core.platform import Unavailable
from core.verdict import Status

PUBLIC_SERVERS = (('Cloudflare', '1.1.1.1'), ('Google', '8.8.8.8'), ('Quad9', '9.9.9.9'))
TIMEOUT = 2.0               # seconds a DNS server gets to answer one question
TRIES = 3                   # questions per server when comparing
SLOW_MS = 100               # typical answer time at or above this → warning
VERY_SLOW_MS = 300          # → critical
FASTER_BY = 2.0             # a public server this many times faster than yours is worth mentioning
MAX_SYSTEM_SERVERS = 3      # the computer's own servers that get compared

# What ``find`` can conclude (each tool has its own words for each).
NONE_ANSWERED = 'none_answered'     # no server answered at all
NOT_FOUND = 'not_found'             # every server says the name does not exist
SYSTEM_DOWN = 'system_down'         # your own DNS servers are silent while a public one answers
SYSTEM_SLOW = 'system_slow'         # yours is slow and a public one is much faster (``faster`` names it)
SYSTEM_DIFFERENT = 'system_different'   # yours gives addresses no public server gives
SLOW_EVERYWHERE = 'slow_everywhere'     # yours is slow, but no public server is much faster
GOOD = 'good'                       # yours answers fast and agrees
PUBLIC_ONLY = 'public_only'         # your own servers are unknown; the public ones answer


@dataclass(frozen=True)
class Server:
    address: str
    label: str              # 'Cloudflare', or '' for one of the computer's own servers
    system: bool = False


@dataclass(frozen=True)
class Answer:
    """One question to one server."""
    ok: bool
    addresses: tuple[str, ...]
    ms: float
    error: str = ''         # 'nxdomain', 'no_answer', 'timeout', 'refused', 'failed' when not ok


@dataclass
class Trial:
    """One server's answers to the same question."""
    server: Server
    answers: list[Answer] = field(default_factory=list)

    @property
    def good(self) -> list[Answer]:
        return [a for a in self.answers if a.ok]

    @property
    def typical(self) -> float | None:
        times = [a.ms for a in self.good]
        return statistics.median(times) if times else None

    @property
    def addresses(self) -> set[str]:
        return set(self.good[-1].addresses) if self.good else set()


@dataclass(frozen=True)
class Finding:
    kind: str               # one of the constants above
    status: Status
    ms: float | None = None             # your DNS's typical answer time (when it answered)
    faster: Server | None = None        # SYSTEM_SLOW: the fastest public server
    faster_ms: float | None = None


# ---------- the servers ----------

def servers_for(system) -> list[Server]:
    """Your computer's own DNS servers (first ones), then the public ones that are not already among them."""
    own = system.dns_servers()
    found = [] if isinstance(own, Unavailable) else [Server(address, '', True) for address in own[:MAX_SYSTEM_SERVERS]]
    known = {server.address for server in found}
    return found + [Server(address, name) for name, address in PUBLIC_SERVERS if address not in known]


# ---------- asking ----------

def make_resolver(address: str):
    import dns.resolver
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = [address]
    resolver.timeout = resolver.lifetime = TIMEOUT
    return resolver


def ask(name: str, address: str, kind: str = 'A', *, factory=make_resolver, clock=time.perf_counter) -> Answer:
    """One question to one server. No answer is a result (with the reason), never an exception."""
    import dns.exception
    import dns.resolver
    started = clock()
    try:
        found = factory(address).resolve(name, kind, lifetime=TIMEOUT)
        return Answer(True, tuple(sorted(str(record.address) for record in found)), (clock() - started) * 1000)
    except dns.resolver.NXDOMAIN:
        error = 'nxdomain'
    except dns.resolver.NoAnswer:
        error = 'no_answer'
    except dns.exception.Timeout:
        error = 'timeout'
    except dns.resolver.NoNameservers:
        error = 'refused'               # the server answered with an error (refused, or it could not find out)
    except (dns.exception.DNSException, OSError, ValueError):       # a name that can't be asked, no network...
        error = 'failed'
    return Answer(False, (), (clock() - started) * 1000, error)


def run_trials(name: str, servers, *, factory=make_resolver, clock=time.perf_counter, progress=None,
               check=None) -> list[Trial]:
    """Ask every server ``TRIES`` times (the servers at the same time). ``progress(done, total)`` is called after each
    server; ``check()`` may raise Cancelled."""
    trials = [Trial(server) for server in servers]
    if not trials:
        return trials

    def run(trial: Trial):
        for _ in range(TRIES):
            trial.answers.append(ask(name, trial.server.address, 'A', factory=factory, clock=clock))
        return trial

    pool = ThreadPoolExecutor(max_workers=len(trials), thread_name_prefix='dns')
    try:
        futures = [pool.submit(run, trial) for trial in trials]
        for done, future in enumerate(futures, 1):
            while True:
                try:
                    future.result(timeout=0.1)
                    break
                except TimeoutError:            # still waiting: a chance to notice Cancel
                    if check:
                        check()
            if progress:
                progress(done, len(trials))
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return trials


# ---------- the rules ----------

def slowness(ms: float | None) -> Status:
    if ms is None:
        return Status.CRITICAL
    return Status.CRITICAL if ms >= VERY_SLOW_MS else Status.WARNING if ms >= SLOW_MS else Status.GOOD


def reference_of(trials) -> Trial | None:
    """The answers the others are compared with: your own first server that answered, else the first that did."""
    return (next((t for t in trials if t.server.system and t.good), None)
            or next((t for t in trials if t.good), None))


def different(trial: Trial, reference: Trial | None) -> bool:
    """Both answered, and they share no address."""
    return bool(reference and trial is not reference and trial.addresses and reference.addresses
                and not trial.addresses & reference.addresses)


def find(trials) -> Finding:
    """What the answers say about your computer's DNS."""
    trials = list(trials)
    reference = reference_of(trials)
    own = [t for t in trials if t.server.system]
    public = [t for t in trials if not t.server.system]
    if reference is None:
        errors = {a.error for t in trials for a in t.answers}
        if errors == {'nxdomain'}:
            return Finding(NOT_FOUND, Status.WARNING)
        return Finding(NONE_ANSWERED, Status.CRITICAL)
    if own and not any(t.good for t in own):
        return Finding(SYSTEM_DOWN, Status.CRITICAL)
    if not reference.server.system:
        return Finding(PUBLIC_ONLY, Status.GOOD)
    mine = reference
    status = slowness(mine.typical)
    faster = [t for t in public if t.typical is not None and t.typical * FASTER_BY <= mine.typical]
    if status != Status.GOOD and faster:
        best = min(faster, key=lambda t: t.typical)
        return Finding(SYSTEM_SLOW, status, mine.typical, best.server, best.typical)
    others = [t for t in public if t.addresses]
    if others and all(different(t, mine) for t in others):
        return Finding(SYSTEM_DIFFERENT, Status.WARNING, mine.typical)
    if status != Status.GOOD:
        return Finding(SLOW_EVERYWHERE, status, mine.typical)
    return Finding(GOOD, Status.GOOD, mine.typical)
