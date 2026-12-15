"""Overview: the verdict rules, the numbers in words, sampling with fake OS answers, and the page."""
from __future__ import annotations

import pytest

from conftest import part
from core.platform import GpuInfo, Unavailable
from core.platform.windows import WindowsPlatform
from core.verdict import Status
from features.overview import logic


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


def make_sampler(fake_ps, gpus=None):
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={'SystemDrive': 'C:', 'SystemRoot': 'X:\\'})
    if gpus is not None:
        system.gpus = lambda: gpus
    clock = Clock()
    return logic.Sampler(system, clock=clock, settle=0), clock


def rows(snapshot):
    return {row.key: row for row in snapshot.rows}


# ----- rules -----

@pytest.mark.parametrize('percent, status', [(50, Status.GOOD), (85, Status.WARNING), (94.9, Status.WARNING),
                                             (95, Status.CRITICAL)])
def test_memory_rule(percent, status):
    assert logic.memory_verdict(percent).status == status


@pytest.mark.parametrize('free, status', [(50, Status.GOOD), (10, Status.GOOD), (9.9, Status.WARNING),
                                          (4.99, Status.CRITICAL)])
def test_drive_rule(free, status):
    assert logic.drive_verdict('C:', free).status == status


def test_drive_percent_is_rounded_down():
    assert '(4 % free)' in logic.drive_verdict('C:', 4.99).text


@pytest.mark.parametrize('degrees, status', [(None, Status.GOOD), (70, Status.GOOD), (83, Status.WARNING),
                                             (90, Status.CRITICAL)])
def test_gpu_temperature_rule(degrees, status):
    assert logic.gpu_verdict(degrees).status == status


def test_cpu_busy_only_after_a_sustained_stretch():
    assert logic.cpu_verdict([100] * (logic.CPU_WINDOW - 1)).status == Status.GOOD     # a short spike is normal
    assert logic.cpu_verdict([95] * logic.CPU_WINDOW).status == Status.WARNING
    assert logic.cpu_verdict([95] * 5 + [50] * 5).status == Status.GOOD


def test_no_network_is_a_warning():
    assert logic.network_verdict(False).status == Status.WARNING
    assert logic.network_verdict(True).status == Status.GOOD


# ----- numbers in words -----

@pytest.mark.parametrize('count, base, text', [(512, 1024, '512 B'), (1536, 1024, '2 KB'),
                                               (14.1 * 2**30, 1024, '14.1 GB'), (1.9 * 2**40, 1024, '1.9 TB'),
                                               (500e9, 1000, '500.0 GB')])
def test_format_bytes(count, base, text):
    assert logic.format_bytes(count, base) == text


@pytest.mark.parametrize('bits, text', [(0, '0 kbit/s'), (564_000, '564 kbit/s'), (2_340_000, '2.3 Mbit/s'),
                                        (21_000_000, '21 Mbit/s'), (1_200_000_000, '1.20 Gbit/s'), (-5, '0 kbit/s')])
def test_format_rate(bits, text):
    assert logic.format_rate(bits) == text


# ----- sampling with fake OS answers -----

def test_everything_normal(fake_ps):
    sampler, clock = make_sampler(fake_ps, [GpuInfo('RTX', 10, 45, 2**30, 10 * 2**30)])
    clock.now += 1
    snapshot = sampler.sample()
    found = rows(snapshot)
    assert snapshot.verdict.status == Status.GOOD
    assert set(found) == {'cpu', 'cpu_temperature', 'memory', 'gpu:0', 'disk:C:\\', 'network'}
    assert found['cpu_temperature'].verdict.status == Status.LIMITED        # needs admin: a badge, not a problem
    assert 'administrator' in found['cpu_temperature'].verdict.text
    assert found['memory'].value == '8.0 GB of 16.0 GB in use (50 %)'
    assert found['disk:C:\\'].name == 'Drive C:'
    assert 'RTX' in found['gpu:0'].value and '45 °C' in found['gpu:0'].value


def test_network_speed_from_two_readings(fake_ps):
    sampler, clock = make_sampler(fake_ps)
    fake_ps.counters['Ethernet'] = (1000 + 125_000, 2000 + 2_500_000)       # in 1 s: 1 Mbit up, 20 Mbit down
    clock.now += 1
    value = rows(sampler.sample())['network'].value
    assert value == '↓ 20 Mbit/s download · ↑ 1.0 Mbit/s upload right now'


def test_full_drive_and_memory_make_the_verdict(fake_ps):
    fake_ps.available = int(0.03 * fake_ps.total)                           # 97 % in use: critical
    fake_ps.usage['C:\\'] = (100 * 2**30, 8 * 2**30)                        # 8 % free: warning
    sampler, clock = make_sampler(fake_ps, Unavailable('no_nvidia_smi'))
    snapshot = sampler.sample()
    assert snapshot.verdict.status == Status.CRITICAL
    assert snapshot.verdict.text.startswith('Memory is almost full (97 % in use).')
    assert snapshot.verdict.text.endswith('1 more thing needs a look.')
    assert rows(snapshot)['gpu'].verdict.status == Status.LIMITED


def test_a_part_that_fails_is_limited_and_the_rest_still_shows(fake_ps):
    sampler, clock = make_sampler(fake_ps)

    def broken():
        raise OSError('device gone')
    sampler.system.disks = broken
    snapshot = sampler.sample()
    found = rows(snapshot)
    assert found['disk'].verdict.status == Status.LIMITED
    assert found['memory'].verdict.status == Status.GOOD


def test_slow_parts_are_read_less_often(fake_ps):
    calls = {'gpu': 0}

    def gpus():
        calls['gpu'] += 1
        return Unavailable('gpu_no_answer')
    sampler, clock = make_sampler(fake_ps)
    sampler.system.gpus = gpus
    for _ in range(4):
        sampler.sample()
        clock.now += 1
    assert calls['gpu'] == 2                                                 # every 2 s, not every second


def test_drive_plugged_in_appears_at_the_next_drive_reading(fake_ps):
    sampler, clock = make_sampler(fake_ps)
    assert 'disk:D:\\' not in rows(sampler.sample())
    fake_ps.parts.append(part('D:\\', opts='rw,removable'))
    fake_ps.usage['D:\\'] = (64 * 2**30, 60 * 2**30)
    clock.now += logic.DISKS_EVERY
    assert 'disk:D:\\' in rows(sampler.sample())


def test_spanish_rows(fake_ps):
    from core import language
    language.use(language.SPANISH)
    sampler, clock = make_sampler(fake_ps)
    found = rows(sampler.sample())
    assert found['memory'].name == 'Memoria (RAM)'
    assert found['disk:C:\\'].name == 'Unidad C:'
    assert found['cpu_temperature'].verdict.text.startswith('Necesita permisos de administrador')


# ----- the page -----

def test_page_shows_a_snapshot_and_rebuilds_when_drives_change(qtbot, fake_ps):
    from core.context import Context
    from core.jobs import JobManager
    from features.overview.ui import OverviewPage
    sampler, clock = make_sampler(fake_ps)
    page = OverviewPage(Context(None, JobManager(), sampler.system))
    qtbot.addWidget(page)
    assert page.state.kind == 'loading' and page.header.isHidden()            # the loading state until a reading
    page.apply(sampler.sample(), now=0)
    assert page.state.isHidden()
    assert page.header.sentence.text() == 'Everything looks normal.' and page.header.status == Status.GOOD
    assert page.rows['cpu_temperature'].badge.status == Status.LIMITED
    assert page.rows['cpu_temperature'].why is not None
    assert page.rows['memory'].why is None
    assert page.rows['memory'].strip is not None and page.rows['cpu_temperature'].strip is None
    assert not page.limited.isHidden() and '2 checks cannot see' in page.limited.message.text()
    fake_ps.parts.append(part('D:\\', opts='rw,removable'))
    fake_ps.usage['D:\\'] = (64 * 2**30, 1 * 2**30)
    clock.now += logic.DISKS_EVERY
    page.apply(sampler.sample(), now=0)
    assert page.rows['disk:D:\\'].badge.status == Status.CRITICAL
    assert page.header.status == Status.CRITICAL
    assert page.header.sentence.text() == 'Drive D: is almost full (1 % free).'      # the first sentence only
    assert page.header.summary.text().startswith('Free up space soon')
    page.show_problem('Boom.')
    assert not page.problem.isHidden() and 'Boom.' in page.problem.text()


def test_a_problem_before_any_reading_is_the_page_verdict(qtbot, fake_ps):
    from core.context import Context
    from core.jobs import JobManager
    from features.overview.ui import OverviewPage
    page = OverviewPage(Context(None, JobManager(), None))
    qtbot.addWidget(page)
    page.show_problem('Boom.')
    assert page.state.kind == 'error' and 'Boom.' in page.state.sentence.text()


def test_rows_carry_their_healthy_range_from_the_thresholds(fake_ps):
    sampler, clock = make_sampler(fake_ps)
    found = rows(sampler.sample())
    memory, drive = found['memory'], found['disk:C:\\']
    assert memory.healthy == f'under {logic.MEMORY_HIGH} % in use'
    assert (memory.scale.band_low, memory.scale.band_high) == (0, logic.MEMORY_HIGH) and memory.scale.value == 50
    assert (drive.scale.band_low, drive.scale.band_high) == (logic.DRIVE_LOW, 100)    # higher is better
    assert found['network'].scale is None and found['cpu_temperature'].scale is None


def test_the_page_follows_a_mode_switch_like_a_fresh_build(qtbot, fake_ps):
    """Nothing on the page keeps a colour: built light then switched to dark, it looks exactly like a fresh dark one."""
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.context import Context
    from core.jobs import JobManager
    from features.overview.ui import OverviewPage
    appearance.manager().start(QApplication.instance(), None)
    sampler, clock = make_sampler(fake_ps)
    snapshot = sampler.sample()

    def build():
        page = OverviewPage(Context(None, JobManager(), sampler.system))
        qtbot.addWidget(page)
        page.apply(snapshot, now=0)
        page.resize(1000, 700)
        return page

    def grab(page):
        QApplication.processEvents()
        page.grab()                         # the first paint settles the wrapped rows' heights (and the scroll bar)
        QApplication.processEvents()
        return page.grab().toImage()
    try:
        appearance.manager().set_choice('light')
        first = build()
        light = grab(first)
        appearance.manager().set_choice('dark')
        assert grab(first) == grab(build()) and grab(first) != light
    finally:
        appearance.manager().set_choice('light')


def test_page_samples_live_on_a_background_thread(qtbot, fake_ps):
    from core.context import Context
    from core.jobs import JobManager
    from features.overview.ui import OverviewPage
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={'SystemRoot': 'X:\\'})
    page = OverviewPage(Context(None, JobManager(), system))
    qtbot.addWidget(page)
    page.show()
    try:
        qtbot.waitUntil(lambda: 'memory' in page.rows, timeout=5000)
    finally:
        page.stop()
    assert page.ticker.running is False


def test_the_page_survives_every_width_from_420_to_1200_px(qtbot, fake_ps):
    """The report table changes its columns with its width; that must never start an endless resize loop."""
    from PySide6.QtWidgets import QApplication
    from core.context import Context
    from core.jobs import JobManager
    from features.overview.ui import OverviewPage
    sampler, clock = make_sampler(fake_ps)
    page = OverviewPage(Context(None, JobManager(), sampler.system))
    qtbot.addWidget(page)
    page.apply(sampler.sample(), now=0)
    page.show()
    for width in range(420, 1201, 20):
        page.resize(width, 600)
        QApplication.processEvents()
    page.stop()
    assert page.table.isVisible()
