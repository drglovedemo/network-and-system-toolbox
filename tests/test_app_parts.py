"""Direct tests of app-shell parts that tests/test_app.py only reaches through the whole window: the registry's
discovery rules, the error page, closing the window, and the theme (colours, style sheet, the drawn .ico)."""
from __future__ import annotations

import struct

from PySide6.QtWidgets import QLabel, QPlainTextEdit, QWidget

from app import registry
from app.window import ErrorPage, MainWindow
from core import theme
from core.context import Context
from core.jobs import JobManager


def _tool(package, name: str, body: str):
    (package / name).mkdir(parents=True)
    (package / name / '__init__.py').write_text('', 'utf-8')
    (package / name / 'feature.py').write_text(body, 'utf-8')


def test_discovery_skips_private_and_unfinished_folders_and_sorts_by_order_then_title(tmp_path, monkeypatch):
    package = tmp_path / 'partsfeatures'
    package.mkdir()
    (package / '__init__.py').write_text('', 'utf-8')
    _tool(package, 'zeta', 'ID = "zeta"\nORDER = 5\ndef title(): return "Zeta"\n')
    _tool(package, 'alpha', 'ID = "alpha"\nORDER = 5\ndef title(): return "Alpha"\n')
    _tool(package, 'no_order', 'ID = "no_order"\ndef title(): return "Later"\n')
    _tool(package, '_hidden', 'ID = "hidden"\ndef title(): return "Hidden"\n')
    (package / 'notes').mkdir()                                   # a folder without feature.py is not a tool
    monkeypatch.syspath_prepend(str(tmp_path))
    tools = registry.discover(package, 'partsfeatures')
    assert [(t.id, t.order) for t in tools] == [('alpha', 5), ('zeta', 5), ('no_order', 100)]


def test_a_missing_features_folder_means_no_tools(tmp_path):
    assert registry.discover(tmp_path / 'nothing_here', 'nothing_here') == []


def test_a_tool_whose_spec_is_incomplete_is_listed_as_broken_with_a_plain_message(tmp_path, monkeypatch):
    package = tmp_path / 'halffeatures'
    package.mkdir()
    (package / '__init__.py').write_text('', 'utf-8')
    _tool(package, 'half_done', 'ORDER = 3\n')                    # no ID, no title()
    monkeypatch.syspath_prepend(str(tmp_path))
    [tool] = registry.discover(package, 'halffeatures')
    assert tool.module is None and tool.title == 'Half Done' and tool.order == 1000
    assert tool.error and 'Traceback' in tool.details


def test_the_error_page_shows_the_message_and_only_then_the_details(qtbot):
    with_details = ErrorPage('Storage', 'It broke.', 'Traceback: line 1')
    without = ErrorPage('Storage', 'It broke.')
    qtbot.addWidget(with_details)
    qtbot.addWidget(without)
    shown = [w.text() for w in with_details.findChildren(QLabel)]
    assert any('Storage' in text for text in shown) and 'It broke.' in shown
    assert [box.toPlainText() for box in with_details.findChildren(QPlainTextEdit)] == ['Traceback: line 1']
    assert without.findChildren(QPlainTextEdit) == []


def test_closing_the_window_stops_every_page_and_cancels_the_jobs(qtbot, isolated_data):
    stopped = []

    class Page(QWidget):
        def stop(self):
            stopped.append(True)

    class Spec:
        @staticmethod
        def build(ctx):
            return Page()

    jobs = JobManager()
    cancelled = []
    jobs.cancel_all = lambda: cancelled.append(True)
    window = MainWindow(Context(settings=isolated_data, jobs=jobs, platform=None),
                        [registry.Tool('one', 'One', 1, Spec)])
    qtbot.addWidget(window)
    window.close()
    assert stopped == [True] and cancelled == [True]


def test_mix_moves_between_two_colours():
    assert theme.mix('#000000', '#ffffff', 0) == '#000000'
    assert theme.mix('#000000', '#ffffff', 1) == '#ffffff'
    assert theme.mix('#000000', '#ffffff', 0.5) == '#808080'


def test_the_style_sheet_uses_every_palette_and_status_colour():
    sheet = theme.build_qss().lower()
    missing = [c for c in [*theme.PALETTE.values(), *theme.STATUS_COLOURS.values()]
               if isinstance(c, str) and c.startswith('#') and c.lower() not in sheet]
    assert not missing, missing                                     # every colour reaches the sheet
    assert sheet.count('{') == sheet.count('}')                     # no broken rule


def test_the_drawn_icon_is_a_valid_ico_with_seven_png_sizes(qtbot, tmp_path):
    target = tmp_path / 'app.ico'
    theme.save_ico(target)
    data = target.read_bytes()
    reserved, kind, count = struct.unpack('<HHH', data[:6])
    assert (reserved, kind, count) == (0, 1, 7)
    for number in range(count):
        width, _, _, _, _, _, size, offset = struct.unpack('<BBBBHHII', data[6 + 16 * number: 22 + 16 * number])
        assert data[offset:offset + 8] == b'\x89PNG\r\n\x1a\n' and offset + size <= len(data)
    assert theme.icon_image(48).width() == 48
