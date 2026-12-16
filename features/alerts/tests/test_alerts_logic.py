"""Alerts page logic (no Qt): the verdict for each state of tray mode, and the history's time text."""
from __future__ import annotations

from datetime import datetime

import pytest

from core.alerts import rules
from core.alerts.monitor import OFF, OK, PAUSED, PROBLEM, STARTING, Status
from core.verdict import Status as Level
from features.alerts import logic, texts

NOW = datetime(2026, 12, 15, 14, 32).timestamp()


def watch(state, problems=(), checked=NOW):
    return Status(state, tuple(problems), checked)


def test_each_state_has_its_verdict_and_button():
    assert logic.verdict(False, True, watch(OFF)) == logic.PageVerdict(Level.LIMITED, texts.OFF, texts.OFF_SUMMARY,
                                                                        logic.TURN_ON)
    assert logic.verdict(False, False, watch(OFF)).action is None                    # no tray here: nothing to press
    assert logic.verdict(True, True, watch(PAUSED)).action == logic.RESUME
    assert logic.verdict(True, True, watch(STARTING, checked=None)).sentence == texts.STARTING
    good = logic.verdict(True, True, watch(OK))
    assert good.status == Level.GOOD and good.action == logic.PAUSE and '14:32' in good.summary


def test_the_worst_problem_speaks_first_and_the_rest_are_counted():
    problems = [('disk:C:', {'name': 'C:', 'percent': 4}), ('internet', {'router_ok': True}), ('slow', {'ms': 300})]
    verdict = logic.verdict(True, True, watch(PROBLEM, problems))
    assert verdict.status == Level.CRITICAL and verdict.sentence == 'The internet is not answering'
    assert '2 more problems need a look.' in verdict.summary
    only_disk = logic.verdict(True, True, watch(PROBLEM, problems[:1]))
    assert only_disk.status == Level.WARNING and only_disk.sentence == 'Drive C: is almost full'
    assert 'more problem' not in only_disk.summary


@pytest.mark.parametrize('kind,level', [(rules.ROUTER, Level.CRITICAL), (rules.INTERNET, Level.CRITICAL),
                                        (rules.SLOW, Level.WARNING), (rules.DISK, Level.WARNING),
                                        (rules.BATTERY_LOW, Level.WARNING), (rules.BATTERY_WORN, Level.WARNING)])
def test_severity_of_each_kind(kind, level):
    assert logic._level(kind) == level and logic._level(f'{kind}:X') == level


def test_the_history_shows_today_by_the_hour_and_other_days_by_date():
    assert logic.when_text(NOW, NOW) == 'Today 14:32'
    assert logic.when_text(datetime(2026, 12, 14, 9, 5).timestamp(), NOW) == '2026-12-14 09:05'
