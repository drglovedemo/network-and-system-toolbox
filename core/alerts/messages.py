"""The words of one alert: ``title`` and ``body`` for the notification, ``short`` for the tray menu. No Qt. The texts
are read at call time, so they follow the language."""
from __future__ import annotations

from . import rules, texts


def _fields(alert: rules.Alert) -> dict:
    detail = alert.detail or {}
    return {'name': detail.get('name', ''), 'percent': detail.get('percent', ''), 'ms': detail.get('ms', ''),
            'loss': detail.get('loss', '')}


def title(alert: rules.Alert) -> str:
    if alert.event == rules.TEST:
        return texts.TEST_TITLE
    table = texts.RECOVERED_TITLES if alert.event == rules.RECOVERED else texts.TITLES
    return table.get(alert.kind, alert.kind).format(**_fields(alert))


def body(alert: rules.Alert) -> str:
    if alert.event == rules.TEST:
        return texts.TEST_BODY
    fields = _fields(alert)
    if alert.event == rules.RECOVERED:
        return texts.RECOVERED_BODIES.get(alert.kind, '').format(**fields)
    detail = alert.detail or {}
    kind = alert.kind
    if kind == rules.INTERNET and detail.get('router_ok') is not True:
        kind = 'internet_unsure'
    elif kind == rules.SLOW:
        kind = 'slow_both' if detail.get('slow') and detail.get('lossy') else \
               'slow_loss' if detail.get('lossy') else 'slow_delay'
    return texts.BODIES.get(kind, '').format(**fields)


def short(key: str, detail: dict | None = None) -> str:
    """The problem in a few words ('internet not answering'), for the tray menu's status line."""
    name = (detail or {}).get('name', '')
    return texts.SHORT_NAMES.get(rules.kind_of(key), key).format(name=name)


def status_text(state: str, problems, checked: float | None) -> str:
    """The one status line (tray menu, tooltip, the Alerts page). ``problems`` = [(key, detail), …]."""
    from datetime import datetime
    if state == 'paused':
        return texts.STATUS_PAUSED
    if problems:
        names = ', '.join(short(key, detail) for key, detail in problems)
        return texts.STATUS_PROBLEMS.format(len(problems), names=names)
    if checked is None:
        return texts.STATUS_STARTING
    return texts.STATUS_OK.format(time=datetime.fromtimestamp(checked).strftime('%H:%M'))
