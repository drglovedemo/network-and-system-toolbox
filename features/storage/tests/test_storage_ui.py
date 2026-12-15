"""The Storage page, built offscreen in both languages: drives listed, the empty / loading / result / error states, a
scan of a made-up tree, going deeper and up, the drive row with its range strip, the Limited note, Cancel, "Show in
Explorer" through a fake platform (the real Explorer is never started), and a light -> dark switch that must look
exactly like a fresh dark build (no cached colour)."""
from __future__ import annotations

import os
import threading

import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from core import appearance
from core.context import Context
from core.jobs import JobManager
from core.platform import NOT_FOUND, DiskInfo, Unavailable
from core.platform.common import BasePlatform
from core.verdict import Status
from features.storage import feature, logic, texts, ui
from features.storage.tests.test_storage import logical_sizes, make_tree  # noqa: F401 (an autouse fixture)


def pct(value) -> str:
    """A percentage as the current language writes it: '92%' in English, '92 %' in Spanish (Mexico)."""
    from core import language
    return f'{value}%' if language.current() == language.ENGLISH else f'{value} %'

GB = 1024 ** 3


class FakeComputer(BasePlatform):
    name = 'windows'

    def __init__(self, disks, **kwargs):
        super().__init__(ps=object(), **kwargs)
        self._disks = disks
        self.shown = []
        self.answer = None

    def disks(self):
        return self._disks

    def reveal(self, path):
        self.shown.append(path)
        return self.answer


def build(qtbot, settings, disks):
    computer = FakeComputer(disks)
    widget = feature.build(Context(settings=settings, jobs=JobManager(), platform=computer))
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitUntil(lambda: widget.picker.count() == len(disks), timeout=5000)
    widget.computer = computer
    return widget


@pytest.fixture
def page(qtbot, isolated_data, tmp_path, in_language):
    drive = DiskInfo('C:', os.path.abspath(tmp_path.anchor or '/'), 500 * GB, 90 * GB, True)
    return build(qtbot, isolated_data, [drive])


def scan_folder(qtbot, page, folder):
    page._set_folder(str(folder))
    page.start()
    qtbot.waitUntil(lambda: page.scan is not None and not page._busy(), timeout=10000)


def names(page):
    return [page.table.item(r, 0).text() for r in range(page.table.rowCount())]


def visible_primaries(page):
    return [b for b in (page.scan_button, page.empty_scan) if b.isVisible()]


def test_the_page_is_titled_and_lists_the_drives_but_scans_nothing_by_itself(page):
    assert feature.title() == texts.TITLE and feature.ID == 'storage'
    assert page.picker.itemText(0).startswith('C:')
    assert page.scan is None and page.table.rowCount() == 0 and not page.result.isVisible()
    assert not page.up_button.isEnabled() and not page.open_button.isEnabled()


def test_the_empty_state_has_its_own_primary_then_a_scan_shows_the_result(qtbot, page, tmp_path):
    assert page.empty_block.isVisible() and page.empty_title.text() == texts.EMPTY_TITLE
    assert visible_primaries(page) == [page.empty_scan] and page.empty_scan.isEnabled()
    assert page.empty_scan.text().strip() == texts.SCAN_PLACE.format(place='C:')
    page._set_folder(str(make_tree(tmp_path / 'r')))
    assert page.empty_scan.text().strip() == texts.SCAN_FOLDER          # follows the picker
    page.empty_scan.click()
    qtbot.waitUntil(lambda: page.scan is not None and not page._busy(), timeout=10000)
    assert not page.empty_block.isVisible() and page.result.isVisible() and page.table.isVisible()
    assert visible_primaries(page) == [page.scan_button] and page.scan_button.text().strip() == texts.SCAN


def test_a_scan_fills_the_table_biggest_first_with_the_verdict_and_numbers(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    assert names(page) == ['media', 'docs', 'top.bin', 'empty']
    assert [page.table.item(0, c).text() for c in (1, 2, 3, 4)][1:] == [logic.format_bytes(5000), pct(82), '1']
    assert page.table.item(0, 1).text() == texts.FOLDER_TYPE and page.table.item(2, 1).text() == texts.FILE_TYPE
    assert page.header.isVisible() and page.header.status == Status.GOOD
    assert 'r' in page.header.sentence.text() and 'media' in page.header.summary.text()     # first / second sentence
    assert page.header.meta.text()                                # the numbers under the verdict
    assert not page.report.isVisible()                            # a folder, not a whole drive: no drive row
    assert not page.limited.isVisible()                           # everything could be read
    assert page.path.full_text() == str(tmp_path / 'r')
    assert not page.up_button.isEnabled()                         # already at the top of what was scanned


def test_a_whole_drive_shows_its_row_against_the_healthy_range(qtbot, isolated_data, tmp_path, in_language):
    folder = make_tree(tmp_path / 'Example Drive')
    drive = DiskInfo('C:', str(folder), 100 * GB, 8 * GB, True)                  # 92 % full: a warning
    page = build(qtbot, isolated_data, [drive])
    page.start()
    qtbot.waitUntil(lambda: page.scan is not None and not page._busy(), timeout=10000)
    assert page.header.status == Status.WARNING and '92' in page.header.sentence.text()
    assert page.report.isVisible() and page.report.badge.status == Status.WARNING
    assert page.report.strip.value == 92 and page.report.strip.status == Status.WARNING
    assert page.report.strip.band_high == logic.WARNING_FULL and page.report.strip.band_low == 0
    assert page.report.check.text() == texts.DRIVE_CHECK.format(drive='C:')
    assert page.report.reason.isVisible() and page.report.reason.text() == texts.DRIVE_REASON
    page.table.itemActivated.emit(page.table.item(1, 0))           # one level deeper: no longer the drive's top
    assert not page.report.isVisible()
    page.go_up()
    assert page.report.isVisible()


def test_double_click_goes_deeper_and_up_comes_back_with_the_folder_still_selected(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    page.table.itemActivated.emit(page.table.item(1, 0))        # docs
    assert names(page) == ['notes', 'a.txt'] and page.up_button.isEnabled()
    assert 'docs' in page.header.sentence.text() and 'notes' in page.header.summary.text()
    page.table.selectRow(0)
    assert page.open_button.isEnabled()
    page.open_selected()
    assert names(page) == ['b.txt', 'c.txt'] and not page.open_button.isEnabled()      # files cannot be opened
    page.go_up()
    page.go_up()
    assert names(page) == ['media', 'docs', 'top.bin', 'empty'] and not page.up_button.isEnabled()
    page.go_up()                                                # nothing above the scanned place: nothing happens
    assert names(page)[0] == 'media'


def test_an_empty_folder_cannot_be_opened(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    page.table.itemActivated.emit(page.table.item(3, 0))        # empty
    assert names(page)[0] == 'media'


def test_show_in_explorer_goes_through_the_platform_for_the_selection_or_the_folder(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    assert texts.MANAGERS['windows'] in page.reveal_button.text()
    page.table.selectRow(2)                                     # top.bin
    page.reveal_selected()
    assert page.computer.shown == [os.path.join(str(tmp_path / 'r'), 'top.bin')]
    page.table.clearSelection()
    page.reveal_selected()
    assert page.computer.shown[-1] == str(tmp_path / 'r') and not page.problem.isVisible()


def test_a_reveal_that_fails_says_why_in_plain_words(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    page.computer.answer = Unavailable(NOT_FOUND)
    page.reveal_selected()
    assert page.problem.isVisible() and texts.REVEAL_REASONS['not_found'] in page.problem.text()
    assert page.header.status == Status.GOOD                    # a failed reveal is a line, not an error state


def test_the_limited_note_shows_when_a_folder_could_not_be_read(qtbot, page, tmp_path, monkeypatch):
    real = logic.scan

    def refusing(path, token, report=None, **kwargs):
        def scandir(where):
            if where.endswith('notes'):
                raise PermissionError(13, 'no')
            return os.scandir(where)
        return real(path, token, report, scandir=scandir)
    monkeypatch.setattr(ui.logic, 'scan', refusing)
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    assert page.limited.isVisible() and '1' in page.limited.message.text()
    assert not page.problem.isVisible() and page.header.status == Status.GOOD     # a note, not an error


def slow_scan(started):
    def slow(path, token, report=None, **kwargs):
        started.set()
        while True:
            token.check()                                       # raises Cancelled once Cancel is pressed
            threading.Event().wait(0.01)
    return slow


def test_cancel_stops_the_scan_and_keeps_nothing(qtbot, page, tmp_path, monkeypatch):
    started = threading.Event()
    monkeypatch.setattr(ui.logic, 'scan', slow_scan(started))
    page._set_folder(str(tmp_path))
    page.start()
    qtbot.waitUntil(started.is_set, timeout=5000)
    assert page.loading.isVisible() and page.cancel_button.isVisible() and page.progress.isVisible()
    assert not page.empty_block.isVisible() and not page.result.isVisible()      # the first scan: nothing below
    assert not page.scan_button.isEnabled() and not page.picker.isEnabled()
    page.cancel()
    qtbot.waitUntil(lambda: not page._busy() and not page.loading.isVisible(), timeout=5000)
    assert page.scan is None and page.notice.text() == texts.CANCELLED_NOTE and page.notice.isVisible()
    assert page.empty_block.isVisible() and page.empty_scan.isEnabled()          # back to the empty page
    assert page.header.status != Status.CRITICAL                                 # cancelled is not an error


def test_a_rescan_keeps_the_old_result_under_the_loading_block(qtbot, page, tmp_path, monkeypatch):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    started = threading.Event()
    monkeypatch.setattr(ui.logic, 'scan', slow_scan(started))
    page.start()
    qtbot.waitUntil(started.is_set, timeout=5000)
    assert page.loading.isVisible() and page.result.isVisible() and names(page)[0] == 'media'
    page.cancel()
    qtbot.waitUntil(lambda: not page._busy() and not page.loading.isVisible(), timeout=5000)
    assert names(page)[0] == 'media' and page.notice.isVisible() and page.result.isVisible()


def test_a_folder_that_cannot_be_opened_shows_the_error_state_with_try_again(qtbot, page, tmp_path):
    page._set_folder(str(tmp_path / 'gone'))
    page.start()
    qtbot.waitUntil(lambda: bool(page.error) and not page._busy(), timeout=5000)
    assert page.error_state.kind == 'error' and page.error_state.isVisible() and not page.header.isVisible()
    assert page.error_state.title.text() == texts.FAILED_TITLE and 'gone' in page.error_state.sentence.text()
    assert not page.body.isVisible() and not page.empty_block.isVisible() and page.scan is None
    assert visible_primaries(page) == [page.scan_button] and page.scan_button.isEnabled()
    assert page.scan_button.text().strip() == texts.TRY_AGAIN
    page._set_folder(str(make_tree(tmp_path / 'r')))
    page.scan_button.click()
    qtbot.waitUntil(lambda: page.scan is not None and not page._busy(), timeout=10000)
    assert page.scan_button.text().strip() == texts.SCAN and page.header.status == Status.GOOD
    assert page.body.isVisible()


def test_the_last_chosen_folder_is_remembered_and_nothing_else_is_saved(qtbot, page, tmp_path, monkeypatch):
    chosen = tmp_path / 'chosen'
    chosen.mkdir()
    monkeypatch.setattr(page, '_pick_folder', lambda start: str(chosen))
    page.choose_folder()
    assert page.picker.currentData() == os.path.normpath(chosen) and page.ctx.settings.get(ui.SETTING) == str(chosen)
    page._set_folder(str(tmp_path))                             # a second choice replaces the first, never piles up
    assert page.picker.count() == 2
    again = feature.build(page.ctx)
    qtbot.addWidget(again)
    again.show()
    qtbot.waitUntil(lambda: again.picker.count() == 2, timeout=5000)
    assert again.picker.currentData() == str(chosen) and again.scan is None


def test_the_page_offers_nothing_that_changes_files(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    words = ' '.join(b.text() for b in page.findChildren(QPushButton)).lower()
    assert words and not any(verb in words for verb in ('delete', 'remove', 'rename', 'move', 'borrar', 'eliminar',
                                                         'mover', 'renombrar'))
    assert not any(hasattr(ui.StoragePage, name) for name in ('delete_selected', 'remove_selected', 'rename_selected'))


# ---------- light / dark: no cached colour ----------

def made_up_scan():
    """A fixed scan of a made-up 92 % full drive (sizes invented), with one folder left out (Limited)."""
    top = logic.Node('X:\\', None)
    for name, size, items in (('Game Library', 180 * GB, 2400), ('Example Photos', 64 * GB, 9100),
                              ('Projects', 12 * GB, 830)):
        child = logic.Node(name, top)
        child.size, child.items = size, items
        child.files = [(size, 'data.bin')]
        top.folders.append(child)
    top.files = [(2 * GB, 'notes.iso')]
    top.size = sum(c.size for c in top.folders) + 2 * GB
    top.items = sum(c.items + 1 for c in top.folders) + 1
    return logic.Scan(top, 12000, 1, 0, 0, False, 1.0), DiskInfo('X:', 'X:\\', 476 * GB, 38 * GB, True)


def built_with_data(qtbot, settings):
    scan, disk = made_up_scan()
    page = ui.StoragePage(Context(settings=settings, jobs=JobManager(), platform=FakeComputer([disk])))
    qtbot.addWidget(page)
    page._loaded = True                                         # no background job: the drive is listed here
    page._drives_listed([disk])
    page.scan, page.disk = scan, disk
    page.show_node(scan.root)
    page._refresh()
    page.resize(1052, 800)
    return page


def grab(page):
    QApplication.processEvents()
    return page.grab().toImage()


def switch(mode: str):
    appearance.manager().set_choice(mode)
    QApplication.processEvents()


def test_a_switch_to_dark_looks_exactly_like_a_fresh_dark_page(qapp, qtbot, isolated_data):
    appearance.manager().start(qapp, None)                      # fonts, app style and style sheet, as main.py does
    try:
        light = built_with_data(qtbot, isolated_data)
        assert not light.report.isHidden() and light.report.strip.status == Status.WARNING
        first = grab(light)
        switch('dark')
        fresh = built_with_data(qtbot, isolated_data)
        assert grab(light) == grab(fresh), 'the Storage page kept a light colour after switching to dark'
        assert grab(light) != first
    finally:
        switch('light')
        appearance.manager().settings = None
