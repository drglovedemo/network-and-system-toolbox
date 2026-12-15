"""Disk health: each drive's readings → a verdict in plain words, the numbers, and the history. No Qt.

``read()`` asks the platform for every physical drive (the system's own flag and, where it gives them without admin
rights, the numbers: on Windows the NVMe health log), then smartctl when it is on this computer (more numbers; a drive
it may not open keeps the system's reading). Both readings of the same drive are joined by serial number. ``judge()``
turns one drive into findings with the thresholds below; ``read()`` saves one ``DiskHealthRow`` per drive and compares
it with that drive's previous saved check (bad sectors or data errors that grew = critical).

Drives are told apart in the history by model + the first 8 characters of the SHA-256 of the serial number
(``drive_key``); the serial itself is never saved or shown.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, replace
from datetime import datetime

from core.errors import HealthError
from core.history import DiskHealthRow, History
from core.platform import (DRIVE_HDD, DRIVE_NVME, DRIVE_SSD, NOT_SUPPORTED, OS_FAILING, OS_HEALTHY, OS_WARNING,
                           DriveHealth, Unavailable)
from core.verdict import RANK, Status, Verdict, overall

from . import smartctl, texts

# ----- thresholds (each with its reason) -----
# Any bad sector the drive had to replace, still waits to replace or could not read means it is losing data: warning.
# If that number grew since the last check, the drive is getting worse: critical.
# NVMe "percentage used" is the drive maker's estimate of rated write life used: from 90 % plan a replacement
# (warning); 100 % = rated life reached (critical). Spare below the drive's own threshold is the drive's own alarm.
USED_WARNING, USED_CRITICAL = 90, 100
# Temperature: the drive's own limits when it reports them (Windows asks NVMe drives for theirs), else typical ones:
# NVMe SSDs throttle around 70-80 °C, SATA SSDs are rated to about 70 °C, hard drives wear faster above 50 °C.
TEMPERATURE_LIMITS = {DRIVE_NVME: (70.0, 80.0), DRIVE_SSD: (60.0, 70.0), DRIVE_HDD: (50.0, 60.0)}
DEFAULT_LIMITS = (60.0, 70.0)
SANE_LIMITS = (40.0, 125.0)                 # a reported limit outside this is ignored (some drives report 0 or nonsense)

# NVMe critical-warning bits (NVMe spec, health log byte 0)
CW_SPARE, CW_TEMPERATURE, CW_RELIABILITY, CW_READ_ONLY, CW_BACKUP = 1, 2, 4, 8, 16
GROWING_FIELDS = ('reallocated', 'pending', 'uncorrectable', 'media_errors')


@dataclass(frozen=True)
class Scale:
    """Where a reading sits on its scale (for the page's range strip): the ends and the healthy band come from the
    thresholds above, never from new numbers."""
    low: float
    high: float
    band_low: float
    band_high: float
    low_text: str
    high_text: str
    value: float
    value_text: str


@dataclass(frozen=True)
class Check:
    """One row of a drive's report: what was checked, the result, the healthy range in words, and why (non-good)."""
    key: str                        # a key of ``texts.CHECKS``
    status: Status
    result: str
    healthy: str
    reasons: tuple = ()             # the finding sentences that belong to this row
    scale: Scale | None = None      # None: no honest scale (a count, a flag): no strip

    @property
    def name(self) -> str:
        return texts.CHECKS[self.key]


@dataclass(frozen=True)
class DriveReport:
    key: str                        # model + short hash of the serial: the drive's name in the history
    name: str                       # 'Drive C:' or the model
    description: str                # 'NVMe SSD · Model' (+ external)
    verdict: Verdict                # the worst finding (or Good / Limited)
    findings: tuple                 # every Verdict found, worst first
    numbers: str                    # '53 °C · on for 7,901 hours · …'
    saved: str = ''                 # '12 checks saved since 3 Dec 2026'
    row: DiskHealthRow | None = None
    checks: tuple = ()              # the report rows (``Check``), in page order
    facts: str = ''                 # the numbers that are not judged: '7,901 hours on · 113 unsafe shutdowns · …'
    limited: str = ''               # why only part of the drive could be read ('' when read in full)


@dataclass(frozen=True)
class Snapshot:
    verdict: Verdict
    drives: tuple
    checked: str = ''               # 'Checked at 14:05.'
    not_saved: str = ''             # why the history could not be written ('' = saved)


# ----- naming -----

def drive_key(drive: DriveHealth) -> str:
    model = drive.model or texts.KINDS.get(drive.kind, drive.kind)
    if drive.serial:
        return f'{model} · {hashlib.sha256(drive.serial.encode("utf-8")).hexdigest()[:8]}'
    return f'{model} · {drive.id}'


def drive_name(drive: DriveHealth) -> str:
    if drive.volumes:
        return texts.DRIVE_LETTERS.format(letters=', '.join(drive.volumes))
    return drive.model or texts.DRIVE_UNNAMED.format(id=drive.id)


def description(drive: DriveHealth) -> str:
    kind = texts.KINDS.get(drive.kind, texts.KINDS['other'])
    if drive.external:
        kind = f'{kind} ({texts.EXTERNAL})'
    return texts.SEPARATOR.join(p for p in (kind, drive.model if drive.volumes else '') if p)


# ----- joining the system's reading with smartctl's -----

def _same(serial_a: str, serial_b: str) -> bool:
    clean = lambda s: ''.join(ch for ch in s.upper() if ch.isalnum())       # Windows adds '_' and '.' in NVMe serials
    return bool(clean(serial_a)) and clean(serial_a) == clean(serial_b)


def merge(native: list, extra: list) -> list:
    """The system's drives, each with smartctl's numbers when smartctl read the same drive (same serial, else the
    only drive with the same model). Drives only smartctl saw are added at the end."""
    extra = [d for d in extra if isinstance(d, DriveHealth)]
    used: set[int] = set()
    joined = []
    for drive in native:
        match = next((i for i, e in enumerate(extra) if i not in used and _same(e.serial, drive.serial)), None)
        if match is None and drive.model:
            same_model = [i for i, e in enumerate(extra) if i not in used and e.model == drive.model]
            same_native = [d for d in native if d.model == drive.model]
            if len(same_model) == 1 and len(same_native) == 1:
                match = same_model[0]
        if match is None:
            joined.append(drive)
            continue
        used.add(match)
        better = extra[match]
        numbers = {name: getattr(better, name) for name in better.__dataclass_fields__
                   if name not in ('id', 'model', 'serial', 'kind', 'external', 'volumes', 'os_status')
                   and getattr(better, name) not in (None, ())}
        joined.append(replace(drive, **numbers, kind=drive.kind if better.kind == 'other' else better.kind,
                              missing=None))
    joined += [e for i, e in enumerate(extra) if i not in used]
    return joined


# ----- judging one drive -----

def temperature_limits(drive: DriveHealth) -> tuple[float, float]:
    warning, critical = TEMPERATURE_LIMITS.get(drive.kind, DEFAULT_LIMITS)
    low, high = SANE_LIMITS
    if drive.temperature_warning is not None and low <= drive.temperature_warning <= high:
        warning = drive.temperature_warning
    if drive.temperature_critical is not None and low <= drive.temperature_critical <= high:
        critical = drive.temperature_critical
    return warning, max(warning, critical)


def judge(drive: DriveHealth, previous: DiskHealthRow | None = None) -> list[Verdict]:
    """Every problem found on one drive (worst first); [] when nothing is wrong."""
    return [verdict for _, verdict in tagged_findings(drive, previous)]


ROW_OF = {'reallocated': 'sectors', 'pending': 'sectors', 'uncorrectable': 'sectors', 'media_errors': 'errors'}


def tagged_findings(drive: DriveHealth, previous: DiskHealthRow | None = None) -> list[tuple[str, Verdict]]:
    """Every problem found on one drive as (report row key, Verdict), worst first."""
    name = drive_name(drive)
    found: list[tuple[str, Verdict]] = []

    def add(status, text, key='own', **fields):
        found.append((key, Verdict(status, text.format(drive=name, **fields))))

    if drive.os_status == OS_FAILING:
        add(Status.CRITICAL, texts.OS_FAILING)
    if drive.smart_passed is False:
        add(Status.CRITICAL, texts.SMART_FAILED)
    if drive.failing_attributes:
        add(Status.CRITICAL, texts.FAILING_PARTS, names=', '.join(drive.failing_attributes))
    bits = drive.critical_warning or 0
    low_spare = (drive.available_spare is not None and drive.spare_threshold is not None
                 and drive.available_spare < drive.spare_threshold)
    if bits & CW_SPARE or low_spare:
        add(Status.CRITICAL, texts.LOW_SPARE, 'spare', spare=drive.available_spare if drive.available_spare is not None else '?')
    if bits & CW_RELIABILITY:
        add(Status.CRITICAL, texts.DEGRADED)
    if bits & CW_READ_ONLY:
        add(Status.CRITICAL, texts.READ_ONLY)
    if drive.percentage_used is not None and drive.percentage_used >= USED_CRITICAL:
        add(Status.CRITICAL, texts.WORN_OUT, 'used', percent=drive.percentage_used)
    if previous is not None:
        for field in GROWING_FIELDS:
            before, now = getattr(previous, field), getattr(drive, field)
            if before is not None and now is not None and now > before:
                add(Status.CRITICAL, texts.GROWING, ROW_OF[field], what=texts.WHAT[field], before=f'{before:,}', now=f'{now:,}',
                    date=day_text(previous.time))
    warning, critical = temperature_limits(drive)
    if drive.temperature is not None and drive.temperature >= critical:
        add(Status.CRITICAL, texts.HOT, 'temperature', temperature=texts.TEMPERATURE.format(value=f'{drive.temperature:.0f}'))
    elif drive.temperature is not None and drive.temperature >= warning:
        add(Status.WARNING, texts.WARM, 'temperature', temperature=texts.TEMPERATURE.format(value=f'{drive.temperature:.0f}'))
    if drive.os_status == OS_WARNING:
        add(Status.WARNING, texts.OS_WARNING)
    for field, text in (('reallocated', texts.REALLOCATED), ('pending', texts.PENDING),
                        ('uncorrectable', texts.UNREADABLE), ('media_errors', texts.MEDIA_ERRORS)):
        count = getattr(drive, field)
        if count:
            found.append((ROW_OF[field], Verdict(Status.WARNING, plural(text, count, drive=name))))
    if drive.percentage_used is not None and USED_WARNING <= drive.percentage_used < USED_CRITICAL:
        add(Status.WARNING, texts.WEARING, 'used', percent=drive.percentage_used)
    hot_now = drive.temperature is not None and drive.temperature >= warning
    if bits & CW_TEMPERATURE and not hot_now:          # already said when it is hot right now
        add(Status.WARNING, texts.WAS_HOT)
    if bits & CW_BACKUP:
        add(Status.WARNING, texts.BACKUP_FAILED)
    return sorted(found, key=lambda pair: -RANK[pair[1].status])


def verdict_for(drive: DriveHealth, findings: list[Verdict]) -> Verdict:
    """The drive's own line: its worst problem, else Good, else Limited (only the flag was read) with the reason."""
    if findings:
        return findings[0]
    name = drive_name(drive)
    if drive.missing is not None:
        reason = texts.REASONS.get(drive.missing.reason, texts.REASONS[NOT_SUPPORTED])
        text = texts.LIMITED_HEALTHY if drive.os_status == OS_HEALTHY else texts.LIMITED_UNKNOWN
        return Verdict(Status.LIMITED, text.format(drive=name, reason=reason))
    return Verdict(Status.GOOD, texts.GOOD.format(drive=name))


# ----- the report rows -----

def _worst(found: list[Verdict], default: Status) -> Status:
    return max((v.status for v in found), key=lambda status: RANK[status], default=default)


def checks(drive: DriveHealth, tagged: list[tuple[str, Verdict]]) -> tuple[Check, ...]:
    """The drive's report rows: its own check first, then each reading it gave (temperature, lifespan used, spare,
    bad sectors, data errors). A finding whose reading has no row of its own goes on the first row."""
    rows: list[Check] = []

    def found(key):
        return [v for k, v in tagged if k == key]

    def add(key, result, healthy, scale=None):
        here = found(key)
        rows.append(Check(key, _worst(here, Status.GOOD), result, healthy, tuple(v.text for v in here), scale))

    if drive.temperature is not None:
        warning, critical = temperature_limits(drive)
        value = texts.TEMPERATURE.format(value=f'{drive.temperature:.0f}')
        add('temperature', value, texts.HEALTHY_UNDER.format(value=texts.TEMPERATURE.format(value=f'{warning:.0f}')),
            Scale(0, critical, 0, warning, texts.TEMPERATURE.format(value=0),
                  texts.TEMPERATURE.format(value=f'{critical:.0f}'), drive.temperature, value))
    if drive.percentage_used is not None:
        value = texts.PERCENT.format(value=drive.percentage_used)
        add('used', value, texts.HEALTHY_UNDER.format(value=texts.PERCENT.format(value=USED_WARNING)),
            Scale(0, 100, 0, USED_WARNING, texts.PERCENT.format(value=0), texts.SCALE_USED, drive.percentage_used,
                  value))
    if drive.available_spare is not None:
        value = texts.PERCENT.format(value=drive.available_spare)
        threshold = drive.spare_threshold
        if threshold is not None and 0 <= threshold < 100:
            add('spare', value, texts.HEALTHY_FROM.format(value=texts.PERCENT.format(value=threshold)),
                Scale(0, 100, threshold, 100, texts.PERCENT.format(value=0), texts.SCALE_SPARE, drive.available_spare,
                      value))
        else:
            add('spare', value, texts.NO_LIMIT)
    sectors = [getattr(drive, f) for f in ('reallocated', 'pending', 'uncorrectable')]
    if any(count is not None for count in sectors):
        add('sectors', f'{sum(c or 0 for c in sectors):,}', texts.HEALTHY_NONE)
    if drive.media_errors is not None:
        add('errors', f'{drive.media_errors:,}', texts.HEALTHY_NONE)
    shown = {row.key for row in rows}
    own = [v for k, v in tagged if k == 'own' or k not in shown]
    if own:
        status = _worst(own, Status.GOOD)
        result = texts.OWN_RESULTS[status.value]
    elif drive.missing is not None:
        status = Status.LIMITED
        result = texts.OWN_RESULTS['flag_ok' if drive.os_status == OS_HEALTHY else 'unknown']
    else:
        status, result = Status.GOOD, texts.OWN_RESULTS['good']
    first = Check('own', status, result, texts.HEALTHY_OWN, tuple(v.text for v in own))
    return (first, *rows)


def facts(drive: DriveHealth) -> str:
    """The numbers the page shows but does not judge, and who read them."""
    parts = []
    if drive.power_on_hours is not None:
        parts.append(plural(texts.HOURS, drive.power_on_hours))
    if drive.unsafe_shutdowns is not None:
        parts.append(plural(texts.UNSAFE, drive.unsafe_shutdowns))
    parts.append(texts.SOURCES.get(drive.source, drive.source))
    return texts.SEPARATOR.join(parts)


def limited_reason(drive: DriveHealth) -> str:
    if drive.missing is None:
        return ''
    return texts.REASONS.get(drive.missing.reason, texts.REASONS[NOT_SUPPORTED])


def numbers(drive: DriveHealth) -> str:
    parts = []
    if drive.temperature is not None:
        parts.append(texts.TEMPERATURE.format(value=f'{drive.temperature:.0f}'))
    if drive.power_on_hours is not None:
        parts.append(plural(texts.HOURS, drive.power_on_hours))
    if drive.percentage_used is not None:
        parts.append(texts.USED.format(value=drive.percentage_used))
    if drive.available_spare is not None:
        parts.append(texts.SPARE.format(value=drive.available_spare))
    for value, text in ((drive.media_errors, texts.MEDIA_ERROR_COUNT), (drive.unsafe_shutdowns, texts.UNSAFE),
                        (drive.reallocated, texts.REALLOCATED_COUNT), (drive.pending, texts.PENDING_COUNT),
                        (drive.uncorrectable, texts.UNREADABLE_COUNT)):
        if value is not None:
            parts.append(plural(text, value))
    parts.append(texts.SOURCES.get(drive.source, drive.source))
    return texts.SEPARATOR.join(parts)


def plural(text, count: int, **fields) -> str:
    """A ``Plural`` with the count written with thousands separators ('7,901')."""
    one, other = text.forms()
    return (one if count == 1 else other).format(count=f'{count:,}', **fields)


def day_text(seconds: float) -> str:
    return datetime.fromtimestamp(seconds).strftime('%Y-%m-%d')


def row_of(drive: DriveHealth, key: str, status: Status, now: float) -> DiskHealthRow:
    return DiskHealthRow(int(now), key, drive.kind, status.value, drive.os_status, drive.source, drive.temperature,
                         drive.power_on_hours, drive.percentage_used, drive.available_spare, drive.media_errors,
                         drive.reallocated, drive.pending, drive.uncorrectable)


# ----- the whole check -----

def read_drives(platform, cancel=None) -> list | Unavailable:
    """The system's drives joined with smartctl's (when smartctl is on this computer)."""
    native = platform.drive_health()
    program = platform.program_path('smartctl')
    extra = smartctl.read_all(platform, program, cancel) if program is not None else []
    if isinstance(native, Unavailable):
        found = [d for d in extra if isinstance(d, DriveHealth)]
        return found or native
    return merge(native, extra)


def _short(report: DriveReport) -> Verdict:
    """A drive's verdict for the page's headline: a Limited one without its reason (the page shows the reason in the
    drive's own "Limited:" note, so the headline stays short)."""
    if report.verdict.status != Status.LIMITED:
        return report.verdict
    healthy = report.checks and report.checks[0].result == texts.OWN_RESULTS['flag_ok']
    return Verdict(Status.LIMITED, (texts.LIMITED_HEALTHY_SHORT if healthy else texts.LIMITED_PART).format(
        drive=report.name))


def judge_all(drives: list, previous: dict | None = None, now: float | None = None) -> tuple[Verdict, list]:
    now = time.time() if now is None else now
    previous = previous or {}
    reports = []
    for drive in drives:
        key = drive_key(drive)
        tagged = tagged_findings(drive, previous.get(key))
        findings = [v for _, v in tagged]
        verdict = verdict_for(drive, findings)
        reports.append(DriveReport(key, drive_name(drive), description(drive), verdict, tuple(findings),
                                   numbers(drive), row=row_of(drive, key, verdict.status, now),
                                   checks=checks(drive, tagged), facts=facts(drive), limited=limited_reason(drive)))
    every = [f for r in reports for f in (r.findings or (_short(r),))]
    limited = sum(r.verdict.status == Status.LIMITED for r in reports)
    all_good = (texts.ALL_GOOD.format(count=len(reports)) if not limited
                else texts.NO_PROBLEM_SOME_LIMITED.format(count=limited))
    page = overall(every, all_good, texts.MORE)
    return page, reports


def read(platform, history: History | None = None, keep_days: float = 365, now: float | None = None,
         cancel=None) -> Snapshot:
    """One whole check: read, judge against each drive's previous saved check, save, prune old checks."""
    found = read_drives(platform, cancel)
    if cancel is not None:
        cancel.check()
    now = time.time() if now is None else now
    checked = texts.CHECKED_AT.format(time=datetime.fromtimestamp(now).strftime('%H:%M'))
    if isinstance(found, Unavailable) or not found:
        reason = found.reason if isinstance(found, Unavailable) else NOT_SUPPORTED
        return Snapshot(Verdict(Status.LIMITED, texts.REASONS.get(reason, texts.NO_DRIVES)), (), checked)
    history = history or History()
    not_saved = ''
    try:
        earlier = history.disk_health(until=now - 1)
    except HealthError as error:             # a broken history never hides the drives' health
        earlier, not_saved = [], texts.NOT_SAVED.format(detail=error)
    previous: dict = {}
    for row in earlier:                      # oldest first: the last one per drive wins
        previous[row.drive] = row
    page, reports = judge_all(found, previous, now)
    if not not_saved:
        try:
            history.add_disk_health([r.row for r in reports])
            history.prune(keep_days)                 # every table: the history length applies in one place
            counts: dict = {}
            for row in history.disk_health(until=now):
                first, count = counts.get(row.drive, (row.time, 0))
                counts[row.drive] = (first, count + 1)
            reports = [replace(r, saved=texts.SAVED.format(count=counts[r.key][1], date=day_text(counts[r.key][0])))
                       if r.key in counts else r for r in reports]
        except HealthError as error:
            not_saved = texts.NOT_SAVED.format(detail=error)
    return Snapshot(page, tuple(reports), checked, not_saved)
