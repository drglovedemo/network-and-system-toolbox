"""Disk health's page, built offscreen in English and Spanish (Mexico) with a made-up computer."""
from __future__ import annotations

import pytest

from core.platform import DRIVE_SSD, NOT_SUPPORTED, DriveHealth, Unavailable
from core.verdict import Status
from features.disk_health import feature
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
    assert page.job is None and page.verdict.isHidden()


def test_the_page_builds_and_shows_each_drive_in_both_languages(qtbot, make_page, in_language):
    sick = DriveHealth('PhysicalDrive2', 'Sample SATA SSD', 'S9', DRIVE_SSD, volumes=('E:',), reallocated=14)
    page = make_page(Computer([NVME, SATA_FLAG_ONLY, sick]))
    page.show()
    finished(qtbot, page)
    assert page.snapshot is not None and page.snapshot.verdict.status == Status.WARNING
    assert not page.verdict.isHidden() and page.progress.isHidden()
    assert page.verdict.text() == page.snapshot.verdict.text and page.note.text()
    shown = [w.text() for w in page._row_widgets if hasattr(w, 'text')]
    expected = 'Drive E: has 14 reallocated sectors' if in_language == 'en' else 'Unidad E: tiene 14 sectores reasignados'
    assert any(expected in text for text in shown)
    first = page.job
    page.hide()
    page.show()
    assert page.job is first                                  # showing it again does not read again


def test_check_again_reads_again_and_replaces_the_blocks(qtbot, make_page):
    system = Computer([NVME, SATA_FLAG_ONLY])
    page = make_page(system)
    page.show()
    finished(qtbot, page)
    before = len(page._row_widgets)
    system.drives = [NVME]
    page.check_button.click()
    finished(qtbot, page)
    assert len(page.snapshot.drives) == 1 and len(page._row_widgets) < before


def test_no_drives_shows_limited(qtbot, make_page):
    page = make_page(Computer(Unavailable(NOT_SUPPORTED)))
    page.show()
    finished(qtbot, page)
    assert page.snapshot.verdict.status == Status.LIMITED and page._row_widgets == []


def test_a_failed_read_is_a_plain_message(qtbot, make_page):
    class Broken(Computer):
        def drive_health(self):
            raise RuntimeError('broken')
    page = make_page(Broken([]))
    page.show()
    qtbot.waitUntil(lambda: not page.problem.isHidden(), timeout=5000)
    assert page.check_button.isEnabled()
