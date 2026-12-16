"""Alerts, the part without Qt: what the page's verdict says for the state of tray mode and the watch."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from core.alerts import messages, rules
from core.alerts.monitor import OFF, OK, PAUSED, PROBLEM, STARTING, Status
from core.verdict import RANK, Status as Level

from . import texts

TURN_ON, PAUSE, RESUME = 'turn_on', 'pause', 'resume'       # what the page's one button does
SEVERITY = {rules.ROUTER: Level.CRITICAL, rules.INTERNET: Level.CRITICAL}     # every other alert is a warning


@dataclass(frozen=True)
class PageVerdict:
    status: Level
    sentence: str
    summary: str = ''
    action: str | None = None


def _level(key: str) -> Level:
    return SEVERITY.get(rules.kind_of(key), Level.WARNING)


def verdict(wanted: bool, available: bool, watch: Status) -> PageVerdict:
    """The verdict of the page. ``wanted``: tray mode is switched on in Settings; ``available``: this computer has a
    tray; ``watch``: the monitor's status."""
    if watch.state == OFF:
        if not available:
            return PageVerdict(Level.LIMITED, texts.NO_TRAY, texts.NO_TRAY_SUMMARY)
        return PageVerdict(Level.LIMITED, texts.OFF, texts.OFF_SUMMARY, TURN_ON)
    if watch.state == PAUSED:
        return PageVerdict(Level.LIMITED, texts.PAUSED, texts.PAUSED_SUMMARY, RESUME)
    if watch.state == PROBLEM:
        ranked = sorted(watch.problems, key=lambda item: -RANK[_level(item[0])])
        key, detail = ranked[0]
        event = rules.Alert(watch.checked or 0.0, key, rules.ALERT, detail)
        summary = messages.body(event)
        if len(ranked) > 1:
            summary = f'{summary} {texts.MORE_PROBLEMS.format(len(ranked) - 1)}'
        return PageVerdict(_level(key), messages.title(event), summary, PAUSE)
    if watch.state == STARTING or watch.checked is None:
        return PageVerdict(Level.LIMITED, texts.STARTING, texts.STARTING_SUMMARY, PAUSE)
    when = datetime.fromtimestamp(watch.checked).strftime('%H:%M')
    return PageVerdict(Level.GOOD, texts.ALL_GOOD,
                       texts.ALL_GOOD_SUMMARY.format(time=when, seconds=round(rules.INTERVAL)), PAUSE)


def when_text(moment: float, now: float | None = None) -> str:
    """'Today 14:32', or '2026-12-14 09:05' for another day (no month names: the same in both languages)."""
    shown = datetime.fromtimestamp(moment)
    today = datetime.fromtimestamp(now if now is not None else datetime.now().timestamp()).date()
    if shown.date() == today:
        return texts.TODAY.format(time=shown.strftime('%H:%M'))
    return shown.strftime('%Y-%m-%d %H:%M')


def what_text(alert: rules.Alert) -> str:
    return messages.title(alert)
