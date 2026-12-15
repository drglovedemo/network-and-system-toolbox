"""The Storage page, built offscreen in both languages: drives listed, a scan of a made-up tree, going deeper and up, the
Limited note, Cancel, and "Show in Explorer" through a fake platform (the real Explorer is never started)."""
from __future__ import annotations

import os
import threading

import pytest

from core.jobs import JobManager
from core.context import Context
from core.platform import NOT_FOUND, DiskInfo, Unavailable
from core.platform.common import BasePlatform
from features.storage import feature, logic, texts, ui
from features.storage.tests.test_storage import logical_sizes, make_tree  # noqa: F401 (an autouse fixture)


def pct(value) -> str:
    """A percentage as the current language writes it: '92%' in English, '92 %' in Spanish (Mexico)."""
    from core import language
    return f'{value}%' if language.current() == language.ENGLISH else f'{value} %'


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


@pytest.fixture
def page(qtbot, isolated_data, tmp_path, in_language):
    drive = DiskInfo('C:', os.path.abspath(tmp_path.anchor or '/'), 500 * 1024 ** 3, 90 * 1024 ** 3, True)
    computer = FakeComputer([drive])
    widget = feature.build(Context(settings=isolated_data, jobs=JobManager(), platform=computer))
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitUntil(lambda: widget.picker.count() == 1, timeout=5000)
    widget.computer = computer
    return widget


def scan_folder(qtbot, page, folder):
    page._set_folder(str(folder))
    page.start()
    qtbot.waitUntil(lambda: page.scan is not None and not page._busy(), timeout=10000)


def names(page):
    return [page.table.item(r, 0).text() for r in range(page.table.rowCount())]


def test_the_page_is_titled_and_lists_the_drives_but_scans_nothing_by_itself(page):
    assert feature.title() == texts.TITLE and feature.ID == 'storage'
    assert page.picker.itemText(0).startswith('C:') and page.scan_button.isEnabled()
    assert page.scan is None and page.table.rowCount() == 0 and not page.verdict.isVisible()
    assert page.hint.isVisible()
    assert not page.up_button.isEnabled() and not page.open_button.isEnabled()


def test_a_scan_fills_the_table_biggest_first_with_the_verdict_and_numbers(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    assert names(page) == ['media', 'docs', 'top.bin', 'empty']
    assert [page.table.item(0, c).text() for c in (1, 2, 3, 4)][1:] == [logic.format_bytes(5000), pct(82), '1']
    assert page.table.item(0, 1).text() == texts.FOLDER_TYPE and page.table.item(2, 1).text() == texts.FILE_TYPE
    assert page.verdict.isVisible() and 'media' in page.verdict.text()
    assert not page.limited.isVisible()                          # everything could be read
    assert page.details.text() and str(tmp_path / 'r') in page.where.text()
    assert not page.up_button.isEnabled()                        # already at the top of what was scanned


def test_double_click_goes_deeper_and_up_comes_back_with_the_folder_still_selected(qtbot, page, tmp_path):
    scan_folder(qtbot, page, make_tree(tmp_path / 'r'))
    page.table.itemActivated.emit(page.table.item(1, 0))        # docs
    assert names(page) == ['notes', 'a.txt'] and page.up_button.isEnabled()
    assert 'docs' in page.verdict.text() or 'notes' in page.verdict.text()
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
    assert page.limited.isVisible() and page.note.isVisible() and '1' in page.note.text()
    assert not page.problem.isVisible()                          # "could not read" is a note, not an error


def test_cancel_stops_the_scan_and_keeps_nothing(qtbot, page, tmp_path, monkeypatch):
    started = threading.Event()

    def slow(path, token, report=None, **kwargs):
        started.set()
        while True:
            token.check()                                       # raises Cancelled once Cancel is pressed
            threading.Event().wait(0.01)
    monkeypatch.setattr(ui.logic, 'scan', slow)
    page._set_folder(str(tmp_path))
    page.start()
    qtbot.waitUntil(started.is_set, timeout=5000)
    assert page.cancel_button.isVisible() and not page.scan_button.isEnabled() and not page.picker.isEnabled()
    page.cancel()
    qtbot.waitUntil(lambda: not page._busy() and page.scan_button.isEnabled(), timeout=5000)
    assert page.scan is None and page.problem.text() == texts.CANCELLED_NOTE and not page.cancel_button.isVisible()


def test_a_folder_that_cannot_be_opened_shows_a_plain_message(qtbot, page, tmp_path):
    page._set_folder(str(tmp_path / 'gone'))
    page.start()
    qtbot.waitUntil(lambda: page.problem.isVisible() and not page._busy(), timeout=5000)
    assert 'gone' in page.problem.text() and page.scan is None and page.scan_button.isEnabled()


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
