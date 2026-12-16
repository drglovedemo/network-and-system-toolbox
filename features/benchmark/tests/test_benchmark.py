"""Benchmark: the measurements with a tiny plan (fake sizes, fractions of a second), the scratch file always deleted,
the comparison with earlier runs, the history, and the page built offscreen."""
from __future__ import annotations

import os
import shutil
import sys

import pytest

from core import language, paths
from core.errors import Cancelled
from core.history import BenchmarkRow, History
from core.platform import MemoryInfo, Unavailable, NOT_SUPPORTED
from core.platform.common import BasePlatform
from core.verdict import Status
from features.benchmark import logic, texts

MB = logic.MB


class Computer(BasePlatform):
    """A computer with fake memory and an optional cache-skipping reader."""

    def __init__(self, available=8 * 2**30, uncached=False, cores=2, **kwargs):
        super().__init__(**kwargs)
        self.available, self.uncached, self.cores = available, uncached, cores
        self.read_with = None

    def memory(self):
        return MemoryInfo(total=16 * 2**30, available=self.available)

    def cpu_count(self):
        return self.cores

    def read_uncached(self, path, block=4 * 2**20, on_block=None):
        if not self.uncached:
            return Unavailable(NOT_SUPPORTED)
        total = 0
        with open(path, 'rb', buffering=0) as handle:
            while chunk := handle.read(block):
                total += len(chunk)
                if on_block:
                    on_block(total)
        return total


class Token:
    def __init__(self):
        self.cancelled = False

    def check(self):
        if self.cancelled:
            raise Cancelled()


def run_row(time=1000, **speeds):
    values = dict(cores=8, cpu_single=2000.0, cpu_multi=12000.0, ram_copy=6000.0, ram_read=9000.0,
                  disk_write=1000.0, disk_read=2000.0, disk_cached=0)
    values.update(speeds)
    return BenchmarkRow(time, **values)


def measured(**changes):
    found = logic.Measured(cores=8, cpu_single=2000.0, cpu_multi=12000.0, ram_copy=6000.0, ram_read=9000.0,
                           disk_write=1000.0, disk_read=2000.0)
    for key, value in changes.items():
        setattr(found, key, value)
    return found


def temp_files():
    folder = paths.temp_dir()
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# ----- the measurements (tiny plan) -----

def test_every_part_measures_a_positive_speed_and_progress_runs_to_100():
    marks = []
    found = logic.measure(Computer(uncached=True), logic.TINY, lambda p, k: marks.append((p, k)))
    assert all(found.value(k) and found.value(k) > 0 for k in logic.KEYS)
    assert found.cores == 2 and found.disk_cached is False and not found.skipped
    assert [p for p, _ in marks] == sorted(p for p, _ in marks) and marks[-1][0] == 100
    assert {k for _, k in marks} == set(logic.KEYS)
    assert temp_files() == []


def test_the_scratch_file_lives_in_the_apps_temp_folder_and_is_gone_afterwards():
    seen = []

    class Watching(Computer):
        def read_uncached(self, path, block=4 * 2**20, on_block=None):
            seen.append((path, path.exists(), path.parent))
            return super().read_uncached(path, block, on_block)

    logic.measure(Watching(uncached=True), logic.TINY)
    path, existed, parent = seen[0]
    assert existed and parent == paths.temp_dir() and not path.exists()
    assert path.stat().st_size if path.exists() else True


def test_a_system_that_cannot_skip_its_cache_reads_normally_and_says_so():
    found = logic.measure(Computer(uncached=False), logic.TINY)
    assert found.disk_cached is True and found.disk_read > 0
    report = logic.judge(found)
    assert texts.CACHED_READ in {r.key: r for r in report.rows}['disk_read'].detail


@pytest.mark.parametrize('stop_at', ['cpu_single', 'cpu_multi', 'ram_copy', 'ram_read', 'disk_write', 'disk_read'])
def test_cancel_stops_at_any_part_and_leaves_no_scratch_file(stop_at):
    token = Token()

    def progress(percent, key):
        if key == stop_at and percent > 0:
            token.cancelled = True
    with pytest.raises(Cancelled):
        logic.measure(Computer(uncached=True), logic.TINY, progress, token)
    assert temp_files() == []


def test_cancel_during_the_windows_style_read_also_deletes_the_file():
    token = Token()

    def progress(percent, key):
        if key == 'disk_read':
            token.cancelled = True
    with pytest.raises(Cancelled):
        logic.measure(Computer(uncached=False), logic.TINY, progress, token)
    assert temp_files() == []


def test_a_drive_that_refuses_skips_only_the_drive_part_and_deletes_the_file(monkeypatch):
    def refuse(fd):
        raise OSError(5, 'The drive refused')
    monkeypatch.setattr(os, 'fsync', refuse)
    found = logic.measure(Computer(), logic.TINY)
    assert found.skipped['disk'] == 'disk_error' and found.disk_write is None and found.cpu_single
    assert temp_files() == []
    report = logic.judge(found)
    limited = [r for r in report.rows if r.status == Status.LIMITED]
    assert {r.key for r in limited} == {'disk_write', 'disk_read'} and 'The drive refused' in report.note


def test_not_enough_free_space_skips_the_drive_part(monkeypatch):
    monkeypatch.setattr(shutil, 'disk_usage', lambda p: shutil._ntuple_diskusage(100, 99, 1))
    found = logic.measure(Computer(), logic.TINY)
    assert found.skipped == {'disk': 'disk_space'} and found.ram_copy and found.disk_write is None
    assert temp_files() == []


def test_too_little_free_memory_skips_the_memory_part():
    found = logic.measure(Computer(available=MB), logic.TINY)
    assert found.skipped == {'ram': 'ram_low'} and found.ram_copy is None and found.disk_write
    rows = {r.key: r for r in logic.judge(found).rows}
    assert rows['ram_copy'].status == Status.LIMITED and rows['ram_copy'].value == texts.NOT_MEASURED


def test_a_small_busy_computer_gets_a_smaller_memory_block():
    plan = logic.Plan(cpu_seconds=0.02, ram_seconds=0.02, ram_bytes=64 * 2**20, disk_bytes=2**20, block=2**20, cores=1)
    found = logic.measure(Computer(available=100 * 2**20), plan)       # 3 x 64 MiB do not fit, 3 x 32 MiB do
    assert found.ram_copy and not found.skipped


def test_leftovers_of_a_crash_are_removed_at_the_next_start_and_nothing_else_is_touched():
    folder = paths.temp_dir()
    folder.mkdir(parents=True)
    (folder / 'benchmark-1-2.tmp').write_bytes(b'x')
    (folder / 'notes.txt').write_text('mine')
    logic.measure(Computer(), logic.TINY)
    assert temp_files() == ['notes.txt']


def test_one_core_computers_do_not_run_the_all_cores_test_twice():
    from dataclasses import replace
    found = logic.measure(Computer(cores=1), replace(logic.TINY, cores=None))
    assert found.cpu_multi == found.cpu_single and found.cores == 1


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows only')
def test_the_real_windows_reader_reads_every_byte_past_the_cache(tmp_path):
    from core.platform.windows import WindowsPlatform
    path = tmp_path / 'x.bin'
    path.write_bytes(os.urandom(5 * 2**20 + 123))                  # not a multiple of the sector size
    seen = []
    assert WindowsPlatform().read_uncached(path, 2**20, seen.append) == 5 * 2**20 + 123
    assert seen[-1] == 5 * 2**20 + 123 and len(seen) >= 5


def test_the_mac_reader_asks_for_no_cache(tmp_path, monkeypatch):
    from core.platform import mac, uncached
    import types
    calls = []
    fake = types.SimpleNamespace(F_NOCACHE=48, fcntl=lambda fd, op, arg: calls.append((op, arg)))
    monkeypatch.setitem(sys.modules, 'fcntl', fake)
    path = tmp_path / 'x.bin'
    path.write_bytes(b'a' * 5000)
    assert uncached.read_mac(path, 1024) == 5000 and calls == [(48, 1)]
    assert hasattr(mac.MacPlatform, 'read_uncached')


def test_a_refused_uncached_read_becomes_unavailable():
    from core.platform.common import BasePlatform as Base
    def refuse(path, block, on_block):
        raise OSError(1, 'no')
    assert Base()._uncached(refuse, 'x', 1, None) == Unavailable(NOT_SUPPORTED)


# ----- comparing and judging -----

def test_the_first_run_has_nothing_to_compare_with(in_language):
    report = logic.judge(measured())
    assert report.verdict.status == Status.GOOD and report.verdict.text == texts.FIRST_RUN_VERDICT
    assert all(r.healthy == texts.FIRST_RUN and r.scale is None and r.change is None for r in report.rows)
    assert [r.key for r in report.rows] == list(logic.KEYS)


def test_as_fast_as_usual_within_20_percent(in_language):
    earlier = [run_row(1), run_row(2)]
    report = logic.judge(measured(disk_write=801.0), earlier)          # 19.9 % slower: still fine
    assert report.verdict == logic.Verdict(Status.GOOD, texts.AS_FAST_AS_USUAL)
    row = {r.key: r for r in report.rows}['disk_write']
    assert row.status == Status.GOOD and row.scale is not None and row.scale.band_low == pytest.approx(800.0)
    assert row.healthy == texts.HEALTHY_FROM.format(limit='800 MB/s', usual='1.0 GB/s')


def test_twenty_percent_slower_is_a_warning_that_names_the_part_and_the_usual(in_language):
    report = logic.judge(measured(disk_write=700.0, cpu_single=1000.0), [run_row(1)])
    assert report.verdict.status == Status.WARNING
    assert report.verdict.text.startswith(texts.SLOWER_THAN_USUAL.format(
        name=texts.NAMES['cpu_single'], percent=50, usual=logic.speed_text(2000)))
    assert texts.MORE.format(count=1) in report.verdict.text
    row = {r.key: r for r in report.rows}['disk_write']
    assert row.status == Status.WARNING and '30' in row.reason and row.change == pytest.approx(-0.3)


def test_faster_is_never_a_warning(in_language):
    report = logic.judge(measured(cpu_single=3000.0), [run_row(1)])
    row = {r.key: r for r in report.rows}['cpu_single']
    assert report.verdict.status == Status.GOOD and texts.FASTER.format(percent=50) in row.detail


def test_your_usual_is_the_median_of_the_last_five_runs_only():
    earlier = [run_row(i, disk_write=v) for i, v in enumerate([10.0, 10.0, 10.0, 100.0, 200.0, 300.0, 400.0, 500.0])]
    assert logic.usual(earlier, 'disk_write') == 300.0                 # the last five: 100..500
    assert logic.usual([], 'disk_write') is None
    assert logic.usual([run_row(1, disk_write=None)], 'disk_write') is None


def test_floors_warn_even_on_the_first_run(in_language):
    report = logic.judge(measured(disk_write=30.0, ram_copy=500.0))
    rows = {r.key: r for r in report.rows}
    assert rows['disk_write'].status == Status.WARNING and rows['disk_write'].reason == texts.SLOW_FOR_ANY['disk_write']
    assert rows['ram_copy'].status == Status.WARNING and report.verdict.status == Status.WARNING
    assert rows['cpu_single'].status == Status.GOOD                    # the processor has no floor


def test_nothing_measured_is_limited_not_good(in_language):
    found = logic.Measured(skipped={'ram': 'ram_low', 'disk': 'disk_space'})
    report = logic.judge(found)
    assert report.verdict == logic.Verdict(Status.LIMITED, texts.NOTHING_MEASURED)


def test_speeds_in_words():
    assert logic.speed_text(540.4) == '540 MB/s' and logic.speed_text(2400) == '2.4 GB/s'
    assert logic.speed_text(15161) == '15.2 GB/s' and logic.speed_text(150000) == '150 GB/s'


def test_the_all_cores_row_says_how_many_times_one_core(in_language):
    row = {r.key: r for r in logic.judge(measured()).rows}['cpu_multi']
    assert row.detail == texts.TIMES_ONE_CORE.format(times='6.0', cores=8)


# ----- the whole run and the history -----

@pytest.fixture
def speeds_do_not_matter(monkeypatch):
    """The tiny plan writes 2 MB and times it, and a slow or busy disk (a shared GitHub runner) can fall under the
    "slow for any drive" floors. These tests are about saving and comparing, not about how fast this machine is."""
    monkeypatch.setattr(logic, 'DISK_FLOOR', 0.0)
    monkeypatch.setattr(logic, 'RAM_FLOOR', 0.0)


def test_a_slow_real_drive_is_a_plain_warning_not_a_crash(tmp_path, in_language, monkeypatch):
    monkeypatch.setattr(logic, 'DISK_FLOOR', 1e12)                      # whatever this drive does, it is "slow"
    outcome = logic.run(Computer(), logic.TINY, None, History(tmp_path / 'h.db', clock=lambda: 3000.0))
    assert outcome.report.verdict.status == Status.WARNING
    assert outcome.report.verdict.text.startswith(texts.SLOW_FOR_ANY['disk_write'])
    assert outcome.row is not None and temp_files() == []


def test_a_run_is_saved_and_the_next_one_is_compared_with_it(tmp_path, in_language, speeds_do_not_matter):
    history = History(tmp_path / 'h.db', clock=lambda: 3000.0)
    clock = iter([1000.0, 2000.0])
    first = logic.run(Computer(), logic.TINY, None, history, clock=lambda: next(clock))
    assert first.row is not None and first.report.saved == texts.RUN_NUMBER.format(count=1)
    assert first.report.verdict.text == texts.FIRST_RUN_VERDICT
    second = logic.run(Computer(), logic.TINY, None, history, clock=lambda: next(clock))
    assert second.report.saved == texts.RUN_NUMBER.format(count=2) and len(second.earlier) == 1
    assert all(r.change is not None for r in second.report.rows)
    saved = history.benchmarks(0, 3000)
    assert [r.time for r in saved] == [1000, 2000] and saved[0].cores == 2 and saved[0].disk_write > 0


def test_cancel_saves_nothing(tmp_path):
    history = History(tmp_path / 'h.db')

    class Job:
        token = Token()

        def report(self, percent, message):
            if message == texts.STAGES['cpu_multi']:
                self.token.cancelled = True
    with pytest.raises(Cancelled):
        logic.run(Computer(), logic.TINY, Job(), history)
    assert history.benchmarks(0, 2**40) == [] and temp_files() == []


def test_a_history_that_cannot_be_written_never_hides_the_result(tmp_path, in_language):
    blocked = tmp_path / 'file-not-folder'
    blocked.write_text('x')
    outcome = logic.run(Computer(), logic.TINY, None, History(blocked / 'h.db'))
    assert outcome.row is None and outcome.saved_problem and outcome.report.rows
    assert texts.NOT_SAVED.split('{')[0] in outcome.report.saved


def test_old_runs_go_with_the_history_length(tmp_path):
    history = History(tmp_path / 'h.db', clock=lambda: 400 * 86400)
    history.add_benchmark(run_row(10))
    logic.run(Computer(), logic.TINY, None, history, keep_days=365, clock=lambda: 400 * 86400)
    assert [r.time for r in history.benchmarks(0, 2**40)] == [400 * 86400]


def test_the_history_table_is_newest_first_and_marks_what_was_not_measured(in_language):
    runs = [run_row(1_700_000_000 + i * 3600, disk_read=None if i == 0 else 2000.0) for i in range(12)]
    table = logic.table_rows(runs, 10)
    assert len(table) == 10 and table[0][0] > table[-1][0] and table[0][6] == '2.0 GB/s'
    assert logic.table_rows(runs[:1], 10)[0][6] == texts.DASH


def test_a_saved_run_reads_back_with_the_same_words():
    runs = [run_row(1000), run_row(2000, disk_write=500.0)]
    report = logic.last_report(runs)
    assert report.verdict.status == Status.WARNING and report.saved == texts.RUN_NUMBER.format(count=2)
    assert logic.last_report([]) is None


def test_every_text_is_filled_in(in_language):
    report = logic.judge(measured(disk_write=30.0, cpu_single=100.0, disk_cached=True),
                         [run_row(1)], 1700000000, 12.0)
    parts = [report.verdict.text, report.note, report.meta] + [r.value + r.healthy + r.detail + r.reason
                                                              for r in report.rows]
    assert all('{' not in part for part in parts) and report.meta


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data, monkeypatch):
    from core.context import Context
    from core.jobs import JobManager
    from features.benchmark import ui
    monkeypatch.setattr(logic, 'QUICK', logic.TINY)
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.BenchmarkPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=10000)


def test_the_page_starts_empty_and_says_what_the_test_does(make_page, in_language):
    page = make_page(Computer())
    page.show()
    assert page.state.kind == 'empty' and page.header.isHidden() and page.table.isHidden()
    assert texts.EMPTY_SENTENCE in page.state.sentence.text() and page.start_button.isEnabled()


def test_run_shows_verdict_rows_and_the_history_row(qtbot, make_page, in_language):
    page = make_page(Computer())
    page.show()
    page.start_button.click()
    assert page.cancel_button.isVisible() and not page.start_button.isEnabled() and page.state.kind == 'loading'
    qtbot.waitUntil(lambda: page.report is not None and page.start_button.isEnabled(), timeout=10000)
    assert not page.header.isHidden() and page.header.sentence.text() and page.state.isHidden()
    assert set(page.rows) == set(logic.KEYS) and page.cancel_button.isHidden()
    assert page.history.rowCount() == 1 and page.history.isVisible()
    assert temp_files() == []
    page.start_button.click()
    qtbot.waitUntil(lambda: page.history.rowCount() == 2, timeout=10000)
    assert page.rows['disk_write'].strip is not None                    # now there is a usual to sit on
    assert page.report.saved == texts.RUN_NUMBER.format(count=2)


def test_the_page_opens_with_the_newest_saved_run(qtbot, make_page, in_language):
    history = History()
    history.add_benchmark(run_row(1_700_000_000))
    history.add_benchmark(run_row(1_700_100_000, disk_write=300.0))
    page = make_page(Computer())
    page.show()
    qtbot.waitUntil(lambda: page.report is not None, timeout=5000)
    assert page.header.status == Status.WARNING and page.history.rowCount() == 2
    assert page.rows['disk_write'].badge.status == Status.WARNING


def test_cancel_goes_back_and_keeps_nothing(qtbot, make_page, in_language, monkeypatch):
    monkeypatch.setattr(logic, 'QUICK', logic.Plan(cpu_seconds=30, ram_seconds=0.02, ram_bytes=2**21, disk_bytes=2**21,
                                                   block=2**20, cores=2))
    page = make_page(Computer())
    page.show()
    page.start_button.click()
    qtbot.wait(150)
    page.cancel_button.click()
    qtbot.waitUntil(lambda: page.start_button.isEnabled(), timeout=5000)
    assert page.message.text() == texts.CANCELLED_NOTE and page.state.kind == 'empty'
    assert History().benchmarks(0, 2**40) == [] and temp_files() == []


def test_an_unexpected_failure_shows_an_error_with_try_again(qtbot, make_page, in_language, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError('boom')
    monkeypatch.setattr(logic, 'measure', broken)
    page = make_page(Computer())
    page.show()
    page.start_button.click()
    qtbot.waitUntil(lambda: page.state.kind == 'error', timeout=5000)
    assert page.start_button.isEnabled() and page.state.title.text() == texts.ERROR_TITLE
    assert page.state.action is None and page.start_button.isVisible()           # one primary: Run benchmark
