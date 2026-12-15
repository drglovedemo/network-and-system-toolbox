"""Overview: live CPU, memory, GPU, drives and network, each with a plain verdict, and one verdict for the whole
computer. No Qt: ``Sampler.sample()`` runs on a background thread (``core.jobs.Ticker``) and returns a ``Snapshot``
that the page only has to show.

Each rule is a plain threshold below (no made-up health score). A part the computer won't show is "Limited" with the
reason; it never makes the overall verdict worse.
"""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass

from core import platform as platforms
from core.errors import explain
from core.platform import Unavailable
from core.verdict import Status, Verdict, overall

from . import texts

CPU_BUSY = 90               # % busy, on average over the last CPU_WINDOW samples → warning
CPU_WINDOW = 10             # samples (one a second)
MEMORY_HIGH = 85            # % in use → warning
MEMORY_FULL = 95            # % in use → critical
DRIVE_LOW = 10              # % free → warning
DRIVE_FULL = 5              # % free → critical
GPU_HOT = 83                # °C → warning (NVIDIA cards start slowing themselves down around here)
GPU_VERY_HOT = 90           # °C → critical
GPU_EVERY = 2.0             # seconds between GPU readings (nvidia-smi is a separate program)
DISKS_EVERY = 10.0          # seconds between drive readings (space changes slowly)


@dataclass(frozen=True)
class Scale:
    """Where a reading can sit, and its healthy part, for the page's range strip. Ends come from the thresholds."""
    low: float
    high: float
    band_low: float
    band_high: float
    low_text: str
    high_text: str


@dataclass(frozen=True)
class Row:
    key: str                    # stable id: 'cpu', 'memory', 'gpu:0', 'disk:C:'…
    name: str
    value: str
    percent: float | None       # how busy or full (0-100), None: not a share
    verdict: Verdict
    healthy: str = ''           # the healthy range in words ('under 85 % in use'), '' when there is no rule
    scale: Scale | None = None  # for the range strip; None: no honest scale, no strip
    reading: float | None = None    # where the reading sits on the scale
    reading_text: str = ''      # the reading with its unit, for the strip's tooltip


# ---------- the healthy ranges (the same thresholds as the rules below) ----------

def percent_scale(band_low: float, band_high: float, high_text: str) -> Scale:
    return Scale(0, 100, band_low, band_high, texts.PERCENT.format(n=0), high_text)


def cpu_scale() -> Scale:
    return percent_scale(0, CPU_BUSY, texts.PERCENT.format(n=100))


def memory_scale() -> Scale:
    return percent_scale(0, MEMORY_HIGH, texts.PERCENT.format(n=100))


def drive_scale() -> Scale:
    return percent_scale(DRIVE_LOW, 100, texts.PERCENT_FREE.format(n=100))


def gpu_scale() -> Scale:
    """0 to 100 °C: the hot and very hot rules (83, 90 °C) sit near the top, where cards slow themselves down."""
    return Scale(0, 100, 0, GPU_HOT, texts.DEGREES.format(n=0), texts.DEGREES.format(n=100))


@dataclass(frozen=True)
class Snapshot:
    verdict: Verdict            # the one line at the top
    rows: tuple[Row, ...]


# ---------- numbers in words ----------

def format_bytes(count: float, base: int = 1024) -> str:
    """A size in words. Memory is always counted in 1024s; drive sizes follow the computer's own file manager
    (Explorer counts in 1024s, Finder in 1000s: ``size_base`` of the platform)."""
    for unit in ('B', 'KB', 'MB', 'GB'):
        if abs(count) < base:
            return f'{count:.0f} {unit}' if unit in ('B', 'KB') else f'{count:.1f} {unit}'
        count /= base
    return f'{count:.1f} TB' if count < 100 else f'{count:.0f} TB'


def format_rate(bits_per_second: float) -> str:
    """Network speed in bits per second, the unit internet plans use."""
    value = max(0.0, bits_per_second)
    if value < 1e6:
        return f'{value / 1e3:.0f} kbit/s'
    if value < 1e9:
        mbit = value / 1e6
        return f'{mbit:.1f} Mbit/s' if mbit < 10 else f'{mbit:.0f} Mbit/s'
    return f'{value / 1e9:.2f} Gbit/s'


def _whole(value: float) -> str:
    return f'{value:.0f}'


# ---------- the rules ----------

def cpu_verdict(history) -> Verdict:
    if len(history) >= CPU_WINDOW and sum(history) / len(history) >= CPU_BUSY:
        return Verdict(Status.WARNING, texts.CPU_BUSY.format(limit=CPU_BUSY, seconds=CPU_WINDOW))
    return Verdict(Status.GOOD, texts.OK)


def memory_verdict(percent: float) -> Verdict:
    if percent >= MEMORY_FULL:
        return Verdict(Status.CRITICAL, texts.MEMORY_FULL.format(percent=_whole(percent)))
    if percent >= MEMORY_HIGH:
        return Verdict(Status.WARNING, texts.MEMORY_HIGH.format(percent=_whole(percent)))
    return Verdict(Status.GOOD, texts.OK)


def gpu_verdict(temperature: float | None) -> Verdict:
    if temperature is not None and temperature >= GPU_VERY_HOT:
        return Verdict(Status.CRITICAL, texts.GPU_VERY_HOT.format(degrees=_whole(temperature)))
    if temperature is not None and temperature >= GPU_HOT:
        return Verdict(Status.WARNING, texts.GPU_HOT.format(degrees=_whole(temperature)))
    return Verdict(Status.GOOD, texts.OK)


def drive_verdict(name: str, free_percent: float) -> Verdict:
    # Rounded down, so "4.9 % free" never reads as "5 % free" next to a "below 5 %" rule.
    shown = str(math.floor(free_percent))
    if free_percent < DRIVE_FULL:
        return Verdict(Status.CRITICAL, texts.DRIVE_FULL.format(name=name, percent=shown))
    if free_percent < DRIVE_LOW:
        return Verdict(Status.WARNING, texts.DRIVE_LOW.format(name=name, percent=shown))
    return Verdict(Status.GOOD, texts.OK)


def network_verdict(connected: bool) -> Verdict:
    return Verdict(Status.GOOD, texts.OK) if connected else Verdict(Status.WARNING, texts.NOT_CONNECTED)


def limited(reason: str) -> Verdict:
    return Verdict(Status.LIMITED, texts.REASONS.get(reason, texts.REASONS['not_supported']))


# ---------- sampling ----------

class Sampler:
    """Reads everything once a second (``sample``). Keeps what it needs between readings: the CPU's recent history,
    the last network totals (speed = difference over time) and the slower GPU and drive readings."""

    def __init__(self, system=None, *, clock=time.monotonic, settle: float = 0.3):
        self.system = system or platforms.current()
        self.clock = clock
        self.base = getattr(self.system, 'size_base', 1024)
        self.cpu_history: deque[float] = deque(maxlen=CPU_WINDOW)
        self._gpu_rows: list[Row] = []
        self._gpu_at = -math.inf
        self._disk_rows: list[Row] = []
        self._disks_at = -math.inf
        self._net_last = None
        # The CPU use and network speed are measured between two readings: take the first one now.
        self._safe(self.system.cpu_percent)
        self._safe(self._remember_network)
        if settle:
            time.sleep(settle)

    @staticmethod
    def _safe(fn):
        try:
            return fn()
        except Exception:
            return None

    def _remember_network(self):
        self._net_last = (self.clock(), self.system.net_totals())

    def sample(self) -> Snapshot:
        now = self.clock()
        rows: list[Row] = []
        rows += self._part('cpu', texts.CPU, self._cpu)
        rows += self._part('cpu_temperature', texts.CPU_TEMPERATURE, self._cpu_temperature)
        rows += self._part('memory', texts.MEMORY, self._memory)
        if now - self._gpu_at >= GPU_EVERY:
            self._gpu_rows = self._part('gpu', texts.GPU, self._gpus)
            self._gpu_at = now
        rows += self._gpu_rows
        if now - self._disks_at >= DISKS_EVERY:
            self._disk_rows = self._part('disk', texts.DRIVE.format(name=''), self._disks)
            self._disks_at = now
        rows += self._disk_rows
        rows += self._part('network', texts.NETWORK, lambda: self._network(now))
        return Snapshot(overall([r.verdict for r in rows], texts.ALL_GOOD, texts.MORE), tuple(rows))

    @staticmethod
    def _part(key: str, name: str, fn) -> list[Row]:
        """One part's rows; a part that fails becomes one "Limited" row with the reason, and the rest still shows."""
        try:
            return fn()
        except Exception as error:
            return [Row(key, name.strip(), texts.NOT_READ, None,
                        Verdict(Status.LIMITED, texts.READ_FAILED.format(detail=explain(error))))]

    def _cpu(self) -> list[Row]:
        percent = self.system.cpu_percent()
        self.cpu_history.append(percent)
        value = texts.CPU_VALUE.format(percent=_whole(percent), count=self.system.cpu_count())
        average = sum(self.cpu_history) / len(self.cpu_history)     # the rule judges the average, so does the strip
        return [Row('cpu', texts.CPU, value, percent, cpu_verdict(self.cpu_history),
                    texts.HEALTHY_CPU.format(limit=CPU_BUSY, seconds=CPU_WINDOW), cpu_scale(), average,
                    texts.PERCENT.format(n=_whole(average)))]

    def _cpu_temperature(self) -> list[Row]:
        reading = self.system.cpu_temperature()
        if isinstance(reading, Unavailable):
            return [Row('cpu_temperature', texts.CPU_TEMPERATURE, texts.NOT_READ, None, limited(reading.reason))]
        return [Row('cpu_temperature', texts.CPU_TEMPERATURE, texts.GPU_TEMPERATURE.format(degrees=_whole(reading)),
                    None, Verdict(Status.GOOD, texts.OK))]

    def _memory(self) -> list[Row]:
        info = self.system.memory()
        used = max(0, info.total - info.available)
        percent = 100 * used / info.total if info.total else 0.0
        value = texts.MEMORY_VALUE.format(used=format_bytes(used), total=format_bytes(info.total),
                                          percent=_whole(percent))
        return [Row('memory', texts.MEMORY, value, percent, memory_verdict(percent),
                    texts.HEALTHY_MEMORY.format(limit=MEMORY_HIGH), memory_scale(), percent,
                    texts.PERCENT.format(n=_whole(percent)))]

    def _gpus(self) -> list[Row]:
        found = self.system.gpus()
        if isinstance(found, Unavailable):
            return [Row('gpu', texts.GPU, texts.NOT_READ, None, limited(found.reason))]
        rows = []
        for number, gpu in enumerate(found):
            parts = [gpu.name]
            if gpu.usage is not None:
                parts.append(texts.GPU_USAGE.format(percent=_whole(gpu.usage)))
            if gpu.temperature is not None:
                parts.append(texts.GPU_TEMPERATURE.format(degrees=_whole(gpu.temperature)))
            if gpu.memory_used is not None and gpu.memory_total:
                parts.append(texts.GPU_MEMORY.format(used=format_bytes(gpu.memory_used),
                                                     total=format_bytes(gpu.memory_total)))
            name = texts.GPU if len(found) == 1 else f'{texts.GPU} {number + 1}'
            hot = gpu.temperature is not None
            rows.append(Row(f'gpu:{number}', name, ' · '.join(parts), gpu.usage, gpu_verdict(gpu.temperature),
                            texts.HEALTHY_GPU.format(limit=GPU_HOT) if hot else '', gpu_scale() if hot else None,
                            gpu.temperature, texts.DEGREES.format(n=_whole(gpu.temperature)) if hot else ''))
        return rows

    def _disks(self) -> list[Row]:
        rows = []
        for disk in self.system.disks():
            free_percent = 100 * disk.free / disk.total
            value = texts.DRIVE_VALUE.format(free=format_bytes(disk.free, self.base),
                                             total=format_bytes(disk.total, self.base),
                                             percent=str(math.floor(free_percent)))
            rows.append(Row(f'disk:{disk.mount}', texts.DRIVE.format(name=disk.name), value, 100 - free_percent,
                            drive_verdict(disk.name, free_percent), texts.HEALTHY_DRIVE.format(limit=DRIVE_LOW),
                            drive_scale(), free_percent,
                            texts.PERCENT_FREE.format(n=str(math.floor(free_percent)))))
        return rows

    def _network(self, now: float) -> list[Row]:
        totals = self.system.net_totals()
        last, self._net_last = self._net_last, (now, totals)
        if last is None or now <= last[0]:
            value = texts.MEASURING
        else:
            seconds = now - last[0]
            # Counters start again from 0 when an adapter resets: never show a negative speed.
            down = max(0, totals.received - last[1].received) * 8 / seconds
            up = max(0, totals.sent - last[1].sent) * 8 / seconds
            value = texts.NETWORK_VALUE.format(down=format_rate(down), up=format_rate(up))
        return [Row('network', texts.NETWORK, value, None, network_verdict(totals.connected), texts.HEALTHY_NETWORK)]
