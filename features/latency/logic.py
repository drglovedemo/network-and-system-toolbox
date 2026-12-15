"""Latency monitor, the part without Qt: ``Monitor.sample()`` pings the router and one public server (both at the
same time) and returns a ``Snapshot`` that the page only has to show. It runs once a second on a background thread
(``core.jobs.Ticker``).

The verdict says which side is bad, by comparing the two targets over the last minute (plain thresholds in
``core.checks.ping``, shared with the slow-internet wizard; no made-up score):

- the router answers badly or not at all → the problem is in the home network (Wi-Fi, cable, router);
- the router is fine but the internet answers badly or not at all → the problem is beyond the router: the internet
  provider (or the server pinged);
- a router that does not answer pings while the internet works is not a problem (many routers ignore pings): the
  home network just could not be checked.

Every minute is also saved as a summary in ``core.history`` (not every ping), with the kind of connection.
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from core import history as histories
from core import platform as platforms
from core.checks import format_ms, format_percent   # noqa: F401 (the page and tests use them from here)
from core.checks.ping import (DEFAULT_PUBLIC, DOWN_AFTER, LOSS_CRITICAL, LOSS_WARNING, MIN_SAMPLES,  # noqa: F401
                              PING_TIMEOUT, PUBLIC, PUBLIC_DELAY_CRITICAL, PUBLIC_DELAY_WARNING, ROUTER,
                              ROUTER_DELAY_CRITICAL, ROUTER_DELAY_WARNING, Stats, public_address, stats_of, status_of,
                              thresholds, typed_router)
from core.errors import HealthError, explain
from core.platform import PingResult, Unavailable
from core.verdict import Status, Verdict

from . import texts

VERDICT_WINDOW = 60             # the verdict looks at the last 60 pings (one a second) of each target
MAX_SAMPLES = 3600              # the timeline keeps the last hour
GATEWAY_EVERY = 10.0            # seconds between asking the computer which router it uses
CONNECTION_EVERY = 30.0         # seconds between asking which kind of connection it is
PRUNE_EVERY = 86400.0           # seconds between deleting history older than the history length


@dataclass(frozen=True)
class Sample:
    """One second: the answers to the pings. ``None`` = that target was not pinged (no address, or not allowed)."""
    time: float                 # seconds since 1970
    router: PingResult | None
    public: PingResult | None


@dataclass(frozen=True)
class Target:
    key: str                    # ROUTER or PUBLIC
    address: str | None
    stats: Stats | None
    status: Status
    reason: str | None = None   # a core.platform reason code when it could not be pinged at all

    @property
    def ready(self) -> bool:
        return self.stats is not None and self.stats.sent >= MIN_SAMPLES


@dataclass(frozen=True)
class Row:
    key: str
    name: str
    address: str
    value: str
    verdict: Verdict


@dataclass(frozen=True)
class Scale:
    """Where a reading can sit, and its healthy part, for the page's range strip. The ends are the thresholds:
    0 to the critical limit, healthy up to the warning limit (lower is better)."""
    low: float
    high: float
    band_low: float
    band_high: float
    low_text: str
    high_text: str


@dataclass(frozen=True)
class Reading:
    """One line of the page's report table: the delay or the lost pings of one target, judged on its own."""
    key: str                    # 'router_delay', 'router_loss', 'public_delay', 'public_loss'
    name: str
    note: str                   # the address, on the delay line ('' on the lost-pings line)
    value: str
    status: Status | None       # None: still measuring
    reason: str                 # why it is not good ('' when good)
    healthy: str                # the healthy range in words
    scale: Scale
    reading: float | None       # where the tick sits on the scale
    reading_text: str


@dataclass(frozen=True)
class Snapshot:
    verdict: Verdict | None     # None until there are enough pings
    rows: tuple[Row, ...]
    samples: tuple[Sample, ...]
    connection: str             # core.platform CONNECTION_* value
    history_problem: str = ''   # why the minute summaries could not be saved, '' when fine
    readings: tuple[Reading, ...] = ()


# ---------- the rules ----------

def make_target(key: str, address: str | None, pings, reason: str | None = None) -> Target:
    stats = stats_of(pings)
    if stats is None or reason:
        return Target(key, address, stats, Status.LIMITED, reason)
    return Target(key, address, stats, status_of(stats, *thresholds(key)) if stats.sent >= MIN_SAMPLES
                  else Status.LIMITED)


def detail(target: Target) -> str:
    """What is wrong with a target, in words: '12 % of pings are lost, and pings take 140 ms'."""
    stats, parts = target.stats, []
    if stats.loss >= LOSS_WARNING:
        parts.append(texts.DETAIL_LOSS.format(percent=format_percent(stats.loss)))
    if stats.average is not None and stats.average >= thresholds(target.key)[0]:
        parts.append(texts.DETAIL_SLOW.format(ms=format_ms(stats.average)))
    return texts.DETAIL_AND.format(first=parts[0], second=parts[1]) if len(parts) == 2 else (parts[0] if parts else '')


def limited(reason: str) -> Verdict:
    return Verdict(Status.LIMITED, texts.REASONS.get(reason, texts.REASONS['not_supported']))


def router_is_silent(router: Target, public: Target) -> bool:
    """The router does not answer pings but the internet does: the router just ignores pings (many do)."""
    return bool(router.ready and router.stats.down and public.ready and not public.stats.down)


def verdict_for(router: Target, public: Target) -> Verdict | None:
    """The one sentence at the top. None while there are not enough pings yet."""
    if public.reason:
        return limited(public.reason)
    if (router.address and not router.ready and not router.reason) or not public.ready:
        return None
    if router.reason or router_is_silent(router, public):
        # The router could not be checked: only the internet side says anything.
        if public.stats.down:
            return Verdict(Status.CRITICAL, texts.UNSURE_DOWN)
        if public.status in (Status.WARNING, Status.CRITICAL):
            return Verdict(public.status, texts.UNSURE_BAD.format(detail=detail(public)))
        return Verdict(Status.GOOD, texts.UNSURE_GOOD.format(ms=format_ms(public.stats.average or 0)))
    if router.stats.down:
        return Verdict(Status.CRITICAL, texts.ROUTER_DOWN)
    if router.status in (Status.WARNING, Status.CRITICAL):
        return Verdict(router.status, texts.ROUTER_BAD.format(detail=detail(router)))
    if public.stats.down:
        return Verdict(Status.CRITICAL, texts.INTERNET_DOWN)
    if public.status in (Status.WARNING, Status.CRITICAL):
        return Verdict(public.status, texts.INTERNET_BAD.format(detail=detail(public)))
    return Verdict(Status.GOOD, texts.ALL_GOOD.format(router=format_ms(router.stats.average or 0),
                                                       internet=format_ms(public.stats.average or 0)))


def row_for(target: Target, silent: bool = False) -> Row:
    name = texts.ROUTER_NAME if target.key == ROUTER else texts.PUBLIC_NAME
    address = target.address or texts.NO_ADDRESS
    if target.reason:
        return Row(target.key, name, address, texts.NOT_READ, limited(target.reason))
    stats = target.stats
    if stats is None or not target.ready:
        return Row(target.key, name, address, texts.MEASURING, Verdict(Status.LIMITED, texts.MEASURING))
    latest = texts.MS.format(ms=format_ms(stats.latest)) if stats.latest is not None else texts.NO_ANSWER
    if stats.average is None:
        value = texts.VALUE_NONE.format(latest=latest, loss=format_percent(stats.loss))
    else:
        value = texts.VALUE.format(latest=latest, average=format_ms(stats.average), loss=format_percent(stats.loss))
    if silent:
        return Row(target.key, name, address, value, Verdict(Status.LIMITED, texts.ROUTER_SILENT))
    if stats.down:
        return Row(target.key, name, address, value, Verdict(Status.CRITICAL, texts.ROW_DOWN))
    if target.status == Status.GOOD:
        return Row(target.key, name, address, value, Verdict(Status.GOOD, texts.OK))
    return Row(target.key, name, address, value, Verdict(target.status, detail(target).capitalize() + '.'))


def _level(value: float, warning: float, critical: float) -> Status:
    return Status.CRITICAL if value >= critical else Status.WARNING if value >= warning else Status.GOOD


def delay_scale(key: str) -> Scale:
    warning, critical = thresholds(key)
    return Scale(0, critical, 0, warning, texts.MS.format(ms=0), texts.MS.format(ms=format_ms(critical)))


def loss_scale() -> Scale:
    return Scale(0, LOSS_CRITICAL, 0, LOSS_WARNING, texts.PERCENT.format(n=0),
                 texts.PERCENT.format(n=format_percent(LOSS_CRITICAL)))


def readings_for(target: Target, silent: bool = False) -> tuple[Reading, Reading]:
    """The target's delay and lost pings as two report lines, each against its own healthy range (the same
    thresholds as the verdict: ``core.checks.ping``)."""
    router = target.key == ROUTER
    names = (texts.ROUTER_DELAY, texts.ROUTER_LOSS) if router else (texts.PUBLIC_DELAY, texts.PUBLIC_LOSS)
    address = target.address or texts.NO_ADDRESS
    warning, _critical = thresholds(target.key)
    healthy = (texts.HEALTHY_DELAY.format(ms=format_ms(warning)),
               texts.HEALTHY_LOSS.format(percent=format_percent(LOSS_WARNING)))
    scales = (delay_scale(target.key), loss_scale())

    def pair(statuses, values, reasons, ticks=(None, None), tick_texts=('', '')):
        return tuple(Reading(f'{target.key}_{kind}', names[i], address if i == 0 else '', values[i], statuses[i],
                             reasons[i], healthy[i], scales[i], ticks[i], tick_texts[i])
                     for i, kind in enumerate(('delay', 'loss')))

    if target.reason:
        return pair((Status.LIMITED, Status.LIMITED), (texts.NOT_READ, texts.NOT_READ),
                    (limited(target.reason).text, ''))
    stats = target.stats
    if stats is None or not target.ready:
        return pair((None, None), (texts.MEASURING, texts.MEASURING), ('', ''))
    latest = texts.MS.format(ms=format_ms(stats.latest)) if stats.latest is not None else texts.NO_ANSWER
    loss_value = texts.LOSS_VALUE.format(percent=format_percent(stats.loss), lost=stats.lost, sent=stats.sent)
    loss_text = texts.PERCENT.format(n=format_percent(stats.loss))
    if stats.average is None:
        delay_value, delay_tick, delay_text = texts.NOW_ONLY.format(latest=latest), None, ''
    else:
        delay_value = texts.DELAY_VALUE.format(average=format_ms(stats.average), latest=latest)
        delay_tick, delay_text = stats.average, texts.MS.format(ms=format_ms(stats.average))
    ticks, tick_texts = (delay_tick, stats.loss), (delay_text, loss_text)
    if silent:
        return pair((Status.LIMITED, Status.LIMITED), (delay_value, loss_value), (texts.ROUTER_SILENT, ''))
    if stats.down:
        return pair((Status.CRITICAL, Status.CRITICAL), (delay_value, loss_value), (texts.ROW_DOWN, ''), ticks,
                    tick_texts)
    delay = Status.GOOD if stats.average is None else _level(stats.average, *thresholds(target.key))
    loss = _level(stats.loss, LOSS_WARNING, LOSS_CRITICAL)
    reasons = ('' if delay == Status.GOOD else texts.SLOW_REASON.format(ms=format_ms(stats.average)),
               '' if loss == Status.GOOD else texts.LOSS_REASON.format(lost=stats.lost, sent=stats.sent))
    return pair((delay, loss), (delay_value, loss_value), reasons, ticks, tick_texts)


def lost_runs(samples, key: str) -> list[tuple[float, float, int]]:
    """Runs of consecutive lost pings of one target (ROUTER or PUBLIC), oldest first: (time of the first lost ping,
    time of the last, how many). A target that was not pinged in a second does not break a run."""
    runs: list[list] = []
    open_run = False
    for sample in samples:
        ping = getattr(sample, key)
        if ping is None:
            continue
        if ping.ok:
            open_run = False
        elif open_run:
            runs[-1][1] = sample.time
            runs[-1][2] += 1
        else:
            runs.append([sample.time, sample.time, 1])
            open_run = True
    return [tuple(run) for run in runs]


# ---------- the minute summaries ----------

class _Minute:
    """What one target did during one minute so far."""

    def __init__(self, address: str, connection: str):
        self.address, self.connection = address, connection
        self.sent = self.lost = 0
        self.total = 0.0
        self.highest: float | None = None

    def add(self, ping: PingResult):
        self.sent += 1
        if not ping.ok:
            self.lost += 1
            return
        self.total += ping.ms
        self.highest = ping.ms if self.highest is None else max(self.highest, ping.ms)

    def row(self, minute: int, target: str) -> histories.LatencyRow:
        answered = self.sent - self.lost
        return histories.LatencyRow(minute, target, self.address, self.connection, self.sent, self.lost,
                                    self.total / answered if answered else None, self.highest)


# ---------- sampling ----------

class Monitor:
    """Pings both targets once per ``sample()`` call and keeps the last hour. ``settings`` gives the targets (``''``
    for the router means "the one the computer uses"); ``history`` (optional) gets one summary per minute."""

    def __init__(self, system=None, settings=None, history: histories.History | None = None, *,
                 clock=time.time):
        self.system = system or platforms.current()
        self.settings = settings
        self.history = history
        self.clock = clock
        self.samples: deque[Sample] = deque(maxlen=MAX_SAMPLES)
        self.history_problem = ''
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='ping')
        self._gateway: str | Unavailable | None = None
        self._gateway_at = -math.inf
        self._connection = platforms.CONNECTION_UNKNOWN
        self._connection_at = -math.inf
        self._lock = threading.RLock()          # the window thread saves the minute (close) while a ping is counted
        self._minute: int | None = None
        self._summary: dict[str, _Minute] = {}
        self._pruned_at = -math.inf
        self._unavailable: dict[str, str] = {}
        self._addresses: dict[str, str | None] = {ROUTER: None, PUBLIC: None}

    # ----- the targets -----

    def _router_address(self, now: float) -> str | Unavailable:
        typed = typed_router(self.system, self.settings)
        if typed:
            return typed
        if self._gateway is None or now - self._gateway_at >= GATEWAY_EVERY:
            self._gateway, self._gateway_at = self.system.default_gateway(), now
        return self._gateway

    def _public_address(self) -> str:
        return public_address(self.system, self.settings)

    # ----- one reading -----

    def sample(self) -> Snapshot:
        now = self.clock()
        router = self._router_address(now)
        addresses = {ROUTER: None if isinstance(router, Unavailable) else router, PUBLIC: self._public_address()}
        self._unavailable = {ROUTER: router.reason} if isinstance(router, Unavailable) else {}
        if now - self._connection_at >= CONNECTION_EVERY:
            self._connection, self._connection_at = self.system.connection_type(), now
        jobs = {key: self._pool.submit(self.system.ping, address, PING_TIMEOUT)
                for key, address in addresses.items() if address}
        pings: dict[str, PingResult | None] = {ROUTER: None, PUBLIC: None}
        for key, job in jobs.items():
            result = job.result()
            if isinstance(result, Unavailable):
                self._unavailable[key] = result.reason
            else:
                pings[key] = result
        self._addresses = addresses
        sample = Sample(now, pings[ROUTER], pings[PUBLIC])
        self.samples.append(sample)
        self._remember_minute(sample, addresses)
        self._prune(now)
        return self.snapshot(addresses)

    def snapshot(self, addresses=None) -> Snapshot:
        addresses = addresses or self._addresses
        recent = list(self.samples)[-VERDICT_WINDOW:]
        targets = {}
        for key in (ROUTER, PUBLIC):
            pings = [getattr(s, key) for s in recent if getattr(s, key) is not None]
            targets[key] = make_target(key, addresses[key], pings, self._unavailable.get(key))
        router, public = targets[ROUTER], targets[PUBLIC]
        silent = router_is_silent(router, public)
        rows = (row_for(router, silent), row_for(public))
        return Snapshot(verdict_for(router, public), rows, tuple(self.samples), self._connection,
                        self.history_problem, readings_for(router, silent) + readings_for(public))

    # ----- history -----

    def _remember_minute(self, sample: Sample, addresses):
        minute = int(sample.time // 60) * 60
        with self._lock:
            if self._minute is not None and minute != self._minute:
                self.flush()
            self._minute = minute
            for key in (ROUTER, PUBLIC):
                ping = getattr(sample, key)
                if ping is not None:
                    self._summary.setdefault(key, _Minute(addresses[key], self._connection)).add(ping)

    def flush(self):
        """Save the minute in progress (called at each new minute, and when the window closes)."""
        with self._lock:
            if self.history is None or self._minute is None or not self._summary:
                self._summary = {}
                return
            rows = [summary.row(self._minute, key) for key, summary in self._summary.items()]
            self._summary = {}
        try:
            self.history.add_latency(rows)
            self.history_problem = ''
        except HealthError as error:
            self.history_problem = str(error)

    def _prune(self, now: float):
        """Delete history older than the history length, once a day."""
        if self.history is None or now - self._pruned_at < PRUNE_EVERY:
            return
        self._pruned_at = now
        try:
            days = float(self.settings.get('history_days', 365)) if self.settings is not None else 365.0
            self.history.prune(days)
        except (HealthError, ValueError, TypeError) as error:
            self.history_problem = explain(error)

    def close(self):
        self.flush()
        self._pool.shutdown(wait=False)
