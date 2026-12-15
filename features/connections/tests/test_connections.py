"""Connections: where addresses are, the rows and the verdict (with a made-up ConnectionList), the filter, and the page.
Addresses are the documentation ranges (192.0.2.x, 198.51.100.x, 203.0.113.x)."""
from __future__ import annotations

import pytest

from core.platform import (CONN_CLOSING, CONN_CONNECTED, CONN_LISTENING, CONN_OPEN, NEEDS_ADMIN, NOT_SUPPORTED,
                           Connection, ConnectionList, Unavailable)
from core.platform.common import BasePlatform
from core import texts as core_texts
from core.verdict import Status
from features.connections import logic, texts


class Computer(BasePlatform):
    def __init__(self, answer, **kwargs):
        super().__init__(**kwargs)
        self.answer = answer

    def connections(self):
        return self.answer


WEB = Connection('browser', 10, 'tcp', CONN_CONNECTED, '192.0.2.10', 50000, '203.0.113.5', 443)
NAS = Connection('browser', 10, 'tcp', CONN_CONNECTED, '192.0.2.10', 50001, '192.0.2.77', 445)
SERVER = Connection('server', 11, 'tcp', CONN_LISTENING, '0.0.0.0', 8080)
LOCAL = Connection('database', 12, 'tcp', CONN_LISTENING, '127.0.0.1', 5432)
DISCOVERY = Connection('mdns', 13, 'udp', CONN_OPEN, '::', 5353)
OLD = Connection('browser', 10, 'tcp', CONN_CLOSING, '192.0.2.10', 50002, '203.0.113.5', 443)
NAMELESS = Connection('', None, 'tcp', CONN_CONNECTED, '192.0.2.10', 50003, '203.0.113.9', 443)
ALL = ConnectionList((SERVER, WEB, DISCOVERY, OLD, NAS, LOCAL))


# ----- where an address is -----

@pytest.mark.parametrize('address, where', [
    ('127.0.0.1', logic.THIS_COMPUTER), ('::1', logic.THIS_COMPUTER), ('::ffff:127.0.0.1', logic.THIS_COMPUTER),
    ('192.168.1.20', logic.NETWORK), ('10.0.0.5', logic.NETWORK), ('172.16.4.4', logic.NETWORK),
    ('169.254.3.3', logic.NETWORK), ('fe80::1%en0', logic.NETWORK), ('fd00::5', logic.NETWORK),
    ('203.0.113.5', logic.NETWORK),                      # Python counts the documentation ranges as private
    ('8.8.8.8', logic.INTERNET), ('2606:4700:4700::1111', logic.INTERNET), ('::ffff:8.8.8.8', logic.INTERNET),
    ('not an address', logic.INTERNET)])
def test_where_the_other_end_is(address, where):
    assert logic.where(address) == where


@pytest.mark.parametrize('address, who', [
    ('0.0.0.0', logic.ANYONE), ('::', logic.ANYONE), ('127.0.0.1', logic.THIS_COMPUTER), ('::1', logic.THIS_COMPUTER),
    ('192.168.1.20', logic.NETWORK), ('8.8.8.8', logic.INTERNET), ('weird', logic.ANYONE)])
def test_who_can_reach_a_waiting_port(address, who):
    assert logic.reach(address) == who


# ----- rows and the verdict -----

def test_a_row_says_where_a_connection_goes_and_who_can_reach_a_waiting_port():
    web, server, local, udp = (logic.row_of(c) for c in (WEB, SERVER, LOCAL, DISCOVERY))
    assert (web.program, web.protocol, web.port, web.state) == ('browser', 'TCP', 50000, CONNECTED := 'connected')
    assert web.details == '203.0.113.5:443 · your network'
    assert server.details == 'reachable by: anyone on your network' and server.state == 'listening'
    assert local.details == 'reachable by: only this computer'
    assert udp.protocol == 'UDP' and udp.state == 'open' and udp.details == 'reachable by: anyone on your network'


def test_a_program_without_a_name_is_called_unknown():
    assert logic.row_of(NAMELESS).program == texts.UNKNOWN_PROGRAM


def test_the_rows_are_by_program_then_connected_first_then_waiting():
    snapshot = logic.read(Computer(ALL))
    assert [(r.program, r.state, r.port) for r in snapshot.rows] == [
        ('browser', 'connected', 50000), ('browser', 'connected', 50001), ('browser', 'closing', 50002),
        ('database', 'listening', 5432), ('mdns', 'open', 5353), ('server', 'listening', 8080)]
    assert snapshot.programs == 4


def test_everything_visible_is_good_with_the_counts():
    snapshot = logic.read(Computer(ALL))
    assert snapshot.verdict == logic.Verdict(Status.GOOD, '4 programs use the network. 2 active connections, 2 listening, '
                                                          '1 open UDP ports.')


def test_one_program_is_said_in_the_singular():
    assert logic.read(Computer(ConnectionList((SERVER,)))).verdict.text.startswith('1 program uses the network')


def test_missing_programs_make_it_limited_with_the_plain_reason_and_the_rest_is_still_shown():
    snapshot = logic.read(Computer(ConnectionList((WEB,), Unavailable(NEEDS_ADMIN))))
    assert snapshot.verdict.status == Status.LIMITED and len(snapshot.rows) == 1
    assert snapshot.verdict.text.startswith('1 program uses the network') and 'administrator' not in snapshot.verdict.text
    assert 'administrators' in snapshot.note and 'never asks for administrator rights' in snapshot.note


def test_nothing_visible_and_something_hidden_is_still_limited():
    snapshot = logic.read(Computer(ConnectionList((), Unavailable(NEEDS_ADMIN))))
    assert snapshot.verdict.status == Status.LIMITED and snapshot.verdict.text == texts.NOTHING and snapshot.note
    assert logic.read(Computer(ConnectionList(()))).verdict == logic.Verdict(Status.GOOD, texts.NOTHING)


def test_a_computer_that_will_not_say_is_limited():
    snapshot = logic.read(Computer(Unavailable(NOT_SUPPORTED)))
    assert snapshot.verdict == logic.Verdict(Status.LIMITED, texts.REASONS[NOT_SUPPORTED]) and snapshot.rows == ()
    assert snapshot.note == ''


# ----- identical rows -----

def test_helper_programs_that_wait_on_the_same_port_are_one_row_with_a_count():
    helpers = [Connection('browser helper', pid, 'udp', CONN_OPEN, '::', 5353) for pid in (21, 22, 23)]
    snapshot = logic.read(Computer(ConnectionList((*helpers, SERVER))))
    assert [(r.program, r.copies) for r in snapshot.rows] == [('browser helper', 3), ('server', 1)]
    assert snapshot.programs == 2
    assert '3 open UDP ports' in snapshot.verdict.text                       # the summary still counts every port


def test_the_same_program_on_different_ports_stays_separate():
    two = [Connection('p', 1, 'tcp', CONN_LISTENING, '0.0.0.0', 80), Connection('p', 1, 'tcp', CONN_LISTENING, '0.0.0.0', 81)]
    assert len(logic.read(Computer(ConnectionList(tuple(two)))).rows) == 2


# ----- the filter -----

@pytest.mark.parametrize('typed, programs', [
    ('', 6), ('BROWSER', 3), ('5432', 1), ('8080', 1), ('udp', 1), ('192.0.2.77', 1), ('203.0.113.5', 2),
    ('browser 443', 2), ('browser nothing', 0), ('  ', 6)])
def test_the_filter_looks_at_program_protocol_port_and_address(typed, programs):
    rows = logic.read(Computer(ALL)).rows
    assert len(logic.filtered(rows, typed)) == programs


# ----- texts -----

def test_every_verdict_and_row_exists_in_spanish(in_language):
    for answer in (ALL, ConnectionList((SERVER,)), ConnectionList((WEB,), Unavailable(NEEDS_ADMIN)),
                   ConnectionList(()), Unavailable(NOT_SUPPORTED)):
        snapshot = logic.read(Computer(answer))
        assert snapshot.verdict.text and '{' not in snapshot.verdict.text + snapshot.note
        assert all('{' not in row.details and row.program for row in snapshot.rows)


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.connections import ui
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.ConnectionsPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finished(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.refresh_button.isEnabled(),
                    timeout=5000)


def cells(page):
    return [[page.table.item(r, c).text() for c in range(page.table.columnCount())] for r in range(page.table.rowCount())]


def test_nothing_is_read_until_the_page_is_shown(qtbot, make_page):
    page = make_page(Computer(ALL))
    assert page.job is None and page.table.rowCount() == 0


def test_a_repeated_row_shows_its_count_in_the_program_cell(qtbot, make_page):
    helpers = tuple(Connection('helper', pid, 'udp', CONN_OPEN, '::', 5353) for pid in (21, 22))
    page = make_page(Computer(ConnectionList(helpers)))
    page.show()
    finished(qtbot, page)
    assert cells(page)[0][0] == 'helper (×2)'


def test_the_first_show_reads_and_fills_the_table(qtbot, make_page):
    page = make_page(Computer(ALL))
    page.show()
    finished(qtbot, page)
    assert page.table.rowCount() == 6 and not page.header.isHidden() and page.state.kind != 'loading'
    assert page.header.status == Status.GOOD and page.note.isHidden()
    assert cells(page)[0] == ['browser', 'TCP', '50000', 'Connected', '203.0.113.5:443 · your network']
    first = page.job
    page.hide()
    page.show()
    assert page.job is first                                           # showing it again does not read again


def test_refresh_reads_again(qtbot, make_page):
    system = Computer(ConnectionList((SERVER,)))
    page = make_page(system)
    page.show()
    finished(qtbot, page)
    assert page.table.rowCount() == 1
    system.answer = ConnectionList((SERVER, WEB))
    page.refresh_button.click()
    finished(qtbot, page)
    assert page.table.rowCount() == 2


def test_the_filter_narrows_the_table_and_says_when_nothing_matches(qtbot, make_page):
    page = make_page(Computer(ALL))
    page.show()
    finished(qtbot, page)
    page.filter.setText('5432')
    assert page.table.rowCount() == 1 and page.table.item(0, 0).text() == 'database' and page.empty.isHidden()
    page.filter.setText('zzz')
    assert page.table.rowCount() == 0 and page.empty.text() == texts.NO_MATCH and not page.empty.isHidden()
    page.filter.setText('')
    assert page.table.rowCount() == 6


def test_a_limited_reading_shows_the_badge_word_and_the_reason(qtbot, make_page):
    page = make_page(Computer(ConnectionList((WEB,), Unavailable(NEEDS_ADMIN))))
    page.show()
    finished(qtbot, page)
    assert page.header.status == Status.LIMITED and not page.note.isHidden()
    assert 'administrator' in page.note.message.text() and page.note.word.text() == core_texts.LIMITED_NOTE
    assert page.table.rowCount() == 1


def test_ports_sort_as_numbers(qtbot, make_page):
    page = make_page(Computer(ConnectionList((Connection('a', 1, 'tcp', CONN_LISTENING, '127.0.0.1', 9),
                                              Connection('a', 1, 'tcp', CONN_LISTENING, '127.0.0.1', 80),
                                              Connection('a', 1, 'tcp', CONN_LISTENING, '127.0.0.1', 1000)))))
    page.show()
    finished(qtbot, page)
    page.table.sortItems(2)
    assert [row[2] for row in cells(page)] == ['9', '80', '1000']


def test_a_reading_that_breaks_shows_a_plain_message(qtbot, make_page, monkeypatch):
    def broken(system):
        raise RuntimeError('boom')
    monkeypatch.setattr(logic, 'read', broken)
    page = make_page(Computer(ALL))
    page.show()
    finished(qtbot, page)
    assert page.state.kind == 'error' and page.header.isHidden() and page.refresh_button.isEnabled()
    assert texts.TRY_AGAIN in page.refresh_button.text() and page.table.isHidden()    # no list was ever read


def test_the_page_works_in_spanish(qtbot, make_page, in_language):
    page = make_page(Computer(ALL))
    page.show()
    finished(qtbot, page)
    assert page.table.rowCount() == 6 and '{' not in page.verdict.text()


def test_a_long_limited_verdict_keeps_its_full_height_in_a_short_window(qtbot, make_page):
    from core.verdict import Verdict
    page = make_page(Computer(ALL))
    page._loaded = True                                     # no reading: the snapshot below is shown as it is
    page.show_snapshot(logic.Snapshot(Verdict(Status.LIMITED, texts.REASONS[NEEDS_ADMIN] * 2), texts.REASONS[NEEDS_ADMIN],
                                      (), 0))
    page.resize(520, 380)
    page.show()
    qtbot.waitUntil(lambda: page.verdict.isVisible())
    for words in (page.verdict, page.header.summary, page.note.message):
        assert words.height() >= words.heightForWidth(words.width())


# ----- light / dark: nothing keeps a colour from the mode it was built in (DESIGN.md hard rule) -----

def test_the_page_after_a_light_dark_switch_looks_like_a_fresh_dark_build(qtbot, make_page):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.verdict import Verdict  # noqa: F401 (some builds use it)
    manager = appearance.manager()
    manager.start(QApplication.instance(), None)

    def build():
        page = make_page(Computer(ALL))
        page._loaded = True                                 # no reading: the snapshot below is shown as it is
        page.show_snapshot(logic.read(Computer(ConnectionList((WEB, SERVER), Unavailable(NEEDS_ADMIN)))))
        page.resize(900, 640)
        return page

    def grab(page):
        QApplication.processEvents()
        return page.grab().toImage()
    try:
        light = build()
        first = grab(light)
        manager.set_choice('dark')
        QApplication.processEvents()
        dark = build()
        assert grab(light) == grab(dark), 'a colour stayed from light mode'
        assert grab(light) != first
    finally:
        manager.set_choice('light')
        manager.settings = None
