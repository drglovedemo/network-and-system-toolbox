"""Startup apps, the part without Qt: what starts with the computer and what runs in the background.

The platform layer (``platform.startup_items`` and ``platform.background_programs``) reads what the system gives a
normal user, read-only, never as an administrator. What it could not read is named by a reason code and said in a
plain note (a "Limited" verdict); nothing is saved, nothing is turned on or off. No made-up scores: the verdict only
counts.
"""
from __future__ import annotations

from dataclasses import dataclass

from core.platform import NOT_SUPPORTED, Unavailable
from core.verdict import Status, Verdict

from . import texts

SIZE_UNITS = ('B', 'KB', 'MB', 'GB', 'TB')        # the same in both languages
TOP_RUNNING = 25                    # how many background programs the table lists (the ones using the most memory)


@dataclass(frozen=True)
class StartRow:
    name: str
    publisher: str
    kind: str                       # a key of ``texts.KINDS``
    state: str                      # 'on' / 'off' / 'unknown': a key of ``texts.STATES``
    program: str                    # the program's path, shown dimmed ('' when unknown)
    command: str                    # the whole command line, for the tooltip
    searchable: str                 # lower-case text the filter looks at


@dataclass(frozen=True)
class RunRow:
    name: str
    copies: int                     # how many running processes carry this name (a browser runs many)
    cpu: float | None               # percent of the whole computer; None when the system would not say
    memory: int | None              # bytes; None when the system would not say


@dataclass(frozen=True)
class Snapshot:
    verdict: Verdict                # about what WAS read: Good, or Limited only when nothing could be read at all
    limited: str                    # what could not be read (shown with its own "Limited" badge), '' when all was read
    info: str                       # other plain notes (services counted, what is not listed)
    starts: tuple[StartRow, ...]
    running: tuple[RunRow, ...]
    running_text: str               # "112 programs are running…" (+ what is hidden)


def format_bytes(count: float) -> str:
    """'512 MB', '1.4 GB' (1024s: the way the task managers count)."""
    value, unit = float(count), 0
    while value >= 1024 and unit < len(SIZE_UNITS) - 1:
        value /= 1024
        unit += 1
    return f'{value:.0f} {SIZE_UNITS[unit]}' if value >= 100 or unit == 0 else f'{value:.1f} {SIZE_UNITS[unit]}'


def start_row(item) -> StartRow:
    state = 'unknown' if item.enabled is None else 'on' if item.enabled else 'off'
    return StartRow(item.name, item.publisher, item.kind, state, item.program, item.command or item.program,
                    f'{item.name} {item.publisher} {item.program}'.lower())


def where_off(system, rows) -> str:
    """Where the person turns an item off, in words that fit the computer."""
    if getattr(system, 'name', '') == 'mac':
        return texts.WHERE_OFF['settings']
    if getattr(system, 'name', '') == 'windows':
        tasks = any(row.state == 'off' and row.kind.startswith('task_') for row in rows)
        return texts.WHERE_OFF['task_scheduler' if tasks else 'task_manager']
    return texts.WHERE_OFF['other']


def read_starts(system):
    """(verdict, limited, info, rows) of what starts with the computer. The verdict leads with what was found; what
    could not be read (always the Mac's login items) is a separate "Limited" note, so the headline stays useful."""
    found = system.startup_items()
    if isinstance(found, Unavailable):
        reason = texts.REASONS.get(found.reason, texts.REASONS[NOT_SUPPORTED])
        return Verdict(Status.LIMITED, reason), '', '', ()
    rows = tuple(sorted((start_row(item) for item in found.items),
                        key=lambda row: (row.state == 'off', row.name.lower())))
    off = sum(1 for row in rows if row.state == 'off')
    mac = getattr(system, 'name', '') == 'mac'
    if rows:
        text = (texts.SUMMARY_MAC if mac else texts.SUMMARY).format(count=len(rows))
        if off:
            text += ' ' + texts.OFF.format(count=off, where=where_off(system, rows))
    else:
        text = texts.NOTHING_MAC if mac else texts.NOTHING
    limited = ' '.join(texts.REASONS.get(h.reason, texts.REASONS[NOT_SUPPORTED]) for h in found.hidden)
    info = []
    if found.services:
        info.append(texts.SERVICES.format(count=found.services))
    if getattr(system, 'name', '') == 'windows':
        info.append(texts.WINDOWS_TASKS)
    elif mac:
        info.append(texts.MAC_SYSTEM)
    return Verdict(Status.GOOD, text), limited, ' '.join(info), rows


def read_running(system, top: int = TOP_RUNNING):
    """(rows, text) of the programs running in the background, the ``top`` using the most memory, by program name."""
    found = system.background_programs()
    if isinstance(found, Unavailable):
        return (), texts.RUNNING_NONE
    groups: dict[str, list] = {}
    for program in found.items:
        name = program.name or texts.UNKNOWN_PROGRAM
        groups.setdefault(name.lower(), []).append((name, program))
    rows = []
    for members in groups.values():
        cpus = [p.cpu for _, p in members if p.cpu is not None]
        memories = [p.memory for _, p in members if p.memory is not None]
        rows.append(RunRow(members[0][0], len(members), sum(cpus) if cpus else None, sum(memories) if memories else None))
    rows.sort(key=lambda row: (-(row.memory or 0), row.name.lower()))
    total = sum(row.memory or 0 for row in rows)
    if not rows:
        return (), texts.RUNNING_NONE
    text = texts.RUNNING.format(count=len(rows), memory=format_bytes(total))
    shown = rows[:top]
    if len(rows) > len(shown):
        text += ' ' + texts.RUNNING_SHOWN.format(shown=len(shown))
    if found.hidden is not None:
        text += ' ' + texts.RUNNING_HIDDEN
    return tuple(shown), text


def read(system) -> Snapshot:
    """Both readings. One failing never hides the other: a refused source is a "Limited" note, not an error."""
    verdict, limited, info, starts = read_starts(system)
    running, text = read_running(system)
    return Snapshot(verdict, limited, info, starts, running, text)


def filtered(rows, text: str):
    """The startup rows whose name, publisher or program contains every word typed (case does not matter)."""
    words = text.lower().split()
    return [row for row in rows if all(word in row.searchable for word in words)]
