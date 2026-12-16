"""Benchmark, the part without Qt: the quick tests, the comparison with earlier runs and the plain-words verdict.

Four measurements, each short and each reported as a plain speed (no made-up score):

- **Processor**: how many megabytes per second one core can hash with SHA-256 (``hashlib`` runs outside Python's
  interpreter lock, so threads really use the cores), then the same on every logical processor at once.
- **Memory**: copying and scanning a 128 MB block (bigger than any processor cache).
- **Drive**: writing, then reading back, a 128 MB scratch file inside the app's own temp folder (``core.paths``). The
  write waits until the data is on the drive (fsync). The read skips the system's file cache where the system lets it
  (``platform.read_uncached``); where it does not, the figure is marked as possibly flattered. The scratch file is
  deleted when the test ends for any reason (done, Cancel, error), and a leftover from a crash is removed at the next
  start. Nothing of the owner's is ever touched.

A run is compared with the **median of the last five earlier runs** of the same measurement ("your usual"). Within 20 %
of it, or faster, is fine; 20 % or more below it is a warning. Memory and drives also have a floor that is slow for any
computer (the constants below). The first run has nothing to compare with: it says so and becomes the starting point.
A part that could not run (not enough free space, the drive refused) is a "Limited" row with the reason; the rest
still shows. Cancel keeps nothing.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import statistics
import threading
import time
from dataclasses import dataclass, field, replace

from core import paths
from core.errors import HealthError
from core.history import BenchmarkRow, History
from core.platform import Unavailable
from core.verdict import Scale, Status, Verdict, overall

from . import texts

# ----- the rules (one place) -----
SLOWER_BY = 0.20            # 20 % or more below your usual → warning
USUAL_FROM = 5              # your usual = the median of the last 5 earlier runs
DISK_FLOOR = 40.0           # MB/s: below this a write or read is slow for any drive (an old USB stick, a failing drive)
RAM_FLOOR = 1000.0          # MB/s: below this the memory copy is slow for any computer made this century
MB = 1_000_000              # speeds are in decimal megabytes per second, as drive makers print them
MIB = 2**20
SCRATCH_PREFIX, SCRATCH_SUFFIX = 'benchmark-', '.tmp'

KEYS = ('cpu_single', 'cpu_multi', 'ram_copy', 'ram_read', 'disk_write', 'disk_read')


@dataclass(frozen=True)
class Plan:
    """How long and how big. The real plan is about 10 to 20 seconds on a normal computer; the tests use a tiny one."""
    cpu_seconds: float = 3.0            # each of the one-core and all-cores tests
    ram_seconds: float = 1.5            # each of copy and scan
    ram_bytes: int = 128 * MIB
    disk_bytes: int = 128 * MIB
    block: int = 4 * MIB                # the drive is written and read in blocks this big
    hash_block: int = 16 * MIB          # one hashing call: big, so the window's own work (it needs Python's lock for
                                        # a moment) cannot slow the workers down much; Cancel waits at most one call
    cores: int | None = None            # None: every logical processor


QUICK = Plan()
TINY = Plan(cpu_seconds=0.05, ram_seconds=0.02, ram_bytes=2 * MIB, disk_bytes=2 * MIB, block=MIB, hash_block=MIB, cores=2)


@dataclass
class Measured:
    """What one run found. ``None`` = not measured; ``skipped`` says why, per part ('cpu', 'ram', 'disk')."""
    cores: int = 1
    cpu_single: float | None = None
    cpu_multi: float | None = None
    ram_copy: float | None = None
    ram_read: float | None = None
    disk_write: float | None = None
    disk_read: float | None = None
    disk_cached: bool = False                       # the read could not skip the system's cache
    skipped: dict = field(default_factory=dict)     # 'ram' / 'disk' → a key of texts.SKIP_REASONS (+ detail)

    def value(self, key: str) -> float | None:
        return getattr(self, key)

    def any(self) -> bool:
        return any(self.value(k) is not None for k in KEYS)

    def row(self, now: float) -> BenchmarkRow:
        return BenchmarkRow(int(now), self.cores, *(self.value(k) for k in KEYS), int(self.disk_cached))


# ======================================================================= the measurements

class Stage:
    """Reports progress (0-100 over the whole run) and checks Cancel. ``stages`` = how many parts will run."""

    def __init__(self, on_progress=None, cancel=None):
        self.on_progress, self.cancel = on_progress, cancel
        self.weights = {'cpu_single': 18, 'cpu_multi': 18, 'ram_copy': 8, 'ram_read': 8, 'disk_write': 24,
                        'disk_read': 24}
        self.done = 0.0

    def check(self):
        if self.cancel is not None:
            self.cancel.check()

    def report(self, key: str, fraction: float):
        if self.on_progress is not None:
            self.on_progress(min(100.0, self.done + self.weights[key] * max(0.0, min(1.0, fraction))), key)

    def finish(self, key: str):
        self.done += self.weights[key]
        self.report_done(key)

    def report_done(self, key: str):
        if self.on_progress is not None:
            self.on_progress(min(100.0, self.done), key)


def _hash_for(seconds: float, stop: threading.Event, deadline_from: float, buffer: bytes) -> int:
    """Hash ``buffer`` over and over until the time is up or ``stop`` is set. Returns the bytes hashed."""
    done, size, sha = 0, len(buffer), hashlib.sha256
    while time.perf_counter() - deadline_from < seconds and not stop.is_set():
        sha(buffer).digest()
        done += size
    return done


def cpu(plan: Plan, stage: Stage, threads: int, key: str) -> float:
    """Megabytes per second hashed by ``threads`` workers at once for ``plan.cpu_seconds``."""
    buffer = os.urandom(plan.hash_block)           # one read-only block shared by every worker
    stop = threading.Event()
    results = [0] * threads
    began = time.perf_counter()

    def work(index):
        results[index] = _hash_for(plan.cpu_seconds, stop, began, buffer)

    workers = [threading.Thread(target=work, args=(i,), daemon=True, name=f'bench-{key}-{i}') for i in range(threads)]
    for worker in workers:
        worker.start()
    try:
        while any(w.is_alive() for w in workers):
            stage.report(key, (time.perf_counter() - began) / plan.cpu_seconds)
            stage.check()
            workers[0].join(0.05)
    except BaseException:
        stop.set()                                  # Cancel or anything else: the workers stop within one hash
        for worker in workers:
            worker.join(2)
        raise
    elapsed = max(time.perf_counter() - began, 1e-6)
    return sum(results) / elapsed / MB


def ram(plan: Plan, stage: Stage, system) -> tuple[float, float, int]:
    """(copy MB/s, scan MB/s, bytes used). Raises LookupError('ram_low') when there is no room for the blocks."""
    size = plan.ram_bytes
    try:
        available = system.memory().available
    except Exception:
        available = size * 4
    while size > 8 * MIB and size * 3 > available:
        size //= 2                                  # a small, busy computer: a smaller block, never swapping
    if size * 3 > available:
        raise LookupError('ram_low')
    source = bytearray(b'\xa5') * size              # filled, so no page stays "free" and shared
    target = bytearray(size)
    target[:] = source                              # touch every page before timing
    view_s, view_t = memoryview(source), memoryview(target)
    try:
        speeds = []
        for key, step in (('ram_copy', lambda: view_t.__setitem__(slice(None), view_s)),
                          ('ram_read', lambda: source.find(b'\x01'))):
            began, passes = time.perf_counter(), 0
            while True:
                step()
                passes += 1
                stage.check()
                spent = time.perf_counter() - began
                stage.report(key, spent / plan.ram_seconds)
                if spent >= plan.ram_seconds:
                    break
            speeds.append(passes * size / max(spent, 1e-6) / MB)
            stage.finish(key)
        return speeds[0], speeds[1], size
    finally:
        view_s.release()
        view_t.release()


def scratch_files(folder) -> list:
    try:
        return [p for p in folder.iterdir() if p.name.startswith(SCRATCH_PREFIX) and p.name.endswith(SCRATCH_SUFFIX)]
    except OSError:
        return []


def remove_leftovers(folder) -> None:
    """Scratch files of our own that an earlier run left behind (a crash, a power cut). Nothing else is touched."""
    for path in scratch_files(folder):
        _delete(path)


def _delete(path, tries: int = 5) -> bool:
    for attempt in range(tries):
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return True
        except OSError:                             # a virus scanner may hold it for a moment (Windows)
            time.sleep(0.1 * (attempt + 1))
    return False


def disk(plan: Plan, stage: Stage, system, folder=None) -> tuple[float, float, bool]:
    """(write MB/s, read MB/s, read may be flattered by the cache). The scratch file is always deleted. Raises
    LookupError('disk_space') when the drive has no room, OSError when the drive refuses."""
    folder = folder or paths.temp_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(folder).free < plan.disk_bytes * 3:
        raise LookupError('disk_space')
    remove_leftovers(folder)
    path = folder / f'{SCRATCH_PREFIX}{os.getpid()}-{int(time.time() * 1000)}{SCRATCH_SUFFIX}'
    block = os.urandom(plan.block)                  # random, so a drive that compresses cannot cheat
    blocks = max(1, plan.disk_bytes // plan.block)
    total = blocks * plan.block
    try:
        began = time.perf_counter()
        with open(path, 'wb', buffering=0) as handle:
            for index in range(blocks):
                handle.write(block)
                stage.check()
                stage.report('disk_write', (index + 1) / blocks * 0.95)
            handle.flush()
            os.fsync(handle.fileno())               # the data is on the drive, not waiting in memory
        write = total / max(time.perf_counter() - began, 1e-6) / MB
        stage.finish('disk_write')

        def on_block(read_so_far: int):
            stage.report('disk_read', read_so_far / total)
            stage.check()

        began = time.perf_counter()
        count = system.read_uncached(path, plan.block, on_block)
        cached = isinstance(count, Unavailable)
        if cached:                                  # this computer cannot skip its cache: read normally, say so
            count = 0
            with open(path, 'rb', buffering=0) as handle:
                while chunk := handle.read(plan.block):
                    count += len(chunk)
                    on_block(count)
        read = count / max(time.perf_counter() - began, 1e-6) / MB
        stage.finish('disk_read')
        return write, read, cached
    finally:
        _delete(path)


def measure(system, plan: Plan = QUICK, on_progress=None, cancel=None, folder=None) -> Measured:
    """All the tests in order. Raises Cancelled when Cancel was pressed (then nothing is kept). A part that cannot run
    is skipped with its reason in ``skipped``; the others still run."""
    stage = Stage(on_progress, cancel)
    found = Measured()
    cores = plan.cores or system.cpu_count() or 1
    found.cores = max(1, int(cores))
    stage.check()
    found.cpu_single = cpu(plan, stage, 1, 'cpu_single')
    stage.finish('cpu_single')
    found.cpu_multi = cpu(plan, stage, found.cores, 'cpu_multi') if found.cores > 1 else found.cpu_single
    stage.finish('cpu_multi')
    try:
        found.ram_copy, found.ram_read, _ = ram(plan, stage, system)
    except LookupError as error:
        found.skipped['ram'] = str(error)
        stage.done += stage.weights['ram_copy'] + stage.weights['ram_read']
    except MemoryError:
        found.skipped['ram'] = 'ram_low'
        stage.done += stage.weights['ram_copy'] + stage.weights['ram_read']
    try:
        found.disk_write, found.disk_read, found.disk_cached = disk(plan, stage, system, folder)
    except LookupError as error:
        found.skipped['disk'] = str(error)
    except OSError as error:
        found.skipped['disk'] = 'disk_error'
        found.skipped['disk_detail'] = str(error.strerror or error)
    stage.report_done('disk_read')
    return found


# ======================================================================= comparing and judging

@dataclass(frozen=True)
class Row:
    key: str                            # one of KEYS
    status: Status
    value: str                          # '2.4 GB/s'
    healthy: str                        # 'within 20% of your usual (2.5 GB/s)' / 'first run: your starting point'
    detail: str = ''                    # why (non-good rows) or a plain note
    scale: Scale | None = None
    change: float | None = None         # fraction against your usual (-0.34 = 34 % slower); None: no earlier run
    reason: str = ''                    # the sentence that made it a warning ('' for the others)

    @property
    def name(self) -> str:
        return texts.NAMES[self.key]


@dataclass(frozen=True)
class Report:
    verdict: Verdict
    rows: tuple
    note: str = ''                      # what could not run ('' = everything ran)
    meta: str = ''                      # 'Run on 15 Dec 2026, 14:32 · 12 s'
    saved: str = ''                     # 'This is run 4.' / why it could not be saved


def speed_text(mb_per_s: float) -> str:
    """'540 MB/s', '2.4 GB/s' (decimal, as drive and memory makers print them)."""
    if mb_per_s >= 1000:
        gb = mb_per_s / 1000
        return texts.GB_S.format(value=f'{gb:.1f}' if gb < 100 else f'{gb:.0f}')
    return texts.MB_S.format(value=f'{mb_per_s:.0f}')


def usual(earlier, key: str) -> float | None:
    """Your usual for one measurement: the median of the last USUAL_FROM earlier runs that measured it."""
    values = [getattr(r, key) for r in earlier if getattr(r, key) is not None][-USUAL_FROM:]
    return statistics.median(values) if values else None


def _scale(value: float, typical: float | None) -> Scale | None:
    if typical is None:
        return None
    top = max(typical * 1.5, value * 1.1)
    return Scale(0, top, typical * (1 - SLOWER_BY), top, '0', speed_text(top), value, speed_text(value))


def _floor(key: str) -> float:
    return DISK_FLOOR if key.startswith('disk') else RAM_FLOOR if key.startswith('ram') else 0.0


def judge_row(key: str, value: float, typical: float | None, found: Measured) -> Row:
    shown = speed_text(value)
    detail = ''
    if key == 'cpu_multi' and found.cpu_single:
        detail = texts.TIMES_ONE_CORE.format(times=f'{value / found.cpu_single:.1f}', cores=found.cores)
    if key == 'disk_read' and found.disk_cached:
        detail = (detail + ' ' + texts.CACHED_READ).strip()
    change = None if typical is None else value / typical - 1
    floor = _floor(key)
    if floor and value < floor:
        status = Status.WARNING
        reason = texts.SLOW_FOR_ANY[key]
    elif change is not None and change <= -SLOWER_BY:
        status = Status.WARNING
        reason = texts.SLOWER_THAN_USUAL.format(name=texts.NAMES[key], percent=round(-change * 100),
                                                usual=speed_text(typical))
    else:
        status, reason = Status.GOOD, ''
    if typical is None:
        healthy = texts.FIRST_RUN
    else:
        healthy = texts.HEALTHY_FROM.format(limit=speed_text(typical * (1 - SLOWER_BY)), usual=speed_text(typical))
    if change is not None and status == Status.GOOD:
        detail = (detail + ' ' + (texts.FASTER.format(percent=round(change * 100)) if change >= 0.05 else
                                  texts.ABOUT_SAME)).strip()
    return Row(key, status, shown, healthy, detail, _scale(value, typical), change, reason)


def skipped_rows(found: Measured) -> tuple:
    """Limited rows for the parts that could not run, so the page says what is missing and why."""
    rows = []
    for part, keys in (('ram', ('ram_copy', 'ram_read')), ('disk', ('disk_write', 'disk_read'))):
        reason = found.skipped.get(part)
        if not reason:
            continue
        text = texts.SKIP_REASONS.get(reason, texts.SKIP_REASONS['disk_error'])
        if reason == 'disk_error':
            text = text.format(detail=found.skipped.get('disk_detail', ''))
        rows += [Row(key, Status.LIMITED, texts.NOT_MEASURED, '', text) for key in keys]
    return tuple(rows)


def judge(found: Measured, earlier=(), when: float | None = None, seconds: float | None = None) -> Report:
    """A run + the earlier saved runs (oldest first) → verdict, rows and a note about what could not run."""
    rows, verdicts = [], []
    for key in KEYS:
        value = found.value(key)
        if value is None:
            continue
        row = judge_row(key, value, usual(earlier, key), found)
        rows.append(row)
        if row.status == Status.WARNING:
            verdicts.append(Verdict(Status.WARNING, row.reason))
    missing = skipped_rows(found)
    rows += missing
    rows.sort(key=lambda r: KEYS.index(r.key))
    note = ' '.join(dict.fromkeys(r.detail for r in missing))
    compared = any(r.change is not None for r in rows)
    if not any(r.status != Status.LIMITED for r in rows):
        verdict = Verdict(Status.LIMITED, texts.NOTHING_MEASURED)
    elif verdicts:
        verdict = overall(verdicts, '', texts.MORE)
    elif compared:
        verdict = Verdict(Status.GOOD, texts.AS_FAST_AS_USUAL)
    else:
        verdict = Verdict(Status.GOOD, texts.FIRST_RUN_VERDICT)
    meta = ''
    if when is not None:
        meta = texts.META.format(when=time.strftime('%Y-%m-%d %H:%M', time.localtime(when)))
        if seconds is not None:
            meta += ' · ' + texts.SECONDS.format(seconds=round(seconds))
    return Report(verdict, tuple(rows), note, meta)


# ======================================================================= the whole run

@dataclass(frozen=True)
class Outcome:
    report: Report
    row: BenchmarkRow | None            # what was saved (None: nothing measured, or the history could not be written)
    earlier: tuple                      # the saved runs before this one, oldest first
    saved_problem: str = ''             # why it was not saved ('' = saved)


def run(system, plan: Plan = QUICK, job=None, history: History | None = None, keep_days: float = 365, folder=None,
        clock=time.time) -> Outcome:
    """The whole benchmark as a background job: measure (progress and Cancel through ``job``), compare with the history,
    save the run, prune. Cancel raises Cancelled and keeps nothing. A history that cannot be read or written never
    hides the result."""
    def on_progress(percent, key):
        if job is not None:
            job.report(percent, texts.STAGES[key])

    history = history or History()
    began = time.perf_counter()
    found = measure(system, plan, on_progress, getattr(job, 'token', None), folder)
    seconds = time.perf_counter() - began
    now = clock()
    problem = ''
    try:
        earlier = tuple(history.benchmarks(0, now))
    except HealthError as error:
        earlier, problem = (), texts.NOT_SAVED.format(detail=error)
    report = judge(found, earlier, now, seconds)
    row = None
    if found.any() and not problem:
        try:
            row = found.row(now)
            history.add_benchmark(row)
            history.prune(keep_days)
            report = replace(report, saved=texts.RUN_NUMBER.format(count=len(earlier) + 1))
        except HealthError as error:
            row, problem = None, texts.NOT_SAVED.format(detail=error)
    if problem:
        report = replace(report, saved=problem)
    return Outcome(report, row, earlier, problem)


def table_rows(runs, limit: int = 10) -> list:
    """The saved runs for the history table: newest first, at most ``limit``; each a tuple of the date text and the six
    speeds in words ('' = not measured)."""
    out = []
    for r in list(runs)[-limit:][::-1]:
        out.append((time.strftime('%Y-%m-%d %H:%M', time.localtime(r.time)),
                    *(speed_text(getattr(r, k)) if getattr(r, k) is not None else texts.DASH for k in KEYS)))
    return out


def measured_from(row: BenchmarkRow) -> Measured:
    """A saved run as a ``Measured`` again, to show it with the same words as a fresh one."""
    found = Measured(cores=row.cores, disk_cached=bool(row.disk_cached))
    for key in KEYS:
        setattr(found, key, getattr(row, key))
    return found


def last_report(runs) -> Report | None:
    """The newest saved run judged against the ones before it (what the page shows when it opens), None without runs."""
    runs = list(runs)
    if not runs:
        return None
    last = runs[-1]
    report = judge(measured_from(last), runs[:-1], last.time)
    return replace(report, saved=texts.RUN_NUMBER.format(count=len(runs)))
