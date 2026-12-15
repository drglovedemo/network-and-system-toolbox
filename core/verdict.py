"""The one status scale of the whole app: good / warning / critical / limited. No Qt.

A status is always shown as colour + symbol + word, never colour alone (the colours are in ``core.theme``, the
badge in ``core.widgets.StatusBadge``). "Limited" means the app can't see something (it needs admin rights, a missing
helper program, or the computer doesn't offer it); it says nothing about health, so it never makes the overall verdict
worse. There is no made-up health score.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from . import texts


class Status(str, Enum):
    GOOD = 'good'
    WARNING = 'warning'
    CRITICAL = 'critical'
    LIMITED = 'limited'


# How bad each status is, for picking the worst one.
RANK = {Status.GOOD: 0, Status.LIMITED: 1, Status.WARNING: 2, Status.CRITICAL: 3}
SYMBOL = {Status.GOOD: '✓', Status.WARNING: '!', Status.CRITICAL: '✕', Status.LIMITED: '–'}


@dataclass(frozen=True)
class Scale:
    """Where a reading sits on its scale, for a range strip (``core.widgets.ReportTable`` / ``RangeStrip``): the scale
    ends and the healthy band come from the feature's own thresholds, never from new numbers. No Qt, so a feature's
    logic can build it."""
    low: float
    high: float
    band_low: float
    band_high: float
    low_text: str
    high_text: str
    value: float | None
    value_text: str
    unit: str = ''              # added to the numbers the strip's tooltip makes itself


@dataclass(frozen=True)
class Verdict:
    status: Status
    text: str           # one plain sentence: what it is (and, for a problem, what it means)


def word(status: Status) -> str:
    """'Good', 'Warning', … in the language in use."""
    return texts.STATUS_WORDS[status.value]


def label(status: Status) -> str:
    """Symbol and word together, e.g. '✓ Good'."""
    return f'{SYMBOL[status]} {word(status)}'


def worst(statuses) -> Status:
    statuses = list(statuses)
    return max(statuses, key=RANK.__getitem__) if statuses else Status.GOOD


def problems(verdicts) -> list[Verdict]:
    """The warnings and critical ones, worst first (in their original order within a status)."""
    found = [v for v in verdicts if v.status in (Status.WARNING, Status.CRITICAL)]
    return sorted(found, key=lambda v: -RANK[v.status])


def overall(verdicts, all_good: str, more) -> Verdict:
    """One verdict for a whole page: the worst problem's sentence, plus how many more need a look (``more`` is a
    ``language.Plural`` with ``{count}``). Limited parts don't count, unless nothing at all could be read."""
    verdicts = list(verdicts)
    found = problems(verdicts)
    if found:
        text = found[0].text
        if len(found) > 1:
            text += ' ' + more.format(count=len(found) - 1)
        return Verdict(found[0].status, text)
    if verdicts and all(v.status == Status.LIMITED for v in verdicts):
        return Verdict(Status.LIMITED, verdicts[0].text)
    return Verdict(Status.GOOD, all_good)
