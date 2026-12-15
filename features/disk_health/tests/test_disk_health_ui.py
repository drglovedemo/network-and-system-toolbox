"""Disk health's page, built offscreen in English and Spanish (Mexico) with a made-up computer."""
from __future__ import annotations

import pytest

from core.platform import DRIVE_SSD, NOT_SUPPORTED, DriveHealth, Unavailable
from core.verdict import Status
from core.widgets import split_verdict
from features.disk_health import feature, logic, texts
from features.disk_health.tests.test_disk_health import NVME, SATA_FLAG_ONLY, Computer


@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.disk_health import ui
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.DiskHealthPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finished(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.check_button.isEnabled(),
                    timeout=5000)


def test_the_feature_spec():
    assert feature.ID == 'disk_health' and feature.title() == 'Disk health'


def test_nothing_is_read_until_the_page_is_shown(qtbot, make_page):
    page = make_page(Computer([NVME]))
    assert page.job is None and page.header.isHidden() and page.state.isHidden()


def strips(block):
    from core.widgets import RangeStrip
    return block.table.findChildren(RangeStrip)


def test_the_page_builds_and_shows_each_drive_in_both_languages(qtbot, make_page, in_language):
    sick = DriveHealth('PhysicalDrive2', 'Sample SATA SSD', 'S9', DRIVE_SSD, volumes=('E:',), reallocated=14)
    page = make_page(Computer([NVME, SATA_FLAG_ONLY, sick]))
    page.show()
    finished(qtbot, page)
    assert page.snapshot is not None and page.snapshot.verdict.status == Status.WARNING
    assert not page.header.isHidden() and page.state.isHidden() and page.busy.isHidden()
    headline, rest = split_verdict(page.snapshot.verdict.text)
    assert page.header.sentence.text() == headline and page.header.summary.text() == rest
    assert page.header.meta.text()
    assert [b.name.text() for b in page.blocks] == [d.name for d in page.snapshot.drives]
    nvme, sata, ssd = page.blocks
    assert len(strips(nvme)) == 3                             # temperature, lifespan used, spare: each has a scale
    assert strips(sata) == [] and not sata.limited.isHidden() and nvme.limited.isHidden()
    shown = [w.text() for w in ssd.table.findChildren(type(ssd.name))]
    expected = 'Drive E: has 14 reallocated sectors' if in_language == 'en' else 'Unidad E: tiene 14 sectores reasignados'
    assert any(expected in text for text in shown) and texts.CHECKS['sectors'] in shown
    first = page.job
    page.hide()
    page.show()
    assert page.job is first                                  # showing it again does not read again


def test_the_first_check_shows_the_loading_state_then_the_result(qtbot, make_page):
    page = make_page(Computer([NVME]))
    page.show()
    assert page.state.kind == 'loading' and not page.state.isHidden() and page.header.isHidden()
    finished(qtbot, page)
    assert page.state.isHidden() and not page.header.isHidden()


def test_check_again_reads_again_and_replaces_the_blocks(qtbot, make_page):
    system = Computer([NVME, SATA_FLAG_ONLY])
    page = make_page(system)
    page.show()
    finished(qtbot, page)
    assert len(page.blocks) == 2
    system.drives = [NVME]
    page.check_button.click()
    assert page.state.isHidden() and not page.busy.isHidden()     # the old result stays while it reads again
    finished(qtbot, page)
    assert len(page.snapshot.drives) == 1 and len(page.blocks) == 1


def test_no_drives_shows_limited(qtbot, make_page):
    page = make_page(Computer(Unavailable(NOT_SUPPORTED)))
    page.show()
    finished(qtbot, page)
    assert page.snapshot.verdict.status == Status.LIMITED and page.blocks == []
    assert page.header.status == Status.LIMITED


def test_a_failed_read_is_the_error_state_with_try_again(qtbot, make_page, in_language):
    class Broken(Computer):
        def drive_health(self):
            raise RuntimeError('broken')
    page = make_page(Broken([]))
    page.show()
    qtbot.waitUntil(lambda: page.failed and page.try_button.isEnabled(), timeout=5000)
    assert page.state.kind == 'error' and page.state.title.text() == texts.FAILED_TITLE
    assert 'broken' in page.state.sentence.text() and page.state.action is page.try_button
    assert page.try_button.text().strip() == texts.TRY_AGAIN and page.header.isHidden()


def test_a_narrow_window_drops_columns_instead_of_squeezing_them(qtbot, make_page):
    page = make_page(Computer([NVME]))
    page.show_snapshot(logic.read(Computer([NVME]), now=1_800_000_000))
    table = page.blocks[0].table
    table.fit(1000)
    assert not table.heads[3].isHidden() and not strips(page.blocks[0])[0].isHidden()
    table.fit(700)
    assert table.heads[3].isHidden() and not strips(page.blocks[0])[0].isHidden()
    table.fit(450)
    assert not table.heads[3].isHidden() and strips(page.blocks[0])[0].isHidden()


def test_after_a_light_dark_switch_the_page_looks_exactly_like_a_fresh_build(qtbot, make_page, qapp):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    appearance.manager().start(qapp, None)
    sick = DriveHealth('PhysicalDrive2', 'Sample SATA SSD', 'S9', DRIVE_SSD, volumes=('E:',), reallocated=14,
                       temperature=64.0)
    snapshot = logic.read(Computer([NVME, SATA_FLAG_ONLY, sick]), now=1_800_000_000)

    def build():
        page = make_page(Computer([]))
        page._loaded = True                                   # no real reading: the made-up snapshot only
        page.resize(1000, 900)
        page.show_snapshot(snapshot)
        QApplication.processEvents()
        return page

    def grab(page):
        QApplication.processEvents()
        return page.grab().toImage()

    try:
        light = build()
        first = grab(light)
        appearance.manager().set_choice('dark')
        fresh = build()
        assert grab(light) == grab(fresh), 'a colour stayed light after switching to dark'
        assert grab(light) != first
        appearance.manager().set_choice('light')
        assert grab(light) == first
    finally:
        appearance.manager().set_choice('light')
        appearance.manager().settings = None


def test_any_window_width_settles_without_a_resize_loop(qtbot, make_page):
    from PySide6.QtWidgets import QApplication
    sick = DriveHealth('PhysicalDrive2', 'Sample SATA SSD', 'S9', DRIVE_SSD, volumes=('E:',), reallocated=14)
    page = make_page(Computer([]))
    page._loaded = True
    page.show_snapshot(logic.read(Computer([NVME, SATA_FLAG_ONLY, sick]), now=1_800_000_000))
    page.show()
    for width in range(420, 1200, 17):
        page.resize(width, 600)
        QApplication.processEvents()
    assert all(block.table.width() <= page.width() for block in page.blocks)
