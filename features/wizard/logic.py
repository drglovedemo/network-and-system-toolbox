"""The slow-internet wizard, the part without Qt. ``run`` checks, in order, and stops at the first clear cause:

1. the connection (any network at all, and what kind); on Wi-Fi also the signal (never the network's name),
2. your router (60 quick pings),
3. the internet beyond it (60 quick pings to the public server),
4. DNS (your computer's servers against public ones),
5. a speed test, compared with your own earlier tests (typical = the middle value) and with what everyday things need.

The rules are the shared ones in ``core.checks`` (the same thresholds as the Latency monitor, the DNS tools and the
Speed test); this module only adds the order, the wording and the advice. It runs as one background job: each check is
handed to ``on_check`` as it starts and ends, ``job.report`` moves the progress bar and Cancel stops it at any step.
Nothing is changed on the computer: the wizard only suggests what to do.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from statistics import median

from core import history as histories
from core import platform as platforms
from core.checks import dns, format_mbps, format_ms, format_percent, ping, speed
from core.errors import Cancelled, HealthError, explain
from core.platform import Unavailable, WifiLink
from core.verdict import RANK, Status, Verdict, worst

from . import texts

LINK, WIFI, ROUTER, INTERNET, DNS, SPEED = 'link', 'wifi', 'router', 'internet', 'dns', 'speed'
STEPS = (LINK, WIFI, ROUTER, INTERNET, DNS, SPEED)
RUNNING, DONE, SKIPPED = 'running', 'done', 'skipped'

PINGS = 60                  # the same 60 pings the Latency monitor judges a minute by, one every PING_EVERY seconds
PING_EVERY = 0.1            # seconds between pings (the Latency monitor sends one a second; a wizard can't wait a minute)
GIVE_UP_LOST = math.ceil(PINGS * ping.LOSS_CRITICAL / 100)  # this many lost pings already make it critical: stop there
DNS_NAME = 'one.one.one.one'    # the name asked of every DNS server: its addresses are the same everywhere
SIGNAL_WEAK = 40            # Wi-Fi signal below this % (about -80 dBm) → warning
SIGNAL_VERY_WEAK = 20       # below this % (about -90 dBm) → critical
HISTORY_DAYS = 90           # earlier speed tests from this many days count as "your usual"
MIN_HISTORY = 3             # earlier tests over the same kind of connection needed before comparing
BELOW_USUAL = 30.0          # % below your usual download or upload → warning

# Where each step moves the progress bar (0-100); the speed test takes most of the time.
PROGRESS = {LINK: (0.0, 2.0), ROUTER: (2.0, 10.0), INTERNET: (10.0, 18.0), DNS: (18.0, 24.0), SPEED: (24.0, 100.0)}


@dataclass(frozen=True)
class Check:
    """One row of the checklist."""
    key: str
    state: str = DONE
    verdict: Verdict | None = None      # the badge and the short finding (when DONE)
    value: str = ''                     # the numbers


@dataclass(frozen=True)
class Cause:
    """A clear cause: the wizard stops here."""
    status: Status
    text: str                           # what is wrong and why
    advice: str                         # what to do next


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    advice: str
    checks: tuple[Check, ...]


@dataclass(frozen=True)
class Target:
    """What the pings to one address gave."""
    key: str                            # ping.ROUTER or ping.PUBLIC
    address: str | None
    stats: ping.Stats | None = None
    reason: str = ''                    # a core.platform reason code when it could not be pinged at all

    @property
    def silent(self) -> bool:
        """Pinged, but never answered."""
        return self.stats is not None and self.stats.average is None

    @property
    def status(self) -> Status:
        return ping.status_for(self.key, self.stats) if self.stats else Status.LIMITED


def _reason(code: str) -> str:
    return texts.REASONS.get(code, texts.REASONS['not_supported'])


def _limited(code: str) -> Verdict:
    return Verdict(Status.LIMITED, _reason(code))


# ---------- 1. the connection ----------

def link_check(kind: str, gateway) -> tuple[Check, Cause | None]:
    """``kind``: core.platform CONNECTION_*; ``gateway``: the router address or Unavailable."""
    address = None if isinstance(gateway, Unavailable) else gateway
    value = texts.ROUTER_AT.format(address=address) if address else texts.NO_ROUTER_ADDRESS
    if kind != platforms.CONNECTION_UNKNOWN or address:
        return Check(LINK, DONE, Verdict(Status.GOOD, texts.CONNECTED.get(kind, texts.CONNECTED['unknown'])), value), None
    if gateway.reason == platforms.NO_GATEWAY:
        return (Check(LINK, DONE, Verdict(Status.CRITICAL, texts.NOT_CONNECTED_ROW)),
                Cause(Status.CRITICAL, texts.NOT_CONNECTED, texts.ADVICE_NOT_CONNECTED))
    return Check(LINK, DONE, Verdict(Status.LIMITED, texts.LINK_UNKNOWN.format(reason=_reason(gateway.reason)))), None


def wifi_check(link) -> Check:
    """The Wi-Fi signal row: a WifiLink or Unavailable (Limited, with the reason)."""
    if isinstance(link, Unavailable):
        return Check(WIFI, DONE, _limited(link.reason))
    parts = []
    if link.signal is not None:
        signal = texts.WIFI_SIGNAL.format(signal=link.signal)
        if link.rssi is not None:
            signal += f' ({texts.WIFI_DBM.format(rssi=link.rssi)})'
        parts.append(signal)
    if link.rate:
        parts.append(texts.WIFI_RATE.format(rate=format_mbps(link.rate)))
    value = texts.VALUE_JOIN.join(parts)
    if link.signal is None:
        return Check(WIFI, DONE, Verdict(Status.LIMITED, texts.WIFI_NO_SIGNAL), value)
    if link.signal < SIGNAL_VERY_WEAK:
        return Check(WIFI, DONE, Verdict(Status.CRITICAL, texts.WIFI_VERY_WEAK), value)
    if link.signal < SIGNAL_WEAK:
        return Check(WIFI, DONE, Verdict(Status.WARNING, texts.WIFI_WEAK), value)
    return Check(WIFI, DONE, Verdict(Status.GOOD, texts.WIFI_GOOD), value)


def weak_signal(link) -> int | None:
    """The signal % when the Wi-Fi signal is weak, else None."""
    if isinstance(link, WifiLink) and link.signal is not None and link.signal < SIGNAL_WEAK:
        return link.signal
    return None


# ---------- 2 and 3. pings ----------

def ping_series(system, address: str, *, check=None, sleep=time.sleep, clock=time.monotonic, progress=None):
    """Up to PINGS pings, one every PING_EVERY seconds: a list of PingResult, or Unavailable when the computer will not
    send pings. Stops early when the first pings get no answer at all, or once enough are lost to be critical."""
    results = []
    started = clock()
    for number in range(PINGS):
        if check:
            check()
        result = system.ping(address, ping.PING_TIMEOUT)
        if isinstance(result, Unavailable):
            return result
        results.append(result)
        if progress:
            progress(len(results) / PINGS)
        lost = sum(1 for r in results if not r.ok)
        if lost == len(results) >= ping.DOWN_AFTER or lost >= GIVE_UP_LOST:
            break
        wait = started + (number + 1) * PING_EVERY - clock()
        if wait > 0 and number + 1 < PINGS:
            sleep(wait)
    return results


def detail(target: Target) -> str:
    """What is wrong with the pings, in words: '12 % of pings are lost and pings take 140 ms on average'."""
    stats, parts = target.stats, []
    if stats.loss >= ping.LOSS_WARNING:
        parts.append(texts.DETAIL_LOSS.format(percent=format_percent(stats.loss)))
    if stats.average is not None and stats.average >= ping.thresholds(target.key)[0]:
        parts.append(texts.DETAIL_SLOW.format(ms=format_ms(stats.average)))
    return texts.DETAIL_AND.format(first=parts[0], second=parts[1]) if len(parts) == 2 else (parts[0] if parts else '')


def ping_value(stats: ping.Stats | None) -> str:
    if stats is None:
        return ''
    if stats.average is None:
        return texts.PING_VALUE_NONE.format(lost=stats.lost, sent=stats.sent)
    return texts.PING_VALUE.format(average=format_ms(stats.average), lost=stats.lost, sent=stats.sent)


def ping_row(target: Target) -> Check:
    """The row of a target judged on its own (the router's silence is judged in ``ping_checks``)."""
    key = ROUTER if target.key == ping.ROUTER else INTERNET
    if target.stats is None:
        return Check(key, DONE, _limited(target.reason or platforms.NOT_SUPPORTED))
    value = ping_value(target.stats)
    if target.silent:
        return Check(key, DONE, Verdict(Status.CRITICAL, texts.NO_ANSWER), value)
    status = target.status
    if status == Status.GOOD:
        return Check(key, DONE, Verdict(Status.GOOD, texts.PING_GOOD), value)
    return Check(key, DONE, Verdict(status, detail(target)[:1].upper() + detail(target)[1:] + '.'), value)


def router_cause(router: Target, weak: int | None) -> Cause | None:
    """A router that answers, but badly, is a clear cause on its own (the internet is not pinged then)."""
    if router.stats is None or router.silent or router.status not in (Status.WARNING, Status.CRITICAL):
        return None
    text = texts.ROUTER_BAD.format(detail=detail(router))
    if weak is not None:
        return Cause(router.status, f'{text} {texts.WEAK_WIFI_REASON.format(signal=weak)}', texts.ADVICE_HOME_WIFI)
    return Cause(router.status, text, texts.ADVICE_HOME_WIRED)


def ping_checks(router: Target, public: Target, *, typed: bool = False) -> tuple[Check, Check, Cause | None]:
    """The router's and the internet's rows, and the cause they show (None when both are fine or unknown). Called
    when the router answered well, did not answer at all, or could not be pinged."""
    router_row, public_row = ping_row(router), ping_row(public)
    if public.stats is None:                                # the computer would not send pings: nothing to say
        return router_row, public_row, None
    unsure = router.stats is None or (router.silent and not public.silent)
    if router.silent and not public.silent:                 # the router just ignores pings (many do)
        router_row = Check(ROUTER, DONE, Verdict(Status.LIMITED, texts.ROUTER_SILENT_TYPED if typed
                                                 else texts.ROUTER_SILENT), router_row.value)
    if router.silent and public.silent:
        return router_row, public_row, Cause(Status.CRITICAL, texts.ROUTER_DOWN, texts.ADVICE_ROUTER_DOWN)
    if public.silent:
        if unsure:
            return router_row, public_row, Cause(Status.CRITICAL, texts.UNSURE_DOWN, texts.ADVICE_UNSURE)
        return router_row, public_row, Cause(Status.CRITICAL, texts.INTERNET_DOWN, texts.ADVICE_INTERNET_DOWN)
    if public.status in (Status.WARNING, Status.CRITICAL):
        if unsure:
            return router_row, public_row, Cause(public.status, texts.UNSURE_BAD.format(detail=detail(public)),
                                                 texts.ADVICE_UNSURE)
        return router_row, public_row, Cause(public.status, texts.INTERNET_BAD.format(detail=detail(public)),
                                             texts.ADVICE_INTERNET_BAD)
    return router_row, public_row, None


# ---------- 4. DNS ----------

def dns_value(trials) -> str:
    own = next((t for t in trials if t.server.system), None)
    public = [t for t in trials if not t.server.system and t.typical is not None]
    parts = []
    if own is not None:
        parts.append(texts.DNS_YOURS.format(ms=format_ms(own.typical)) if own.typical is not None
                     else texts.DNS_YOURS_NONE)
    if public:
        best = min(public, key=lambda t: t.typical)
        parts.append(texts.DNS_PUBLIC.format(name=best.server.label, ms=format_ms(best.typical)))
    return texts.VALUE_JOIN.join(parts)


def dns_check(finding: dns.Finding, value: str = '') -> tuple[Check, Cause | None, Cause | None]:
    """(row, cause, hint). A hint is a problem that does not stop the wizard (DNS slow everywhere): it becomes the
    verdict only if nothing clearer is found."""
    row = Check(DNS, DONE, Verdict(finding.status, texts.DNS_ROWS.get(finding.kind, '')), value)
    kind, status = finding.kind, finding.status
    if kind == dns.SYSTEM_DOWN:
        return row, Cause(status, texts.DNS_DOWN, texts.ADVICE_DNS_DOWN), None
    if kind == dns.SYSTEM_SLOW:
        return row, Cause(status, texts.DNS_SLOW.format(ms=format_ms(finding.ms), name=finding.faster.label,
                                                         fast=format_ms(finding.faster_ms)),
                          texts.ADVICE_DNS_SLOW.format(name=finding.faster.label,
                                                       address=finding.faster.address)), None
    if kind == dns.SYSTEM_DIFFERENT:
        return row, Cause(status, texts.DNS_DIFFERENT, texts.ADVICE_DNS_DIFFERENT), None
    if kind == dns.NONE_ANSWERED:
        return row, Cause(status, texts.DNS_NONE, texts.ADVICE_DNS_NONE), None
    if kind == dns.NOT_FOUND:
        return row, Cause(status, texts.DNS_NOT_FOUND, texts.ADVICE_DNS_DIFFERENT), None
    if kind == dns.SLOW_EVERYWHERE:
        return row, None, Cause(status, texts.DNS_SLOW_EVERYWHERE.format(ms=format_ms(finding.ms)),
                                texts.ADVICE_DNS_SLOW_EVERYWHERE)
    return row, None, None


# ---------- 5. speed ----------

@dataclass(frozen=True)
class Usual:
    count: int                  # earlier tests over the same kind of connection
    download: float | None      # their middle value (None when fewer than MIN_HISTORY)
    upload: float | None


def usual_of(rows, connection: str) -> Usual:
    same = [r for r in rows if r.connection == connection]
    if len(same) < MIN_HISTORY:
        return Usual(len(same), None, None)
    return Usual(len(same), median(r.download for r in same), median(r.upload for r in same))


def below(value: float, usual: float | None) -> float:
    """How many % below the usual (0 when faster or when there is nothing to compare)."""
    return max(0.0, 100.0 * (usual - value) / usual) if usual else 0.0


def about(percent: float) -> int:
    """'about 40 %': rounded to the nearest 5, at least 5."""
    return max(5, int(5 * round(percent / 5)))


def speed_check(row: histories.SpeedRow, assessment: speed.Assessment, usual: Usual | None,
                history_problem: str = '') -> tuple[Check, Status, str]:
    """(row, status, what the speed says: the comparison with your usual, then what it is good for)."""
    value = texts.SPEED_VALUE.format(down=format_mbps(row.download), up=format_mbps(row.upload),
                                     ping=format_ms(row.ping))
    kind = texts.CONNECTION_WORDS.get(row.connection, texts.CONNECTION_WORDS['unknown'])
    notes, status = [], assessment.verdict.status
    if history_problem:
        value += '\n' + texts.HISTORY_FAILED.format(detail=history_problem)
    elif usual is None or usual.download is None:
        value += '\n' + texts.FEW_TESTS.format(kind=kind, count=usual.count if usual else 0, need=MIN_HISTORY)
    else:
        value += '\n' + texts.USUAL_VALUE.format(down=format_mbps(usual.download), up=format_mbps(usual.upload),
                                                 count=usual.count, kind=kind)
        for text, now, typical in ((texts.BELOW_DOWNLOAD, row.download, usual.download),
                                   (texts.BELOW_UPLOAD, row.upload, usual.upload)):
            drop = below(now, typical)
            if drop >= BELOW_USUAL:
                notes.append(text.format(percent=about(drop), usual=format_mbps(typical)))
        if notes:
            status = worst([status, Status.WARNING])
        else:
            notes.append(texts.AS_USUAL)
    said = ' '.join(notes + [assessment.verdict.text])
    return Check(SPEED, DONE, Verdict(status, said), value), status, said


# ---------- the verdict ----------

def conclude(checks: dict, cause: Cause | None, hints: list[Cause], speed_said: str | None,
             speed_missing: bool = True) -> Result:
    """The one verdict at the top, the advice, and every row (the ones after a cause marked "not checked").
    ``speed_missing``: no speed was measured because the program is not installed (else: the test failed)."""
    rows = []
    for key in STEPS:
        row = checks.get(key)
        if row is not None and row.state == DONE:
            rows.append(row)
        elif key != WIFI or row is not None:            # the Wi-Fi row only exists on Wi-Fi
            rows.append(Check(key, SKIPPED))
    rows = tuple(rows)
    if cause is not None:
        return Result(Verdict(cause.status, cause.text), cause.advice, rows)
    if hints:
        hint = max(hints, key=lambda h: RANK[h.status])         # the worst; the first one when equal
        return Result(Verdict(hint.status, hint.text), hint.advice, rows)
    judged = [c for c in rows if c.state == DONE and c.verdict.status != Status.LIMITED]
    if len(judged) <= 1:                    # only the connection could be judged: nothing to say
        return Result(Verdict(Status.LIMITED, texts.NOTHING_CHECKED), texts.ADVICE_NOTHING_CHECKED, rows)
    router = checks.get(ROUTER)
    unchecked = router is None or router.verdict is None or router.verdict.status == Status.LIMITED
    if speed_said is None:
        return Result(Verdict(Status.GOOD, texts.ALL_GOOD_NO_SPEED_UNCHECKED if unchecked else texts.ALL_GOOD_NO_SPEED),
                      texts.ADVICE_NO_SPEED if speed_missing else texts.ADVICE_SPEED_FAILED, rows)
    text = texts.ALL_GOOD_UNCHECKED if unchecked else texts.ALL_GOOD
    return Result(Verdict(Status.GOOD, text.format(speed=speed_said)), texts.ADVICE_ALL_GOOD, rows)


# ---------- running it all ----------

class _Part:
    """Hands one step (the speed test) its own 0-100 progress inside the wizard's bar; Cancel and the log pass through."""

    def __init__(self, job, start: float, end: float):
        self.job, self.start, self.end = job, start, end
        self.token = job.token

    def report(self, progress=None, message=None):
        self.job.report(None if progress is None else self.start + progress * (self.end - self.start) / 100.0, message)

    def log(self, text):
        self.job.log(text)


def run(system, settings, job, *, on_check=None, history: histories.History | None = None,
        speed_test=speed.run_test, resolver=dns.make_resolver, sleep=time.sleep, clock=time.monotonic,
        dns_clock=time.perf_counter, now=time.time) -> Result:
    """Run every check in order as one background job and return the verdict. ``on_check(Check)`` is called when a
    check starts and when it ends (from the job's thread). The speed test is saved in ``history`` like any other."""
    checks: dict[str, Check] = {}
    hints: list[Cause] = []
    check = job.token.check

    def show(row: Check):
        checks[row.key] = row
        if on_check:
            on_check(row)

    def begin(key: str, **fields):
        start = PROGRESS[key][0]
        job.report(start, texts.STEP_MESSAGES[key].format(**fields))
        show(Check(key, RUNNING))

    def done(cause=None, speed_said=None, speed_missing=True):
        return conclude(checks, cause, hints, speed_said, speed_missing)

    # 1. the connection (the computer's own router, even when another one is typed in Settings)
    begin(LINK)
    kind, gateway = system.connection_type(), system.default_gateway()
    typed = ping.typed_router(system, settings)
    row, cause = link_check(kind, gateway)
    show(row)
    if cause:
        return done(cause)
    weak = None
    if kind == platforms.CONNECTION_WIFI:
        show(Check(WIFI, RUNNING))
        link = system.wifi_link()
        show(wifi_check(link))
        weak = weak_signal(link)
    check()

    # 2. the router
    router_address = typed or gateway
    if isinstance(router_address, Unavailable):
        router = Target(ping.ROUTER, None, reason=router_address.reason)
        show(ping_row(router))
    else:
        begin(ROUTER, address=router_address)
        router = _pinged(system, ping.ROUTER, router_address, job, ROUTER, check, sleep, clock)
    cause = router_cause(router, weak)
    if cause:
        show(ping_row(router))
        return done(cause)

    # 3. the internet beyond it
    public_address = ping.public_address(system, settings)
    begin(INTERNET, address=public_address)
    if router.reason == platforms.NO_PING:              # the computer won't send pings at all: don't try again
        public = Target(ping.PUBLIC, public_address, reason=platforms.NO_PING)
    else:
        public = _pinged(system, ping.PUBLIC, public_address, job, INTERNET, check, sleep, clock)
    router_row, public_row, cause = ping_checks(router, public, typed=bool(typed))
    show(router_row)
    show(public_row)
    if cause:
        return done(cause)

    # 4. DNS
    begin(DNS)
    start, end = PROGRESS[DNS]
    trials = dns.run_trials(DNS_NAME, dns.servers_for(system), factory=resolver, clock=dns_clock, check=check,
                            progress=lambda d, t: job.report(start + (end - start) * d / t))
    row, cause, hint = dns_check(dns.find(trials), dns_value(trials))
    show(row)
    if cause:
        return done(cause)
    if hint:
        hints.append(hint)
    if weak is not None:
        hints.append(Cause(Status.WARNING, texts.WIFI_HINT.format(signal=weak), texts.ADVICE_HOME_WIFI))

    # 5. speed
    begin(SPEED)
    if system.program_path(speed.PROGRAM) is None:
        show(Check(SPEED, DONE, Verdict(Status.LIMITED, texts.SPEED_NOT_INSTALLED)))
        return done()
    try:
        outcome = speed_test(system, settings, _Part(job, *PROGRESS[SPEED]), history)
    except Cancelled:
        raise
    except HealthError as error:
        show(Check(SPEED, DONE, Verdict(Status.LIMITED, texts.SPEED_FAILED.format(detail=explain(error)))))
        return done(speed_missing=False)
    usual, problem = None, ''
    if history is not None:
        try:
            earlier = [r for r in history.speedtests(now() - HISTORY_DAYS * histories.DAY)
                       if r.time != outcome.row.time]
            usual = usual_of(earlier, outcome.row.connection)
        except HealthError as error:
            problem = str(error)
    row, status, said = speed_check(outcome.row, outcome.assessment, usual, problem)
    show(row)
    if status in (Status.WARNING, Status.CRITICAL):
        text = said if weak is None else f'{said} {texts.WEAK_WIFI_REASON.format(signal=weak)}'
        advice = texts.ADVICE_SPEED_WIFI if outcome.row.connection == platforms.CONNECTION_WIFI else texts.ADVICE_SPEED
        return done(Cause(status, text, advice))
    compared = usual is not None and usual.download is not None and not problem
    return done(speed_said=texts.AS_USUAL if compared else outcome.assessment.verdict.text)  # the row has the rest


def _pinged(system, key, address, job, step, check, sleep, clock) -> Target:
    start, end = PROGRESS[step]
    found = ping_series(system, address, check=check, sleep=sleep, clock=clock,
                        progress=lambda share: job.report(start + (end - start) * share))
    if isinstance(found, Unavailable):
        return Target(key, address, reason=found.reason)
    return Target(key, address, ping.stats_of(found))
