"""What Windows and Mac share: numbers from psutil (CPU, memory, drives, network) and finding helper programs.

``BasePlatform`` takes its sources as arguments so tests can give fake OS answers:
``ps`` (the psutil module), ``runner`` (``process.run``), ``which`` (``shutil.which``), ``env`` and ``home``.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from . import NEEDS_ADMIN, NOT_SUPPORTED, DiskInfo, MemoryInfo, NetTotals, Unavailable, process


class BasePlatform:
    name = 'other'
    size_base = 1024          # drive sizes as the file manager shows them (Explorer: 1024s)

    def __init__(self, *, ps=None, runner=None, which=None, env=None, home=None):
        if ps is None:
            import psutil as ps
        self.ps = ps
        self.runner = runner or process.run
        self.which = which or shutil.which
        self.env = os.environ if env is None else env
        self.home = Path(home) if home else Path.home()

    # ----- where the app keeps its data (core.paths adds the app's own folder name) -----

    def user_data_root(self) -> Path:
        base = self.env.get('XDG_DATA_HOME')
        return Path(base) if base else self.home / '.local' / 'share'

    # ----- live numbers -----

    def cpu_percent(self) -> float:
        """Use of all processors together since the last call (the first call says 0)."""
        return float(self.ps.cpu_percent(interval=None))

    def cpu_count(self) -> int:
        return self.ps.cpu_count(logical=True) or 1

    def cpu_temperature(self):
        """Windows and macOS only give processor temperatures to programs running as administrator."""
        return Unavailable(NEEDS_ADMIN)

    def memory(self) -> MemoryInfo:
        info = self.ps.virtual_memory()
        return MemoryInfo(total=int(info.total), available=int(info.available))

    def disks(self) -> list[DiskInfo]:
        found, seen = [], set()
        for part in self.ps.disk_partitions(all=False):
            if not self.keep_disk(part):
                continue
            try:
                usage = self.ps.disk_usage(part.mountpoint)
            except OSError:             # an empty card reader, a drive that just went away…
                continue
            if usage.total <= 0 or part.mountpoint in seen:
                continue
            seen.add(part.mountpoint)
            found.append(DiskInfo(self.disk_name(part), part.mountpoint, int(usage.total), int(usage.free),
                                  self.is_system_disk(part)))
        return found

    def keep_disk(self, part) -> bool:
        options = set(part.opts.split(','))
        return bool(part.fstype) and ('ro' not in options or self.is_system_disk(part))

    def disk_name(self, part) -> str:
        return part.mountpoint

    def is_system_disk(self, part) -> bool:
        return part.mountpoint == '/'

    def net_totals(self) -> NetTotals:
        counters = self.ps.net_io_counters(pernic=True) or {}
        stats = self.ps.net_if_stats() or {}
        sent = received = 0
        for name, counter in counters.items():
            if not self.is_loopback(name):
                sent += counter.bytes_sent
                received += counter.bytes_recv
        connected = any(stat.isup for name, stat in stats.items() if not self.is_loopback(name))
        return NetTotals(sent, received, connected)

    @staticmethod
    def is_loopback(name: str) -> bool:
        lowered = name.lower()
        return lowered.startswith('lo') and (lowered == 'lo' or lowered[2:].isdigit()) or 'loopback' in lowered

    def gpus(self):
        """A list of GpuInfo, or Unavailable with the reason."""
        return Unavailable(NOT_SUPPORTED)

    # ----- helper programs -----

    def exe_name(self, name: str) -> str:
        return name

    def known_places(self, name: str) -> list[Path]:
        """Where a helper program usually is when it is not on PATH."""
        return []

    def find_program(self, name: str, extra_dirs=()) -> Path | None:
        """The helper program's full path: the app's own programs folder first, then PATH, then its usual places."""
        for folder in extra_dirs:
            candidate = Path(folder) / self.exe_name(name)
            if candidate.is_file():
                return candidate
        found = self.which(name)
        if found:
            return Path(found)
        for candidate in self.known_places(name):
            if candidate.is_file():
                return candidate
        return None
