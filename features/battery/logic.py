"""Battery, the part without Qt: the battery's health as a plain verdict, with the numbers underneath.

Health = what the battery holds when full now ÷ what it held when new (``platform.battery()``: Windows asks the battery
driver, a Mac ``ioreg``; on a Mac the system's own "Maximum Capacity" is used when it gives one, so the app shows the
same number as System Settings). The system's own condition ("Service Recommended") is never ignored: it makes the
verdict at least a warning. A computer without a battery is a plain "Limited" fact, not a problem. The first reading
of each day is saved in the history (time, health %, charge cycles; ``core.history``), never on a computer without a
battery; old days go with the rest of the history (``history_days``).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, replace
from datetime import datetime

from core.platform import BATTERY_SERVICE, BATTERY_WORN, NO_BATTERY, NOT_SUPPORTED, BatteryInfo, Unavailable
from core.errors import HealthError
from core.history import BatteryRow, History
from core.verdict import RANK, Status, Verdict

from . import texts

# Thresholds, % of the original capacity. Laptop makers count a battery as worn below 80 % (Apple rates its batteries
# to keep 80 % for their rated cycles and its "Service Recommended" usually appears there; Windows laptop makers'
# warranties use the same line). Below 60 % a day's use is gone by early afternoon: replace it.
GOOD_FROM = 80
CRITICAL_BELOW = 60


@dataclass(frozen=True)
class Scale:
    """Where a reading sits on its scale (the page's range strip); the band comes from the thresholds above."""
    low: float
    high: float
    band_low: float
    band_high: float
    low_text: str
    high_text: str
    value: float
    value_text: str


@dataclass(frozen=True)
class Row:
    key: str                    # a key of ``texts.NAMES``
    value: str                  # the number in words ('92 %', '312', '2 h 15 min', 'Not reported')
    detail: str                 # the dim line under it
    percent: float | None = None            # for the bar (health and charge), None = no bar
    status: Status | None = None            # a badge (health only), None = no badge
    healthy: str = ''                       # the healthy range in words ('' = not judged)
    scale: Scale | None = None              # the range strip (health only), None = no strip

    @property
    def name(self) -> str:
        return texts.NAMES[self.key]


@dataclass(frozen=True)
class Report:
    verdict: Verdict
    note: str                   # why something is missing ('' when nothing is)
    rows: tuple[Row, ...]       # empty on a computer without a battery
    checked: str = ''           # 'Checked: 14:32.'
    not_saved: str = ''         # why today's reading was not saved in the history ('' = saved or nothing to save)
    no_battery: bool = False    # a desktop: a calm fact, not a problem


def health(info: BatteryInfo) -> float | None:
    """% of the original capacity: the system's own figure when it shows one, else full ÷ design; None when unknown."""
    if info.os_health is not None:
        return info.os_health
    if info.design_capacity and info.full_capacity:
        return 100.0 * info.full_capacity / info.design_capacity
    return None


def whole(percent: float) -> int:
    """A percentage as a whole number, halves rounded up (91.5 → 92)."""
    return int(percent + 0.5)


def status_of(percent: float | None, condition: str) -> Status:
    """GOOD / WARNING / CRITICAL from the % of the original capacity and the system's own condition."""
    found = Status.LIMITED
    if percent is not None:
        shown = whole(percent)
        found = Status.GOOD if shown >= GOOD_FROM else Status.WARNING if shown >= CRITICAL_BELOW else Status.CRITICAL
    if condition in (BATTERY_WORN, BATTERY_SERVICE) and RANK[found] < RANK[Status.WARNING]:
        found = Status.WARNING
    return found


def duration(seconds: int) -> str:
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return texts.MINUTES.format(minutes)
    return texts.HOURS_MINUTES.format(hours=minutes // 60, minutes=minutes % 60)


def _verdict(info: BatteryInfo, percent: float | None, status: Status) -> Verdict:
    shown = min(100, whole(percent)) if percent is not None else None
    if info.condition == BATTERY_SERVICE:
        text = texts.OS_SERVICE.format(percent=shown) if shown is not None else texts.OS_SERVICE_NO_NUMBER
        return Verdict(status, text)
    if shown is None:
        return Verdict(status, texts.HEALTH_UNKNOWN)
    if status == Status.CRITICAL:
        return Verdict(status, texts.WORN_OUT.format(percent=shown))
    if status == Status.WARNING:
        if shown >= GOOD_FROM:                              # only the system's own condition says worn
            return Verdict(status, texts.OS_WORN.format(percent=shown))
        return Verdict(status, texts.WORN.format(percent=shown))
    return Verdict(status, texts.HEALTHY.format(percent=shown))


def _health_row(info: BatteryInfo, percent: float | None, status: Status) -> Row:
    lines = []
    if info.design_capacity and info.full_capacity:
        numbers = {'full': f'{info.full_capacity:,}', 'design': f'{info.design_capacity:,}', 'unit': info.unit}
        lines.append((texts.HOLDS if info.unit else texts.HOLDS_RELATIVE).format(**numbers))
    if info.os_health is not None:
        lines.append(texts.SYSTEM_SHOWS.format(percent=whole(info.os_health)))
    if info.condition in texts.SYSTEM_SAYS:
        lines.append(texts.SYSTEM_SAYS[info.condition])
    value = texts.PERCENT.format(percent=whole(percent)) if percent is not None else texts.NOT_REPORTED
    scale = None
    if percent is not None:
        scale = Scale(0, 100, GOOD_FROM, 100, texts.PERCENT.format(percent=0), texts.PERCENT.format(percent=100),
                      min(100.0, percent), value)
    return Row('health', value, ' '.join(lines), min(100.0, percent) if percent is not None else None, status,
               texts.AT_LEAST.format(percent=GOOD_FROM), scale)


def _charge_rows(info: BatteryInfo) -> tuple[Row, ...]:
    cycles = Row('cycles', f'{info.cycles:,}' if info.cycles is not None else texts.NOT_REPORTED,
                 texts.CYCLES_NOTE if info.cycles is not None else texts.CYCLES_UNKNOWN)
    if info.plugged:
        state = (texts.PLUGGED_CHARGING if info.charging else
                 texts.PLUGGED_NOT_CHARGING if info.charging is False else texts.PLUGGED)
    else:
        state = texts.ON_BATTERY if info.plugged is False else ''
    charge = Row('charge', texts.PERCENT.format(percent=whole(info.percent)) if info.percent is not None
                 else texts.NOT_REPORTED, state, info.percent)
    if info.seconds_left:
        time = Row('time', duration(info.seconds_left), texts.TIME_ESTIMATE)
    else:
        time = Row('time', texts.NOT_REPORTED, texts.TIME_PLUGGED if info.plugged else texts.TIME_NONE)
    return cycles, charge, time


def judge(answer, checked: str = '') -> Report:
    """``platform.battery()``'s answer (a BatteryInfo or Unavailable) → verdict, note and rows. ``checked``: the
    time of the reading in words ('14:32')."""
    when = texts.CHECKED_AT.format(time=checked) if checked else ''
    if isinstance(answer, Unavailable):
        if answer.reason == NO_BATTERY:
            return Report(Verdict(Status.LIMITED, texts.NO_BATTERY), texts.NO_BATTERY_NOTE, (), when, no_battery=True)
        reasons = texts.UNREADABLE_REASONS
        return Report(Verdict(Status.LIMITED, texts.UNREADABLE), reasons.get(answer.reason, reasons[NOT_SUPPORTED]),
                      (), when)
    percent = health(answer)
    status = status_of(percent, answer.condition)
    note = ''
    if percent is None and answer.condition != BATTERY_SERVICE:
        reason = answer.details.reason if answer.details else NOT_SUPPORTED
        note = texts.REASONS.get(reason, texts.REASONS[NOT_SUPPORTED])
    rows = (_health_row(answer, percent, status),) + _charge_rows(answer)
    return Report(_verdict(answer, percent, status), note, rows, when)


def save_day(answer, history: History, keep_days: float, now: float) -> None:
    """Keep the first reading of the day (health %, cycles) and prune old history. Nothing when there is no battery or
    nothing worth keeping. Raises HealthError when the history cannot be written."""
    if not isinstance(answer, BatteryInfo):
        return
    percent = health(answer)
    if percent is None and answer.cycles is None:
        return
    if history.add_battery_day(BatteryRow(int(now), round(percent, 1) if percent is not None else None,
                                          answer.cycles)):
        history.prune(keep_days)


def read(platform, history: History | None = None, keep_days: float = 365, now: float | None = None) -> Report:
    """Ask the computer (slow on a Mac: two programs run), judge the answer and keep the day's reading. Runs as a
    background job. A history that cannot be written never hides the battery: the note says so."""
    answer = platform.battery()
    now = time.time() if now is None else now
    report = judge(answer, datetime.fromtimestamp(now).strftime('%H:%M'))
    try:
        save_day(answer, history or History(), keep_days, now)
    except HealthError as error:
        report = replace(report, not_saved=texts.NOT_SAVED.format(detail=error))
    return report

