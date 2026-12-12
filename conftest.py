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


class FakePsutil:
    """Answers like psutil's, set by each test. ``usage`` maps a mount point to (total, free) or an OSError."""

    def __init__(self):
        self.cpu = [0.0]
        self.logical = 8
        self.total, self.available = 16 * 2**30, 8 * 2**30
        self.parts = [part('C:\\')]
        self.usage = {'C:\\': (500 * 2**30, 200 * 2**30)}
        self.counters = {'Ethernet': (1000, 2000), 'Loopback Pseudo-Interface 1': (9999, 9999)}
        self.up = {'Ethernet': True, 'Loopback Pseudo-Interface 1': True}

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
