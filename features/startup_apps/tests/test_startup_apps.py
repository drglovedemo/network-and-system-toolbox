"""Startup apps: the rows, the verdict and the notes (a made-up platform), the background table, the filter, both
languages and the page. Programs are made up (Example Corp); nothing real is read."""
from __future__ import annotations

import pytest

from core.platform import (NEEDS_ADMIN, NOT_SUPPORTED, START_ANY_SIGN_IN, START_BOOT, START_SIGN_IN, START_TASK_SIGN_IN,
                           STARTUP_FILE_DAMAGED, STARTUP_LOGIN_ITEMS, STARTUP_TASKS, BackgroundList, BackgroundProgram,
                           StartupItem, StartupList, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.startup_apps import logic, texts


def pct(value) -> str:
    """A percentage as the current language writes it: '92%' in English, '92 %' in Spanish (Mexico)."""
    from core import language
    return f'{value}%' if language.current() == language.ENGLISH else f'{value} %'

UPDATER = StartupItem('Example Updater', 'C:\\Program Files\\Example\\updater.exe', START_SIGN_IN, True, 'Example Corp',
                      '"C:\\Program Files\\Example\\updater.exe" --quiet')
CHAT = StartupItem('Example Chat', 'C:\\Program Files\\Example\\chat.exe', START_SIGN_IN, False)
SYNC = StartupItem('Example Sync', 'C:\\Program Files\\Example\\sync.exe', START_TASK_SIGN_IN, False)
LEGACY = StartupItem('Example Legacy', '', START_ANY_SIGN_IN, None)
DAEMON = StartupItem('com.example.daemon', '/usr/local/bin/example-daemon', START_BOOT, True)
GB = 2**30


class Computer(BasePlatform):
    name = 'windows'

    def __init__(self, starts, running=None):
        super().__init__(ps=object())
        self.starts, self.running = starts, running if running is not None else BackgroundList(())

    def startup_items(self):
        return self.starts

    def background_programs(self, wait=0.6):
        return self.running


def program(pid, name, cpu=0.0, memory=1000):
    return BackgroundProgram(name, pid, cpu, memory)


# ----- the verdict -----

def test_the_verdict_counts_what_starts_and_what_is_turned_off():
    snapshot = logic.read(Computer(StartupList((UPDATER, CHAT, SYNC))))
    assert snapshot.verdict.status is Status.GOOD
    assert snapshot.verdict.text == ('3 programs start with your computer. 2 of them are turned off in Task Manager or '
                                     'Task Scheduler.')
    assert snapshot.info == texts.WINDOWS_TASKS and snapshot.limited == ''


def test_without_a_scheduled_task_the_verdict_names_task_manager_only():
    text = logic.read(Computer(StartupList((UPDATER, CHAT)))).verdict.text
    assert text == '2 programs start with your computer. 1 of them is turned off in Task Manager.'


def test_one_program_and_nothing_are_worded_right():
    assert logic.read(Computer(StartupList((UPDATER,)))).verdict.text == '1 program starts with your computer.'
    assert logic.read(Computer(StartupList(()))).verdict.text == 'Nothing starts with your computer.'


def test_a_mac_says_where_to_turn_things_off():
    system = Computer(StartupList((UPDATER, CHAT)))
    system.name = 'mac'
    snapshot = logic.read(system)
    assert 'in System Settings' in snapshot.verdict.text and texts.MAC_SYSTEM in snapshot.info
    assert snapshot.verdict.text.startswith('2 programs start with your Mac.')


def test_a_mac_leads_with_what_it_found_and_limits_only_the_login_items():
    system = Computer(StartupList((UPDATER,) * 12, (Unavailable(STARTUP_LOGIN_ITEMS),)))
    system.name = 'mac'
    snapshot = logic.read(system)
    assert snapshot.verdict.status is Status.GOOD                         # not a "Limited" headline
    assert snapshot.verdict.text == '12 programs start with your Mac.'
    assert snapshot.limited == texts.REASONS[STARTUP_LOGIN_ITEMS] and 'System Settings → General' in snapshot.limited


def test_what_is_hidden_is_a_separate_limited_note_and_the_verdict_stays_useful():
    hidden = (Unavailable(NEEDS_ADMIN), Unavailable(STARTUP_TASKS), Unavailable(STARTUP_LOGIN_ITEMS),
              Unavailable(STARTUP_FILE_DAMAGED))
    snapshot = logic.read(Computer(StartupList((UPDATER,), hidden, services=87)))
    assert snapshot.verdict.status is Status.GOOD and snapshot.verdict.text == '1 program starts with your computer.'
    for reason in hidden:
        assert texts.REASONS[reason.reason] in snapshot.limited
    assert texts.SERVICES.format(count=87) in snapshot.info and texts.SERVICES.format(count=87) not in snapshot.limited


def test_a_computer_that_cannot_say_is_limited():
    snapshot = logic.read(Computer(Unavailable(NOT_SUPPORTED)))
    assert snapshot.verdict == logic.Verdict(Status.LIMITED, texts.REASONS[NOT_SUPPORTED]) and snapshot.starts == ()


def test_an_unknown_reason_falls_back_to_the_general_sentence():
    assert logic.read(Computer(Unavailable('something_new'))).verdict.text == texts.REASONS[NOT_SUPPORTED]


# ----- the rows -----

def test_rows_say_state_and_start_in_words_and_keep_turned_off_ones_last():
    rows = logic.read(Computer(StartupList((CHAT, LEGACY, DAEMON, UPDATER)))).starts
    assert [(r.name, r.state) for r in rows] == [('com.example.daemon', 'on'), ('Example Legacy', 'unknown'),
                                                 ('Example Updater', 'on'), ('Example Chat', 'off')]
    assert rows[3].kind == 'sign_in' and rows[2].publisher == 'Example Corp'
    assert rows[2].command == '"C:\\Program Files\\Example\\updater.exe" --quiet' and rows[3].command == rows[3].program


def test_every_kind_and_state_has_a_text():
    assert set(texts.KINDS) == {'sign_in', 'any_sign_in', 'once', 'boot', 'task_sign_in', 'task_boot'}
    assert set(texts.STATES) == {'on', 'off', 'unknown'}


@pytest.mark.parametrize('typed, names', [('', 5), ('EXAMPLE', 5), ('corp', 1), ('chat', 1), ('sync.exe', 1), ('  ', 5),
                                          ('example nothing', 0), ('daemon', 1)])
def test_the_filter_looks_at_name_publisher_and_program(typed, names):
    rows = logic.read(Computer(StartupList((UPDATER, CHAT, SYNC, LEGACY, DAEMON)))).starts
    assert len(logic.filtered(rows, typed)) == names


# ----- the background programs -----

def test_background_programs_are_grouped_by_name_and_sorted_by_memory():
    running = BackgroundList((program(1, 'browser.exe', 2.0, GB), program(2, 'Browser.exe', 1.0, GB),
                              program(3, 'tiny.exe', 0.0, 10), program(4, 'editor.exe', 5.5, 3 * GB // 2),
                              program(5, '', None, None)))
    rows, text = logic.read_running(Computer(StartupList(()), running))
    assert [(r.name, r.copies, r.cpu, r.memory) for r in rows] == [
        ('browser.exe', 2, 3.0, 2 * GB), ('editor.exe', 1, 5.5, 3 * GB // 2), ('tiny.exe', 1, 0.0, 10),
        (texts.UNKNOWN_PROGRAM, 1, None, None)]
    assert text == '4 programs are running in the background.'                 # no summed memory: shared memory counts many times


def test_only_the_top_programs_are_listed_and_it_says_so():
    running = BackgroundList(tuple(program(n, f'p{n:02d}.exe', 0.0, n * 1000) for n in range(1, 31)),
                             Unavailable(NEEDS_ADMIN))
    rows, text = logic.read_running(Computer(StartupList(()), running), top=25)
    assert len(rows) == 25 and rows[0].name == 'p30.exe'
    assert 'The 25 that use the most memory are listed.' in text and texts.RUNNING_HIDDEN in text


def test_nothing_running_or_not_known():
    assert logic.read_running(Computer(StartupList(()), BackgroundList(()))) == ((), texts.RUNNING_NONE)
    assert logic.read_running(Computer(StartupList(()), Unavailable(NOT_SUPPORTED))) == ((), texts.RUNNING_NONE)


@pytest.mark.parametrize('size, text', [(0, '0 B'), (900, '900 B'), (2048, '2.0 KB'), (150 * 2**20, '150 MB'),
                                        (int(1.5 * GB), '1.5 GB'), (3 * 2**40, '3.0 TB'), (2000 * 2**40, '2000 TB')])
def test_sizes_are_in_words(size, text):
    assert logic.format_bytes(size) == text


# ----- texts -----

def test_every_verdict_note_and_row_exists_in_spanish(in_language):
    answers = (StartupList((UPDATER, CHAT, SYNC, LEGACY, DAEMON),
                           (Unavailable(NEEDS_ADMIN), Unavailable(STARTUP_TASKS), Unavailable(STARTUP_LOGIN_ITEMS),
                            Unavailable(STARTUP_FILE_DAMAGED)), 12), StartupList(()), Unavailable(NOT_SUPPORTED))
    running = BackgroundList(tuple(program(n, f'p{n}.exe') for n in range(30)), Unavailable(NEEDS_ADMIN))
    for answer in answers:
        snapshot = logic.read(Computer(answer, running))
        text = snapshot.verdict.text + snapshot.limited + snapshot.info + snapshot.running_text
        assert snapshot.verdict.text and '{' not in text
    for key in texts.KINDS:
        assert texts.KINDS[key] and '{' not in texts.KINDS[key]
    assert in_language != 'es-MX' or 'tu computadora' in logic.read(Computer(StartupList((UPDATER,)))).verdict.text


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.startup_apps import ui
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.StartupAppsPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        widget.resize(1000, 800)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finished(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.refresh_button.isEnabled(),
                    timeout=5000)


def cells(table):
    return [[table.item(r, c).text() for c in range(table.columnCount())] for r in range(table.rowCount())]


RUNNING = BackgroundList((program(1, 'browser.exe', 2.5, 2 * GB), program(2, 'browser.exe', 1.0, GB),
                          program(3, 'small.exe', 0.0, 300 * 2**20)))


def test_nothing_is_read_until_the_page_is_shown(qtbot, make_page):
    page = make_page(Computer(StartupList((UPDATER,)), RUNNING))
    assert page.job is None and page.starts.rowCount() == 0


def test_the_first_show_fills_both_tables_in_both_languages(qtbot, make_page, in_language):
    page = make_page(Computer(StartupList((CHAT, UPDATER, LEGACY)), RUNNING))
    page.show()
    finished(qtbot, page)
    assert not page.verdict.isHidden() and page.progress.isHidden()
    start = cells(page.starts)
    assert [row[0] for row in start] == ['Example Legacy', 'Example Updater', 'Example Chat']
    assert start[1][1] == 'Example Corp' and start[1][4] == 'C:\\Program Files\\Example\\updater.exe'
    assert start[1][2] == texts.KINDS['sign_in'] and start[2][3] == texts.STATES['off']
    assert cells(page.running) == [['browser.exe (×2)', pct('3.5'), '3.0 GB'], ['small.exe', pct('0.0'), '300 MB']]
    assert page.running_text.text().startswith('2 programs' if in_language == 'en' else '2 programas')
    first = page.job
    page.hide()
    page.show()
    assert page.job is first                                           # showing it again does not read again


def test_the_path_cell_is_dim_and_shows_the_command_in_its_tooltip(qtbot, make_page):
    from core.theme import PALETTE
    page = make_page(Computer(StartupList((UPDATER,))))
    page.show()
    finished(qtbot, page)
    item = page.starts.item(0, 4)
    assert item.foreground().color().name() == PALETTE['dim'] and item.toolTip() == UPDATER.command
    assert page.starts.item(0, 0).foreground().color().name() != PALETTE['dim']


def test_check_again_reads_again_and_the_filter_narrows_the_table(qtbot, make_page):
    system = Computer(StartupList((UPDATER,)))
    page = make_page(system)
    page.show()
    finished(qtbot, page)
    assert page.starts.rowCount() == 1
    system.starts = StartupList((UPDATER, CHAT))
    page.refresh_button.click()
    finished(qtbot, page)
    assert page.starts.rowCount() == 2
    page.filter.setText('chat')
    assert page.starts.rowCount() == 1 and page.empty.isHidden()
    page.filter.setText('zzz')
    assert page.starts.rowCount() == 0 and not page.empty.isHidden()


def test_a_limited_reading_shows_the_badge_and_the_note(qtbot, make_page):
    page = make_page(Computer(StartupList((UPDATER,), (Unavailable(STARTUP_LOGIN_ITEMS),))))
    page.show()
    finished(qtbot, page)
    assert 'Good' in page.status.text()                                  # the headline is about what was found
    assert not page.limited_badge.isHidden() and 'Limited' in page.limited_badge.text()
    assert page.limited.text() == texts.REASONS[STARTUP_LOGIN_ITEMS]


def test_a_reading_that_fails_shows_a_plain_message_and_the_page_keeps_working(qtbot, make_page):
    class Broken(Computer):
        def startup_items(self):
            raise RuntimeError('boom')

    page = make_page(Broken(StartupList(())))
    page.show()
    finished(qtbot, page)
    assert not page.problem.isHidden() and 'could not be read' in page.problem.text() and page.refresh_button.isEnabled()


def test_memory_sorts_by_size_not_by_text(qtbot, make_page):
    page = make_page(Computer(StartupList(()), BackgroundList((program(1, 'a', memory=900 * 2**20),
                                                               program(2, 'b', memory=2 * GB)))))
    page.show()
    finished(qtbot, page)
    page.running.sortItems(2)
    assert [row[0] for row in cells(page.running)] == ['a', 'b']
