"""DNS tools, the part without Qt. Asking and comparing servers and the rules (thresholds, what counts as a match)
are in ``core.checks.dns``, shared with the slow-internet wizard; this module puts them in the DNS tool's own words.

- ``lookup``: a name → its IPv4 and IPv6 addresses and the time each took, asked of one DNS server.
- ``compare``: the same name asked of your computer's own DNS servers and a few public ones, three times each:
  typical speed, and whether the answers match (two servers "match" when they share at least one address: big sites
  rotate their addresses, so exactly equal lists are not expected).

Both run as background jobs (``core.jobs``).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from core.checks import dns as checks
from core.checks import format_ms  # noqa: F401 (the page uses it from here)
from core.checks.dns import (MAX_SYSTEM_SERVERS, PUBLIC_SERVERS, SLOW_MS, TIMEOUT, TRIES,  # noqa: F401
                             VERY_SLOW_MS, Answer, Server, ask, make_resolver, servers_for)
from core.verdict import Status, Verdict

from . import texts

_Trial = checks.Trial
_slowness = checks.slowness
_different = checks.different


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


def server_name(server: Server) -> str:
    return (texts.SYSTEM_SERVER.format(address=server.address) if server.system
            else texts.PUBLIC_SERVER.format(name=server.label, address=server.address))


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

def compare(name: str, servers, *, factory=make_resolver, clock=time.perf_counter, progress=None,
            check=None) -> Result:
    """Ask every server ``TRIES`` times (the servers at the same time). ``progress(done, total)`` is called after each
    server; ``check()`` may raise Cancelled."""
    trials = checks.run_trials(name, servers, factory=factory, clock=clock, progress=progress, check=check)
    if not trials:
        return Result(Verdict(Status.LIMITED, texts.NO_SERVERS), ())
    return judge(name, trials)


def judge(name: str, trials) -> Result:
    """Rows and the verdict from finished trials (also what the tests feed with made-up answers)."""
    reference = checks.reference_of(trials)
    return Result(_verdict(name, checks.find(trials)), tuple(_row(trial, reference) for trial in trials))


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


def _verdict(name: str, finding: checks.Finding) -> Verdict:
    """The comparison's sentence for ``core.checks.dns.find``'s finding."""
    kind, status = finding.kind, finding.status
    if kind == checks.NOT_FOUND:
        return Verdict(status, texts.NOT_FOUND.format(name=name))
    if kind == checks.NONE_ANSWERED:
        return Verdict(status, texts.NONE_ANSWERED)
    if kind == checks.SYSTEM_DOWN:
        return Verdict(status, texts.SYSTEM_DOWN)
    if kind == checks.SYSTEM_SLOW:
        return Verdict(status, texts.SYSTEM_SLOW.format(ms=format_ms(finding.ms), name=finding.faster.label,
                                                        fast=format_ms(finding.faster_ms)))
    if kind == checks.SYSTEM_DIFFERENT:
        return Verdict(status, texts.SYSTEM_DIFFERENT)
    if kind == checks.SLOW_EVERYWHERE:
        return Verdict(status, texts.SYSTEM_SLOW_ALONE.format(ms=format_ms(finding.ms)))
    if kind == checks.GOOD:
        return Verdict(status, texts.ALL_GOOD.format(ms=format_ms(finding.ms)))
    return Verdict(status, texts.PUBLIC_ONLY_GOOD)
