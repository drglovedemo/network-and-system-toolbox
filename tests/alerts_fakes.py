"""Fakes for the tray-mode tests: a computer whose network, drives and battery the test decides, a tray icon that
shows nothing, and a notification list. Nothing here touches the real system, the screen or the network."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from core.alerts import checks, rules
from core.platform import PING_TIMEOUT, NO_BATTERY, BatteryInfo, DiskInfo, PingResult, Unavailable
from core.platform.common import BasePlatform

START = 1_700_000_000.0         # an arbitrary "now" (seconds)


class FakeSystem:
    """What ``ctx.platform`` offers the alert watch."""
    menu_bar_tray = False

    def __init__(self):
        self.gateway = '192.0.2.1'                      # documentation addresses only
        self.answers = {'192.0.2.1': 3.0, '1.1.1.1': 20.0}      # address -> delay in ms, or None = never answers
        self.blow_up: set = set()                       # names of readers that raise ('ping', 'disks', 'battery')
        self.disk_list = [DiskInfo('C:', 'C:\\', 1000, 500, True)]
        self.battery_info = Unavailable(NO_BATTERY)
        self.docks: list[bool] = []
        self.ping_calls = 0

    is_ipv4 = staticmethod(BasePlatform.is_ipv4)

    def default_gateway(self):
        return self.gateway if self.gateway else Unavailable('no_gateway')

    def ping(self, host, timeout=1.0):
        self.ping_calls += 1
        if 'ping' in self.blow_up:
            raise RuntimeError('boom')
        ms = self.answers.get(host)
        return PingResult(True, ms) if ms is not None else PingResult(False, None, PING_TIMEOUT)

    def disks(self):
        if 'disks' in self.blow_up:
            raise RuntimeError('boom')
        return list(self.disk_list)

    def battery(self):
        if 'battery' in self.blow_up:
            raise RuntimeError('boom')
        return self.battery_info

    def dock_icon(self, visible):
        self.docks.append(visible)
        return True


class IdleTicker(QObject):
    """Stands in for core.jobs.Ticker: it never ticks by itself, so a test decides when a reading arrives."""
    ticked = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, interval, parent=None):
        super().__init__(parent)
        self.running = False

    def start(self):
        self.running = True

    def stop(self):
        self.running = False


class FakeTray(QObject):
    """Stands in for QSystemTrayIcon."""
    activated = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.visible = False
        self.messages: list = []
        self.tooltip = ''
        self.menu = None
        self.icons = 0

    def setIcon(self, icon):
        self.icons += 1

    def setToolTip(self, text):
        self.tooltip = text

    def setContextMenu(self, menu):
        self.menu = menu

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False

    def isVisible(self):
        return self.visible

    def showMessage(self, title, body, icon=None, ms=0):
        self.messages.append((title, body))


def reading(system, settings, at, cycle=0):
    """What the watch would read from ``system`` at time ``at`` (every part, as on cycle 0)."""
    return checks.read(system, settings, rules.Config.read(settings), at, cycle)


def run(monitor, system, from_minute, to_minute, step=30.0):
    """Feed the monitor the readings between two minutes (counted from START) of a steady situation, one every
    ``step`` seconds, the way the watch's ticks would. Returns every event they made."""
    events = []
    t = from_minute * 60.0
    while t <= to_minute * 60.0 + 0.001:
        events += monitor.feed(reading(system, monitor.settings, START + t, int(round(t / step))))
        t += step
    return events
