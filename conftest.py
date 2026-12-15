"""Shared test setup. Every test gets its own temporary data folder (settings, history, programs) with English
chosen, so tests never touch the owner's real data, and windows are never shown on screen."""
from __future__ import annotations

import os
import types

import pytest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    from core import language, paths, platform, settings
    monkeypatch.setenv(paths.ENV_OVERRIDE, str(tmp_path / 'data'))
    settings.reset()
    settings.current().set(language.SETTING, language.ENGLISH)
    language.use(language.ENGLISH)
    yield settings.current()
    settings.reset()
    platform.use(None)
    language.use(language.ENGLISH)
    _back_to_light()


def _back_to_light():
    """A test that switched to dark (or started the theme manager with its own settings) leaves the next test light."""
    from core import theme
    if 'core.appearance' in __import__('sys').modules:
        from core import appearance
        appearance.manager().settings = None
    if theme.MODE != 'light':
        theme.set_mode('light')
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None and app.styleSheet():
            app.setStyleSheet(theme.build_qss())


@pytest.fixture(params=['en', 'es-MX'])
def in_language(request):
    """Run a test once in English and once in Spanish (Mexico)."""
    from core import language
    language.use(request.param)
    yield request.param
    language.use(language.ENGLISH)


# ---------- a fake psutil: the OS answers the platform layer reads ----------

def part(mountpoint, fstype='NTFS', opts='rw,fixed'):
    return types.SimpleNamespace(device=mountpoint, mountpoint=mountpoint, fstype=fstype, opts=opts)


class AccessDenied(Exception):
    """psutil.AccessDenied: the system refuses this program the answer."""


class NoSuchProcess(Exception):
    """psutil.NoSuchProcess: the program ended."""


class ZombieProcess(NoSuchProcess):
    """psutil.ZombieProcess."""


def connection(laddr=('192.0.2.10', 50000), raddr=('203.0.113.5', 443), status='ESTABLISHED', kind=1, family=2):
    """A psutil connection (``kind`` 1 = TCP, 2 = UDP): ``laddr`` / ``raddr`` are (address, port) or () for none."""
    pair = types.SimpleNamespace
    return pair(fd=-1, family=family, type=kind, status=status, pid=None,
                laddr=pair(ip=laddr[0], port=laddr[1]) if laddr else (),
                raddr=pair(ip=raddr[0], port=raddr[1]) if raddr else ())


class FakeProgram:
    def __init__(self, pid, name, found):
        self.pid, self.info, self._name, self._found = pid, {'name': name}, name, found

    def name(self):
        return self._name

    def net_connections(self, kind='inet'):
        if isinstance(self._found, Exception):
            raise self._found
        return list(self._found)


class FakePsutil:
    """Answers like psutil's, set by each test. ``usage`` maps a mount point to (total, free) or an OSError.
    ``everything`` is what ``net_connections`` gives (a list of connections with a ``pid``, or an exception to raise);
    ``programs`` are the programs ``process_iter`` walks through, each with its own connections or an exception."""

    AccessDenied, NoSuchProcess, ZombieProcess = AccessDenied, NoSuchProcess, ZombieProcess

    def __init__(self):
        self.cpu = [0.0]
        self.logical = 8
        self.total, self.available = 16 * 2**30, 8 * 2**30
        self.parts = [part('C:\\')]
        self.usage = {'C:\\': (500 * 2**30, 200 * 2**30)}
        self.counters = {'Ethernet': (1000, 2000), 'Loopback Pseudo-Interface 1': (9999, 9999)}
        self.up = {'Ethernet': True, 'Loopback Pseudo-Interface 1': True}
        self.everything = []
        self.programs = []

    def net_connections(self, kind='inet'):
        if isinstance(self.everything, Exception):
            raise self.everything
        return list(self.everything)

    def process_iter(self, attrs=None):
        return iter(list(self.programs))

    def Process(self, pid):
        for program in self.programs:
            if program.pid == pid:
                return program
        raise NoSuchProcess(pid)

    def cpu_percent(self, interval=None):
        return self.cpu.pop(0) if len(self.cpu) > 1 else self.cpu[0]

    def cpu_count(self, logical=True):
        return self.logical

    def virtual_memory(self):
        return types.SimpleNamespace(total=self.total, available=self.available)

    def disk_partitions(self, all=False):
        return list(self.parts)

    def disk_usage(self, mount):
        found = self.usage[mount]
        if isinstance(found, Exception):
            raise found
        total, free = found
        return types.SimpleNamespace(total=total, free=free, used=total - free)

    def net_io_counters(self, pernic=False):
        return {name: types.SimpleNamespace(bytes_sent=sent, bytes_recv=received)
                for name, (sent, received) in self.counters.items()}

    def net_if_stats(self):
        return {name: types.SimpleNamespace(isup=up) for name, up in self.up.items()}


@pytest.fixture
def fake_ps():
    return FakePsutil()
