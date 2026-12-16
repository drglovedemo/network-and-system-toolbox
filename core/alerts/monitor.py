"""The background watch: one ``core.jobs.Ticker`` reads the network every ``rules.INTERVAL`` seconds (and the drives and
the battery every 4th time) on a worker thread, never on the window's thread; each reading is judged on the window's
thread by the ``Engine``, which decides what is announced.

Light on purpose: a reading is about 8 small pings (4 to the router, 4 to the public server) every 30 seconds, plus
two cheap local reads every 2 minutes. A check that fails is logged and skipped; the others carry on. ``stop()`` ends the
thread's loop and ignores any reading still on its way.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal

from core.jobs import Ticker

from . import checks, messages, rules
from .log import AlertLog

OFF, STARTING, OK, PROBLEM, PAUSED = 'off', 'starting', 'ok', 'problem', 'paused'


@dataclass(frozen=True)
class Status:
    state: str
    problems: tuple             # ((key, detail), …) of the problems that are there now
    checked: float | None       # when the last reading came in

    @property
    def text(self) -> str:
        return messages.status_text(self.state, self.problems, self.checked)


class Monitor(QObject):
    alerted = Signal(object)    # an ``rules.Alert`` that is to be shown (an alert, a recovery, a test)
    changed = Signal()          # the status changed (a reading came in, paused, resumed, started, stopped)

    def __init__(self, system, settings, log: AlertLog | None = None, *, clock=time.time,
                 interval: float = rules.INTERVAL, ticker_class=Ticker, parent=None):
        super().__init__(parent)
        self.system, self.settings, self.clock, self.interval = system, settings, clock, interval
        self.log = log if log is not None else AlertLog()
        self.engine = rules.Engine()
        self.samples: deque = deque()
        self.checked: float | None = None
        self.errors = 0                         # how many checks failed and were skipped since the start
        self.running = False
        self.paused = False
        self._cycle = 0
        self._generation = 0
        self._ticker = ticker_class(self._read, interval, self)      # tests pass one that never ticks by itself
        self._ticker.ticked.connect(self._arrived)
        self._ticker.failed.connect(self._failed)

    # ----- control -----

    def start(self) -> None:
        if self.running:
            return
        self.running, self.paused = True, False
        self._begin()

    def stop(self) -> None:
        self.running = self.paused = False
        self._generation += 1                   # a reading still on its way is ignored
        self._ticker.stop()
        self.changed.emit()

    def pause(self) -> None:
        if self.running and not self.paused:
            self.paused = True
            self._generation += 1
            self._ticker.stop()
            self.changed.emit()

    def resume(self) -> None:
        if self.running and self.paused:
            self.paused = False
            self._begin()

    def _begin(self) -> None:
        self._generation += 1
        self._cycle = 0
        self.samples.clear()                    # a problem has to last the whole time from now on
        self.checked = None
        self._ticker.start()
        self.changed.emit()

    # ----- status -----

    def status(self) -> Status:
        problems = tuple(self.engine.details().items())
        if not self.running:
            state = OFF
        elif self.paused:
            state = PAUSED
        elif problems:
            state = PROBLEM
        elif self.checked is None:
            state = STARTING
        else:
            state = OK
        return Status(state, problems, self.checked)

    # ----- the worker thread -----

    def _read(self):
        generation = self._generation
        cycle, self._cycle = self._cycle, self._cycle + 1
        reading = checks.read(self.system, self.settings, rules.Config.read(self.settings), self.clock(), cycle)
        return generation, reading

    # ----- the window thread -----

    def _failed(self, message: str) -> None:
        self.errors += 1
        checks.log.error('The alert watch could not read: %s', message)

    def _arrived(self, result) -> None:
        generation, reading = result
        if generation == self._generation and self.running and not self.paused:
            self.feed(reading)

    def feed(self, reading: checks.Reading) -> list:
        """Judge one reading (the worker thread's result; tests call this directly). Returns the events it made."""
        config = rules.Config.read(self.settings)
        self.checked = reading.time
        self.errors += len(reading.errors)
        conditions = {}
        if reading.net is not None:
            if self.samples and reading.time - self.samples[-1].time > 3 * self.interval:
                self.samples.clear()            # the computer slept: old readings say nothing about now
            self.samples.append(reading.net)
            while self.samples and self.samples[0].time < reading.time - (max(rules.MINUTES_CHOICES) * 60 + self.interval):
                self.samples.popleft()
            conditions.update(checks.network_conditions(self.samples, config, self.interval))
        if reading.disks is not None:
            conditions.update(checks.disk_conditions(reading.disks, config))
        if reading.battery is not None:
            conditions.update(checks.battery_conditions(reading.battery, config))
        drives = {f'{rules.DISK}:{disk.mount}' for disk in reading.disks or ()}
        self.engine.drop(lambda key: config.wants(rules.kind_of(key))
                         and (rules.kind_of(key) != rules.DISK or reading.disks is None or key in drives))
        events = self.engine.update(reading.time, conditions)
        for event in events:
            self.log.add(event)
            self.alerted.emit(event)
        self.changed.emit()
        return events

    # ----- tests of the whole chain -----

    def test_alert(self) -> rules.Alert:
        """A made-up alert through the same path as a real one (history, notification), so the owner can see how it
        arrives."""
        event = rules.Alert(self.clock(), 'test', rules.TEST)
        self.log.add(event)
        self.alerted.emit(event)
        self.changed.emit()
        return event
