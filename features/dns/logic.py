"""DNS tools, the part without Qt. Questions go to DNS servers with dnspython (never by reading ``nslookup`` text,
which changes with the Windows language). Each function takes ``factory(address)`` that makes a resolver, so the tests
can answer without a network.

- ``lookup``: a name → its IPv4 and IPv6 addresses and the time each took, asked of one DNS server.
- ``compare``: the same name asked of your computer's own DNS servers and a few public ones, three times each:
  typical speed, and whether the answers match (two servers "match" when they share at least one address: big sites
  rotate their addresses, so exactly equal lists are not expected).

Both run as background jobs (``core.jobs``); thresholds are the plain constants below.
"""
from __future__ import annotations

import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from core.platform import Unavailable
from core.verdict import Status, Verdict

from . import texts

PUBLIC_SERVERS = (('Cloudflare', '1.1.1.1'), ('Google', '8.8.8.8'), ('Quad9', '9.9.9.9'))
TIMEOUT = 2.0               # seconds a DNS server gets to answer one question
TRIES = 3                   # questions per server when comparing
SLOW_MS = 100               # typical answer time at or above this → warning
VERY_SLOW_MS = 300          # → critical
FASTER_BY = 2.0             # a public server this many times faster than yours is worth mentioning
MAX_SYSTEM_SERVERS = 3      # the computer's own servers that get compared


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


@dataclass(frozen=True)
class Row:
    key: str
    name: str               # who was asked: "Your computer's DNS (192.168.1.1)", "Cloudflare (1.1.1.1)"
    value: str              # the time, in words
    answers: str            # the addresses, one per line
    verdict: Verdict


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    rows: tuple[Row, ...]


# ---------- names and numbers in words ----------

def clean_name(text: str) -> str:
    """What was typed or pasted → a host name: 'https://www.Example.com/page?x' → 'www.example.com'."""
    name = text.strip().lower()
    if '://' in name:
        name = name.split('://', 1)[1]
    name = name.split('/', 1)[0].split('?', 1)[0].split('#', 1)[0]
    if '@' in name:
        name = name.rsplit('@', 1)[1]
    if name.count(':') == 1:                    # a port: example.com:8080
        name = name.split(':', 1)[0]
    return name.rstrip('.')


def format_ms(value: float) -> str:
    return f'{value:.1f}' if value < 10 else f'{value:.0f}'


def server_name(server: Server) -> str:
    return (texts.SYSTEM_SERVER.format(address=server.address) if server.system
            else texts.PUBLIC_SERVER.format(name=server.label, address=server.address))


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


# ---------- one name, one server ----------

def lookup(name: str, server: Server, *, factory=make_resolver, clock=time.perf_counter) -> Result:
    """Both address types of ``name`` from ``server``: one row for IPv4 and one for IPv6, and one verdict."""
    v4 = ask(name, server.address, 'A', factory=factory, clock=clock)
    v6 = ask(name, server.address, 'AAAA', factory=factory, clock=clock)
    rows = tuple(Row(kind, texts.ADDRESS_KIND[kind], texts.MS.format(ms=format_ms(answer.ms)),
                     '\n'.join(answer.addresses) if answer.ok else texts.NOT_READ, _answer_verdict(answer))
                 for kind, answer in (('A', v4), ('AAAA', v6)))
    return Result(lookup_verdict(name, server, v4, v6), rows)


def _answer_verdict(answer: Answer) -> Verdict:
    """One question's badge: a name that simply has no address of this kind is only "Limited", not a problem."""
    if answer.ok:
        return Verdict(Status.GOOD, texts.OK)
    status = {'no_answer': Status.LIMITED, 'nxdomain': Status.WARNING}.get(answer.error, Status.CRITICAL)
    return Verdict(status, texts.ERRORS[answer.error])


def lookup_verdict(name: str, server: Server, v4: Answer, v6: Answer) -> Verdict:
    if v4.ok or v6.ok:
        best = v4 if v4.ok else v6
        count = len(v4.addresses) + len(v6.addresses)
        text = texts.RESOLVED.format(name=name, count=count, ms=format_ms(best.ms))
        if best.ms >= VERY_SLOW_MS:
            return Verdict(Status.CRITICAL, text + ' ' + texts.TOO_SLOW)
        if best.ms >= SLOW_MS:
            return Verdict(Status.WARNING, text + ' ' + texts.TOO_SLOW)
        return Verdict(Status.GOOD, text)
    error = v4.error if v4.error not in ('no_answer',) else v6.error
    if error == 'nxdomain':
        return Verdict(Status.WARNING, texts.NOT_FOUND.format(name=name))
    if error == 'no_answer':
        return Verdict(Status.WARNING, texts.NO_ADDRESSES.format(name=name))
    return Verdict(Status.CRITICAL, texts.NO_ANSWER.format(server=server_name(server), name=name,
                                                                 reason=texts.ERRORS[error]))


# ---------- one name, many servers ----------

@dataclass
class _Trial:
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


def _slowness(ms: float | None) -> Status:
    if ms is None:
        return Status.CRITICAL
    return Status.CRITICAL if ms >= VERY_SLOW_MS else Status.WARNING if ms >= SLOW_MS else Status.GOOD


def compare(name: str, servers, *, factory=make_resolver, clock=time.perf_counter, progress=None,
            check=None) -> Result:
    """Ask every server ``TRIES`` times (the servers at the same time). ``progress(done, total)`` is called after each
    server; ``check()`` may raise Cancelled."""
    trials = [_Trial(server) for server in servers]
    if not trials:
        return Result(Verdict(Status.LIMITED, texts.NO_SERVERS), ())

    def run(trial: _Trial):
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
    return judge(name, trials)


def judge(name: str, trials) -> Result:
    """Rows and the verdict from finished trials (also what the tests feed with made-up answers)."""
    reference = next((t for t in trials if t.server.system and t.good), None) or next((t for t in trials if t.good), None)
    rows = []
    for trial in trials:
        rows.append(_row(trial, reference))
    return Result(_verdict(name, trials, reference), tuple(rows))


def _different(trial: _Trial, reference: _Trial | None) -> bool:
    return bool(reference and trial is not reference and trial.addresses and reference.addresses
                and not trial.addresses & reference.addresses)


def _row(trial: _Trial, reference: _Trial | None) -> Row:
    key = trial.server.address
    typical = trial.typical
    lost = len(trial.answers) - len(trial.good)
    if typical is None:
        error = trial.answers[-1].error if trial.answers else 'failed'
        return Row(key, server_name(trial.server), texts.NO_ANSWER_SHORT, texts.NOT_READ,
                   Verdict(Status.CRITICAL, texts.ERRORS[error]))
    value = texts.TYPICAL.format(ms=format_ms(typical))
    if lost:
        value += ' · ' + texts.FAILED_OF.format(failed=lost, total=len(trial.answers))
    answers = '\n'.join(sorted(trial.addresses))
    status = _slowness(typical)
    if status != Status.GOOD:
        verdict = Verdict(status, texts.ROW_SLOW)
    elif _different(trial, reference):
        verdict = Verdict(Status.WARNING, texts.ROW_DIFFERENT)
    elif trial is not reference and reference is not None:
        verdict = Verdict(Status.GOOD, texts.ROW_SAME)
    else:
        verdict = Verdict(Status.GOOD, texts.OK)
    return Row(key, server_name(trial.server), value, answers, verdict)


def _verdict(name: str, trials, reference: _Trial | None) -> Verdict:
    own = [t for t in trials if t.server.system]
    public = [t for t in trials if not t.server.system]
    if reference is None:
        errors = {a.error for t in trials for a in t.answers}
        if errors == {'nxdomain'}:
            return Verdict(Status.WARNING, texts.NOT_FOUND.format(name=name))
        return Verdict(Status.CRITICAL, texts.NONE_ANSWERED)
    if own and not any(t.good for t in own):
        return Verdict(Status.CRITICAL, texts.SYSTEM_DOWN)
    mine = reference if reference.server.system else None
    if mine is not None:
        status = _slowness(mine.typical)
        faster = [t for t in public if t.typical is not None and t.typical * FASTER_BY <= mine.typical]
        if status != Status.GOOD and faster:
            best = min(faster, key=lambda t: t.typical)
            return Verdict(status, texts.SYSTEM_SLOW.format(ms=format_ms(mine.typical), name=best.server.label,
                                                            fast=format_ms(best.typical)))
        others = [t for t in public if t.addresses]
        if others and all(_different(t, mine) for t in others):
            return Verdict(Status.WARNING, texts.SYSTEM_DIFFERENT)
        if status != Status.GOOD:
            return Verdict(status, texts.SYSTEM_SLOW_ALONE.format(ms=format_ms(mine.typical)))
        return Verdict(Status.GOOD, texts.ALL_GOOD.format(ms=format_ms(mine.typical)))
    return Verdict(Status.GOOD, texts.PUBLIC_ONLY_GOOD)
