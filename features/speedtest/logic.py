"""Speed test, the part without Qt that only this tool needs: the LibreSpeed server list, the history chart's
periods and summary, and the note about fast connections. Running a test and its verdict are in ``core.checks.speed``,
shared with the slow-internet wizard (the names are re-exported here for the page).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from statistics import median

from core import history as histories
from core.checks import format_mbps, format_ms  # noqa: F401 (the page uses them from here)
from core.checks import texts as checks_texts
from core.checks.speed import (ACTIVITIES, BROWSING_DOWN, BROWSING_JITTER, BROWSING_PING, BROWSING_UP,  # noqa: F401
                               CALLS_DOWN, CALLS_JITTER, CALLS_PING, CALLS_UP, CONCURRENT_REQUESTS, GAMES_DOWN,
                               GAMES_JITTER, GAMES_PING, GAMES_UP, HD_VIDEO_DOWN, PROGRAM, SERVER_KEY, SERVER_NAME_KEY,
                               UHD_VIDEO_DOWN, Assessment, Outcome, assess, chosen_server, command, join_words,
                               read_event, row_from_report, run_test, shortfalls)
from core.errors import HealthError

from . import texts

# ----- the history chart -----
RANGES_DAYS = {'30': 30, '90': 90, '365': 365, 'all': None}      # keys of texts.RANGES; None = everything kept
DEFAULT_RANGE = '90'

# ----- public servers and the program can under-report fast connections (PROJECT-PLAN risk 2, measured: see
# core.checks.speed, which runs the program with 6 connections) -----
FAST_CONNECTION_MBPS = 400.0                    # at or above this, the page adds a plain note about it


SERVER_LINE = re.compile(r'^\s*(\d+):\s*(.+?)\s*\((https?://[^)]*)\)')


def read_servers(text: str) -> list[tuple[str, str]]:
    """The output of ``librespeed-cli --list`` as (number, name) pairs, in the program's order. Lines that are not
    server lines (the program's banner, 'Retrieving server list…') are skipped."""
    found = []
    for line in text.splitlines():
        match = SERVER_LINE.match(line)
        if match:
            found.append((match.group(1), match.group(2)))
    return found


def under_reporting_note(row: histories.SpeedRow) -> bool:
    """True when the plain note about public servers under-reporting fast connections applies to this result."""
    return max(row.download, row.upload) >= FAST_CONNECTION_MBPS


# ---------- history summary for the chart ----------

@dataclass(frozen=True)
class Summary:
    count: int
    download: float | None      # the middle value (median) of the tests in view
    upload: float | None
    ping: float | None


def summarise(rows) -> Summary:
    rows = list(rows)
    if not rows:
        return Summary(0, None, None, None)
    return Summary(len(rows), median(r.download for r in rows), median(r.upload for r in rows),
                   median(r.ping for r in rows))


def since_for(range_key: str, now: float) -> float:
    days = RANGES_DAYS.get(range_key)
    return 0 if days is None else now - days * histories.DAY


def list_servers(system, job=None) -> list[tuple[str, str]]:
    """Ask the program for LibreSpeed's public server list (a network call: run it as a job)."""
    program = system.program_path(PROGRAM)
    if program is None:
        raise HealthError(checks_texts.NOT_INSTALLED)
    lines: list[str] = []
    errors: list[str] = []
    code = system.stream_program([program, '--list'], on_stdout=lines.append, on_stderr=errors.append,
                                 cancel=job.token if job is not None else None)
    servers = read_servers('\n'.join(lines))
    if not servers:
        detail = errors[-1].strip() if errors else checks_texts.NO_DETAIL.format(code=code)
        raise HealthError(texts.LIST_FAILED.format(detail=detail))
    return servers
