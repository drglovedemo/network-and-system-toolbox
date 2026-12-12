"""Speed test, the part without Qt: runs librespeed-cli, turns its output into a ``SpeedRow``, saves it in
``core.history`` and says in plain words what the connection is good for.

librespeed-cli is started with ``--json-stream``: one JSON object per line on its standard output (a "phase" line when
download / upload starts, a "progress" line every second, a final "result" line). Nothing is read from translated or
human-formatted text. Everything the program says for people goes to its standard error, which is only kept to explain
a failure. Cancel stops the program at once (``core.platform.process``).

The verdict compares the result with what everyday things need (``ACTIVITIES``, plain named numbers below): no
made-up score.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from statistics import median

from core import history as histories
from core import platform as platforms
from core.errors import HealthError, explain
from core.verdict import Status, Verdict

from . import texts

PROGRAM = 'librespeed-cli'
SERVER_KEY = 'speedtest_server'                 # setting: '' = automatic (the program picks), else a server number
SERVER_NAME_KEY = 'speedtest_server_name'       # setting: the picked server's name, only to show it in Settings

# ----- how the progress bar follows the program's phases (0-100 in all) -----
PHASE_START = {'ping': 0.0, 'download': 8.0, 'upload': 54.0}
PHASE_END = {'ping': 8.0, 'download': 54.0, 'upload': 100.0}

# ----- what the connection must manage for an everyday thing (None = not needed) -----
# Mbps down, Mbps up, ping ms, jitter ms. The first one is the minimum for anything: if it fails the verdict is critical.
BROWSING_DOWN, BROWSING_UP, BROWSING_PING, BROWSING_JITTER = 1.0, 0.5, 300.0, 100.0
HD_VIDEO_DOWN = 5.0                             # one HD stream
CALLS_DOWN, CALLS_UP, CALLS_PING, CALLS_JITTER = 3.0, 3.0, 150.0, 40.0
GAMES_DOWN, GAMES_UP, GAMES_PING, GAMES_JITTER = 5.0, 1.0, 60.0, 30.0
UHD_VIDEO_DOWN = 25.0                           # one 4K stream


@dataclass(frozen=True)
class Need:
    key: str                    # the key of the plain name in texts.ACTIVITY_NAMES
    down: float | None = None
    up: float | None = None
    ping: float | None = None   # the most delay it allows
    jitter: float | None = None


ACTIVITIES = (
    Need('browsing', BROWSING_DOWN, BROWSING_UP, BROWSING_PING, BROWSING_JITTER),
    Need('video', HD_VIDEO_DOWN),
    Need('calls', CALLS_DOWN, CALLS_UP, CALLS_PING, CALLS_JITTER),
    Need('games', GAMES_DOWN, GAMES_UP, GAMES_PING, GAMES_JITTER),
    Need('uhd', UHD_VIDEO_DOWN),
)
ESSENTIAL = ('browsing',)                       # failing this is critical
IMPORTANT = ('video', 'calls')                  # failing one of these is a warning; 4K and games are only mentioned

# ----- the history chart -----
RANGES_DAYS = {'30': 30, '90': 90, '365': 365, 'all': None}      # keys of texts.RANGES; None = everything kept
DEFAULT_RANGE = '90'

# ----- public servers and the program can under-report fast connections (PROJECT-PLAN risk 2) -----
# Measured on 12 December 2026 on a connection of about 700 Mbps, same server (Denver) as the browser test: the browser
# showed about 696 down / 632 up; librespeed-cli with its standard 3 connections showed about 618 down / 403 up (the
# upload was 36 % low); with 6 connections about 619 down / 576 up (9-11 % below the browser). So the program is
# started with 6 connections, and the page adds a plain note for fast connections.
CONCURRENT_REQUESTS = 6
FAST_CONNECTION_MBPS = 400.0                    # at or above this, the page adds a plain note about it


@dataclass(frozen=True)
class Assessment:
    verdict: Verdict
    details: tuple[str, ...] = ()               # one line for each thing the connection falls short of


@dataclass(frozen=True)
class Outcome:
    row: histories.SpeedRow
    assessment: Assessment
    saved_problem: str = ''                     # why the result could not be saved in the history, '' when saved


@dataclass
class _Run:
    """What the program has said so far."""
    result: dict | None = None
    problems: list[str] = field(default_factory=list)       # the program's own error lines (for the failure text)


# ---------- numbers in words ----------

def format_mbps(value: float) -> str:
    return f'{value:.1f}' if value < 10 else f'{value:.0f}'


def format_ms(value: float) -> str:
    return f'{value:.1f}' if value < 10 else f'{value:.0f}'


def join_words(names) -> str:
    """'a, b and c' in the language in use."""
    names = list(names)
    if len(names) < 2:
        return ''.join(names)
    return f'{", ".join(names[:-1])} {texts.AND} {names[-1]}'


# ---------- reading the program's output ----------

def read_event(line: str) -> dict | None:
    """One line of ``--json-stream`` as a dict; anything that is not a JSON object (a stray line) gives None."""
    try:
        event = json.loads(line)
    except ValueError:
        return None
    return event if isinstance(event, dict) else None


def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def row_from_report(report: dict, connection: str, now: float) -> histories.SpeedRow:
    """The history row for the program's final report. The client part of the report (your IP address, provider) is
    ignored on purpose: it is never stored."""
    numbers = [_number(report.get(key)) for key in ('download', 'upload', 'ping', 'jitter')]
    server = report.get('server')
    name = str(server.get('name') or '').strip() if isinstance(server, dict) else ''
    if any(n is None for n in numbers) or (numbers[0] <= 0 and numbers[1] <= 0):
        raise HealthError(texts.NOTHING_MEASURED)
    download, upload, ping, jitter = numbers
    return histories.SpeedRow(int(now), connection, name or texts.UNKNOWN_SERVER, download, upload, ping, jitter)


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


# ---------- the verdict ----------

def shortfalls(row: histories.SpeedRow, need: Need) -> list[str]:
    """What the row falls short of for one activity, as plain phrases (empty = it is fine)."""
    problems = []
    if need.down is not None and row.download < need.down:
        problems.append(texts.SHORT_DOWNLOAD.format(have=format_mbps(row.download), need=format_mbps(need.down)))
    if need.up is not None and row.upload < need.up:
        problems.append(texts.SHORT_UPLOAD.format(have=format_mbps(row.upload), need=format_mbps(need.up)))
    if need.ping is not None and row.ping > need.ping:
        problems.append(texts.SHORT_PING.format(have=format_ms(row.ping), need=format_ms(need.ping)))
    if need.jitter is not None and row.jitter > need.jitter:
        problems.append(texts.SHORT_JITTER.format(have=format_ms(row.jitter), need=format_ms(need.jitter)))
    return problems


def assess(row: histories.SpeedRow) -> Assessment:
    fine, lacking = [], {}
    for need in ACTIVITIES:
        problems = shortfalls(row, need)
        if problems:
            lacking[need.key] = problems
        else:
            fine.append(need.key)
    names = texts.ACTIVITY_NAMES
    details = tuple(texts.DETAIL.format(activity=names[key], problems=join_words(problems))
                    for key, problems in lacking.items())
    if any(key in lacking for key in ESSENTIAL):
        return Assessment(Verdict(Status.CRITICAL, texts.TOO_SLOW), details)
    good = join_words([names[key] for key in fine])
    if not lacking:
        return Assessment(Verdict(Status.GOOD, texts.FINE_FOR_ALL.format(good=good)), details)
    status = Status.WARNING if any(key in lacking for key in IMPORTANT) else Status.GOOD
    bad = join_words([names[key] for key in lacking])
    return Assessment(Verdict(status, texts.FINE_BUT.format(good=good, bad=bad)), details)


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


# ---------- the test ----------

def chosen_server(settings) -> str:
    """The server number picked in Settings, '' for automatic."""
    value = str(settings.get(SERVER_KEY, '') if settings is not None else '').strip()
    return value if value.isdigit() else ''


def command(program, settings) -> list:
    args = [program, '--json-stream', '--concurrent', str(CONCURRENT_REQUESTS)]
    server = chosen_server(settings)
    if server:
        args += ['--server', server]
    return args


def _connection(system) -> str:
    try:
        return system.connection_type()
    except Exception:            # not knowing the kind of connection must never stop a test
        return platforms.CONNECTION_UNKNOWN


def _failure(run: _Run, code: int) -> HealthError:
    """The plain message for a test that did not finish; the program's own last words go at the end for a report."""
    detail = run.problems[-1] if run.problems else texts.NO_DETAIL.format(code=code)
    return HealthError(texts.TEST_FAILED.format(detail=detail))


def run_test(system, settings, job, history: histories.History | None = None, *, clock=time.time) -> Outcome:
    """Run one speed test as a background job: progress and messages go to ``job``, Cancel stops the program.
    The finished result is saved in ``history`` (a history that cannot be written is reported, not fatal)."""
    program = system.program_path(PROGRAM)
    if program is None:
        raise HealthError(texts.NOT_INSTALLED)
    run = _Run()
    connection = _connection(system)
    job.report(0.0, texts.CHOOSING_SERVER)

    def on_stdout(line: str):
        event = read_event(line)
        if event is None:
            return
        kind = event.get('event')
        if kind == 'phase':
            phase = event.get('phase')
            if phase in PHASE_START:
                job.report(PHASE_START[phase], texts.PHASE_MESSAGES[phase])
        elif kind == 'progress':
            phase = event.get('phase')
            if phase in PHASE_START:
                share = min(100.0, max(0.0, _number(event.get('progress')) or 0.0)) / 100.0
                job.report(PHASE_START[phase] + share * (PHASE_END[phase] - PHASE_START[phase]),
                           texts.PROGRESS_MESSAGES[phase].format(speed=format_mbps(_number(event.get('mbps')) or 0.0)))
        elif kind == 'result':
            reports = event.get('reports')
            if isinstance(reports, list) and reports and isinstance(reports[0], dict):
                run.result = reports[0]

    def on_stderr(line: str):
        if line.strip():
            run.problems.append(line.strip())
            job.log(line)

    code = system.stream_program(command(program, settings), on_stdout=on_stdout, on_stderr=on_stderr,
                                 cancel=job.token)
    if run.result is None:
        raise _failure(run, code)
    row = row_from_report(run.result, connection, clock())
    problem = ''
    if history is not None:
        try:
            history.add_speedtest(row)
            history.prune(float(settings.get('history_days', 365)) if settings is not None else 365.0)
        except HealthError as error:
            problem = str(error)
        except (ValueError, TypeError) as error:
            problem = explain(error)
    return Outcome(row, assess(row), problem)


def list_servers(system, job=None) -> list[tuple[str, str]]:
    """Ask the program for LibreSpeed's public server list (a network call: run it as a job)."""
    program = system.program_path(PROGRAM)
    if program is None:
        raise HealthError(texts.NOT_INSTALLED)
    lines: list[str] = []
    errors: list[str] = []
    code = system.stream_program([program, '--list'], on_stdout=lines.append, on_stderr=errors.append,
                                 cancel=job.token if job is not None else None)
    servers = read_servers('\n'.join(lines))
    if not servers:
        detail = errors[-1].strip() if errors else texts.NO_DETAIL.format(code=code)
        raise HealthError(texts.LIST_FAILED.format(detail=detail))
    return servers

