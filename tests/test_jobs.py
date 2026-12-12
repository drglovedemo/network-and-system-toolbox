"""Background jobs and live tickers: they run off the window's thread, report plain errors and never freeze it."""
from __future__ import annotations

import threading
import time

from core.errors import HealthError
from core.jobs import CANCELLED, DONE, FAILED, JobManager, Ticker


def test_job_runs_on_another_thread_and_returns_its_result(qtbot):
    manager = JobManager()
    seen = {}

    def work(job):
        seen['thread'] = threading.current_thread()
        job.report(50, 'Half way')
        return 42

    with qtbot.waitSignal(manager.submit('Answer', 'test', work, start=False).finished, timeout=3000) as signal:
        manager.jobs[-1].start()
    assert signal.args == [42]
    assert manager.jobs[-1].state == DONE
    assert seen['thread'] is not threading.main_thread()


def test_plain_error_becomes_failed_with_that_message(qtbot):
    manager = JobManager()

    def work(job):
        raise HealthError('The drive went away.')

    job = manager.submit('Fails', 'test', work, start=False)
    # Keep the manager alive until both signals are delivered, including on slower CI runners.
    with qtbot.waitSignal(job.finished, timeout=3000), qtbot.waitSignal(job.failed, timeout=3000) as signal:
        job.start()
    assert signal.args == ['The drive went away.']
    assert job.state == FAILED


def test_unexpected_error_fails_plainly_and_keeps_details(qtbot):
    manager = JobManager()
    job = manager.submit('Bug', 'test', lambda job: 1 / 0, start=False)
    with qtbot.waitSignal(job.finished, timeout=3000):
        job.start()
    assert job.state == FAILED
    assert 'keeps working' in job.error
    assert 'ZeroDivisionError' in job.details


def test_cancel_stops_a_job(qtbot):
    manager = JobManager()

    def work(job):
        while True:
            job.token.check()
            time.sleep(0.01)

    job = manager.submit('Long', 'test', work)
    qtbot.wait(50)
    with qtbot.waitSignal(job.finished, timeout=3000):
        manager.cancel_all()
    assert job.state == CANCELLED


def test_window_thread_stays_free_while_a_slow_job_runs(qtbot):
    manager = JobManager()
    release = threading.Event()
    job = manager.submit('Slow', 'test', lambda job: release.wait(5))
    started = time.monotonic()
    qtbot.wait(100)                                         # the window's thread keeps handling events
    assert time.monotonic() - started < 1.0 and job.active
    release.set()
    qtbot.waitUntil(lambda: not job.active, timeout=3000)


def test_ticker_repeats_reports_failures_and_stops(qtbot):
    calls = []

    def read():
        calls.append(threading.current_thread())
        if len(calls) == 2:
            raise HealthError('Not this time.')
        return len(calls)

    ticker = Ticker(read, 0.05)
    results, problems = [], []
    ticker.ticked.connect(results.append)
    ticker.failed.connect(problems.append)
    ticker.start()
    qtbot.waitUntil(lambda: len(results) >= 3, timeout=3000)
    ticker.stop()
    assert problems == ['Not this time.']
    assert all(thread is not threading.main_thread() for thread in calls)
    count = len(calls)
    qtbot.wait(200)
    assert len(calls) <= count + 1                          # stopped (one call may have been under way)
