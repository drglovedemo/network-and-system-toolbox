"""Settings → Advanced → Run tests: runs the app's own tests (pytest) in a separate Python process, as a background
job, and turns the result into plain language. The tests use their own temporary data folder (conftest.py), so the
owner's settings and history are never touched. A packaged app (M5) has no tests: ``unavailable`` says so.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from core import paths
from core.errors import HealthError
from core.platform import process

from . import texts

FOLDERS = ['tests', 'features']

# 'tests/test_jobs.py::test_done PASSED   [ 42%]'
_RESULT = re.compile(r'^(?P<test>\S+::\S+)\s+(?P<outcome>PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)'
                     r'(?:\s.*?)?(?:\[\s*(?P<percent>\d+)%\])?\s*$')
_COLLECTED = re.compile(r'collected (\d+) items?')
# '==== 2 failed, 150 passed in 9.12s ===='
_SUMMARY = re.compile(r'^=+ (?P<text>.*\d+ (?:passed|failed|errors?|skipped|deselected|warnings?|xfailed|xpassed|'
                      r'no tests ran).*) =+$')


@dataclass
class Outcome:
    passed: bool
    summary: str            # pytest's last line, e.g. '61 passed in 9.12s'
    failures: list[str]     # 'file::test' of each failed test
    message: str            # the plain sentence to show


def unavailable() -> str:
    """Why Run tests can't work in this copy of the app, or ''."""
    return texts.TESTS_PACKAGED if paths.packaged() else ''


def python() -> str:
    """python.exe rather than pythonw.exe (the app runs under pythonw, which prints nothing)."""
    exe = Path(sys.executable)
    console = exe.with_name('python.exe')
    return str(console if exe.name.lower() == 'pythonw.exe' and console.is_file() else exe)


def command() -> list[str]:
    return [python(), '-m', 'pytest', *FOLDERS, '-v', '--tb=short', '--color=no', '-p', 'no:cacheprovider']


def parse_line(line: str):
    """(test, outcome, percent or None) for a pytest -v result line, else None."""
    match = _RESULT.match(line.strip())
    if not match:
        return None
    percent = match.group('percent')
    return match.group('test'), match.group('outcome'), int(percent) if percent else None


def parse_summary(line: str) -> str | None:
    match = _SUMMARY.match(line.strip())
    return match.group('text') if match else None


def run(job, stream=process.stream) -> Outcome:
    """Body of the background job. Returns the Outcome (passed or not); raises HealthError when pytest can't run."""
    if unavailable():
        raise HealthError(unavailable())
    try:
        import pytest  # noqa: F401   (only to give a clear message when it is missing)
    except ImportError:
        raise HealthError(texts.TESTS_NOT_INSTALLED) from None
    failures: list[str] = []
    counts = {'passed': 0, 'done': 0, 'total': 0}
    summary = ''
    job.report(None, texts.TESTS_STARTING)

    def on_line(line: str):
        nonlocal summary
        collected = _COLLECTED.search(line)
        if collected and not counts['total']:
            counts['total'] = int(collected.group(1))
        result = parse_line(line)
        if result:
            test, outcome, percent = result
            counts['done'] += 1
            if percent is None and counts['total']:
                percent = min(100, 100 * counts['done'] // counts['total'])
            if outcome in ('FAILED', 'ERROR'):
                failures.append(test)
            elif outcome in ('PASSED', 'XFAIL', 'XPASS'):
                counts['passed'] += 1
            text = texts.TESTS_PROGRESS.format(count=counts['passed'])
            if failures:
                text += ', ' + texts.TESTS_FAILED_COUNT.format(count=len(failures))
            job.report(percent, text)
            return
        found = parse_summary(line)
        if found:
            summary = found
        job.log(line)

    code = stream(command(), on_stdout=on_line, on_stderr=job.log, cancel=job.token, cwd=paths.code_dir())
    if code == 5:
        raise HealthError(texts.TESTS_NONE)
    if code not in (0, 1):
        raise HealthError(texts.TESTS_COULD_NOT_RUN.format(code=code))
    if code == 1 or failures:
        names = '\n'.join(failures[:10]) + ('\n…' if len(failures) > 10 else '')
        return Outcome(False, summary, failures, texts.TESTS_SOME_FAILED.format(summary=summary, names=names))
    return Outcome(True, summary, [], texts.TESTS_ALL_PASSED.format(summary=summary))
