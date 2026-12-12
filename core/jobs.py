"""Background work, so the window never freezes.

- ``Job``: runs ``fn(job)`` once on its own thread. Inside, call ``job.report(progress, message)``, ``job.log(text)``
  and ``job.token.check()`` between steps. Return a result, or raise ``HealthError`` (Failed with that message) or
  ``Cancelled``. Anything else also ends as Failed, with a plain message, and the app keeps running.
- ``JobManager.submit(title, tool, fn, on_done=, on_failed=)`` creates and starts one.
- ``Ticker``: runs ``fn()`` every few seconds on its own thread (live numbers such as the Overview) and emits
  ``ticked(result)`` or ``failed(message)``.

Signals emitted on a worker thread reach widgets on the window's thread (Qt queues them).
"""
from __future__ import annotations

import threading
import time
import traceback

from PySide6.QtCore import QObject, Signal

from . import texts
from .cancel import CancelToken
from .errors import Cancelled, HealthError, explain

QUEUED, RUNNING, DONE, FAILED, CANCELLED = 'queued', 'running', 'done', 'failed', 'cancelled'
_UNSET = object()


class Job(QObject):
    changed = Signal()
    logged = Signal(str)
    finished = Signal(object)       # the result (None when it failed or was cancelled)
    failed = Signal(str)            # the plain message

    def __init__(self, title: str, tool: str, fn, parent=None):
        super().__init__(parent)
        self.title, self.tool, self.fn = title, tool, fn
        self.token = CancelToken()
        self.state = QUEUED
        self.progress: float | None = 0.0
        self.message = ''
        self.result = None
        self.error = ''
        self.details = ''           # the traceback of an unexpected failure (for a bug report), else ''

    @property
    def active(self) -> bool:
        return self.state in (QUEUED, RUNNING)

    def report(self, progress=_UNSET, message: str | None = None):
        """Thread-safe progress update. progress: 0-100, or None for 'busy'."""
        if progress is not _UNSET:
            self.progress = progress
        if message is not None:
            self.message = message
        self.changed.emit()

    def log(self, text: str):
        self.logged.emit(text)

    def cancel(self):
        if self.active:
            self.message = texts.JOB_CANCELLING
            self.token.cancel()
            self.changed.emit()

    def start(self):
        threading.Thread(target=self._run, name=f'job:{self.title}', daemon=True).start()

    def _run(self):
        self.state = RUNNING
        self.changed.emit()
        try:
            self.result = self.fn(self)
            self.state = CANCELLED if self.token.cancelled else DONE
            if self.state == DONE:
                self.progress = 100.0
        except Cancelled:
            self.state = CANCELLED
            self.message = texts.CANCELLED
        except HealthError as error:
            self._fail(str(error))
        except Exception as error:      # a bug or an unexpected system answer: keep the app alive
            self.details = traceback.format_exc()
            self._fail(explain(error))
            self.log(self.details)
        self.changed.emit()
        if self.state == FAILED:
            self.failed.emit(self.error)
        self.finished.emit(self.result if self.state == DONE else None)

    def _fail(self, message: str):
        self.state = FAILED
        self.error = message or texts.JOB_FAILED
        self.message = self.error.splitlines()[0]


class JobManager(QObject):
    added = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.jobs: list[Job] = []

    def submit(self, title: str, tool: str, fn, *, on_done=None, on_failed=None, start=True) -> Job:
        """Create a job and (unless start=False) start it. Call from the window's thread."""
        job = Job(title, tool, fn, parent=self)
        if on_done:
            job.finished.connect(on_done)
        if on_failed:
            job.failed.connect(on_failed)
        self.jobs = [j for j in self.jobs if j.active] + [job]     # ended jobs are forgotten
        self.added.emit(job)
        if start:
            job.start()
        return job

    def active(self, tool: str | None = None) -> list[Job]:
        return [j for j in self.jobs if j.active and (tool is None or j.tool == tool)]

    def cancel_all(self):
        for job in self.active():
            job.cancel()


class Ticker(QObject):
    """Calls ``fn()`` every ``interval`` seconds on one worker thread while started. A call that raises emits
    ``failed`` with a plain message and the ticker keeps going (the next call may work)."""
    ticked = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, interval: float, parent=None):
        super().__init__(parent)
        self.fn = fn
        self.interval = interval
        self._stop: threading.Event | None = None

    @property
    def running(self) -> bool:
        return self._stop is not None and not self._stop.is_set()

    def start(self):
        if self.running:
            return
        stop = self._stop = threading.Event()
        threading.Thread(target=self._loop, args=(stop,), name='ticker', daemon=True).start()

    def stop(self):
        if self._stop is not None:
            self._stop.set()

    def _loop(self, stop: threading.Event):
        while not stop.is_set():
            began = time.monotonic()
            try:
                result, message = self.fn(), None
            except Exception as error:
                result, message = None, explain(error)
            if stop.is_set():
                break
            try:
                if message is None:
                    self.ticked.emit(result)
                else:
                    self.failed.emit(message)
            except RuntimeError:        # the page that owned this ticker is gone
                break
            stop.wait(max(0.05, self.interval - (time.monotonic() - began)))
