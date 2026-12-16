"""Health report: gathering with a fake computer, the HTML file (self-contained, printable), the masking (nothing private
leaks while hiding; the user name and folders never appear at all), missing data, new files every time, and the page."""
from __future__ import annotations

import ipaddress
import re
import types

import pytest

from conftest import FakePsutil
from core import language, paths
from core.history import BatteryRow, BenchmarkRow, History, LatencyRow, SpeedRow
from core.platform import (NO_BATTERY, NOT_SUPPORTED, START_SIGN_IN, BackgroundList, BackgroundProgram, DiskInfo,
                           StartupItem, StartupList, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.report import logic, mask, render, sources, texts

HOST, USER, HOME = 'FAKE-DESK-77', 'fakeuser', 'C:\\Users\\fakeuser'
ROUTER, DNS4, DNS6, MAC, WIFI = '192.0.2.1', '198.51.100.7', '2001:db8::53', 'aa:bb:cc:11:22:33', 'HomeWiFi-77'
DRIVE_LABEL = 'Secret-Drive-Label'
SECRETS = [ROUTER, DNS4, '2001:db8', HOST, MAC, WIFI, USER, 'C:\\Users', 'c:/users', DRIVE_LABEL, '192.0.2.99']


class Computer(BasePlatform):
    name = 'windows'

    def __init__(self, **kwargs):
        super().__init__(ps=FakePsutil(), **kwargs)

    def computer_name(self):
        return HOST

    def default_gateway(self):
        return ROUTER

    def connection_type(self):
        return 'wifi'

    def dns_servers(self):
        return [DNS4, DNS6]

    def disks(self):
        return [DiskInfo(DRIVE_LABEL, 'C:\\', 500 * 2**30, 200 * 2**30, True)]

    def battery(self):
        return Unavailable(NO_BATTERY)

    def drive_health(self):
        return Unavailable(NOT_SUPPORTED)

    def startup_items(self):
        items = (StartupItem(f'Sync {HOST} {WIFI} at 192.0.2.99 ({MAC})', f'{HOME}\\AppData\\sync.exe', START_SIGN_IN,
                             True, 'Example Publisher'),
                 StartupItem('Updater', f'{HOME}\\updater.exe', START_SIGN_IN, False))
        return StartupList(items)

    def open_command(self, path):
        return ['viewer', path]

    def reveal_command(self, path):
        return ['filemanager', path]

    def background_programs(self, wait=0.6):
        return BackgroundList((BackgroundProgram('example.exe', 1, 1.0, 50 * 2**20),
                               BackgroundProgram(f'{USER}-helper.exe', 2, 0.5, 20 * 2**20)))


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(sources, 'SETTLE', 0)
    monkeypatch.setattr(mask, 'own_identity', lambda system=None: mask.Identity(USER, HOME, HOST))


def history_with_data(now=1_800_000_000):
    history = History(clock=lambda: now)
    history.add_latency([LatencyRow(now - 600, 'router', ROUTER, 'wifi', 60, 0, 4.0, 9.0),
                         LatencyRow(now - 600, 'public', '1.1.1.1', 'wifi', 60, 0, 22.0, 40.0)])
    history.add_speedtest(SpeedRow(now - 100, 'wifi', 'Example Server', 300.0, 40.0, 12.0, 2.0))
    history.add_benchmark(BenchmarkRow(now - 50, 8, 2000.0, 12000.0, 6000.0, 9000.0, 1000.0, 2000.0, 0))
    return history, now


def made(hide=True, names=(), history=None, system=None):
    history, now = history_with_data() if history is None else history
    system = system or Computer()
    report = logic.gather(system, history, None, hide, now)
    return report, system


def text_of(report, system, tmp_path, names=()):
    path = logic.export(report, system, tmp_path / 'out', names)
    return path.read_text(encoding='utf-8')


# ----- masking -----

def test_hiding_removes_every_address_hardware_address_and_name(tmp_path, in_language):
    report, system = made(hide=True)
    document = text_of(report, system, tmp_path, names=(WIFI,))
    lowered = document.lower()
    for secret in SECRETS:
        assert secret.lower() not in lowered, secret
    for found in re.findall(r'[0-9A-Fa-f:.]{3,}', document):
        if ':' in found or found.count('.') == 3:
            with pytest.raises(ValueError):
                ipaddress.ip_address(found.strip('.:'))
    assert not re.search(r'(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}', lowered)
    assert texts.HIDDEN in document and texts.FOOTER_HIDDEN in document


def test_not_hiding_shows_addresses_and_the_name_but_never_the_user_or_the_folders(tmp_path, in_language):
    report, system = made(hide=False)
    document = text_of(report, system, tmp_path)
    assert ROUTER in document and DNS4 in document and HOST in document and DRIVE_LABEL in document
    lowered = document.lower()
    for secret in (USER, 'C:\\Users', 'c:/users', 'appdata'):
        assert secret.lower() not in lowered, secret
    assert texts.FOOTER_SHOWN in document


def test_the_report_object_itself_holds_no_private_value_beyond_flagged_items():
    report, _ = made(hide=True)
    flagged = {i.value for s in report.sections for i in s.items if i.private}
    assert {DNS4, DNS6, ROUTER} <= flagged        # they are in the data, flagged: the page writes "Hidden" instead


@pytest.mark.parametrize('text, expected', [
    ('at 14:32:05 today', 'at 14:32:05 today'),                              # a time is not an address
    ('Windows 10.0.26300.1', 'Windows 10.0.26300.1'),                        # not a valid address
    ('1.2.3', '1.2.3'), ('999.1.1.1', '999.1.1.1'),
    ('router 192.0.2.5.', 'router [hidden address].'),                       # a full stop after it stays
    ('v6 2001:db8::1 and fe80::1%eth0', 'v6 [hidden address] and [hidden address]'),
    ('mac AA-BB-CC-00-11-22 / aa:bb:cc:00:11:22', 'mac [hidden hardware address] / [hidden hardware address]'),
    ('host fake-desk-77 and FAKE-DESK-77x', 'host [hidden name] and FAKE-DESK-77x'),
    ('(192.0.2.5)', '([hidden address])'),
])
def test_masker_cases(text, expected):
    m = mask.Masker(True, mask.Identity('', '', HOST))
    assert m.text(text) == expected


def test_user_and_folders_are_always_removed_and_short_names_are_left_alone():
    m = mask.Masker(False, mask.Identity(USER, HOME, HOST))
    assert m.text(f'{HOME}\\x and C:/Users/fakeuser/y and {USER}') == '[user folder]\\x and [user folder]/y and [user]'
    assert m.text('192.0.2.5 ' + HOST) == '192.0.2.5 ' + HOST                    # not hiding: kept
    short = mask.Masker(True, mask.Identity('ab', '', 'pc'))
    assert short.text('about a pc') == 'about a pc'


def test_private_values_are_replaced_by_a_word_while_hiding():
    assert mask.Masker(True).private('192.0.2.1', 'Hidden') == 'Hidden'
    assert mask.Masker(False).private('192.0.2.1', 'Hidden') == '192.0.2.1'


# ----- the file -----

def test_the_file_is_self_contained_and_prints(tmp_path, in_language):
    report, system = made()
    document = text_of(report, system, tmp_path)
    assert document.startswith('<!DOCTYPE html>') and '@media print' in document and '@page' in document
    for forbidden in ('http://', 'https://', '<script', '<link', '@import', 'url(', '<img', 'src=', '<iframe',
                      'fonts.googleapis'):
        assert forbidden not in document, forbidden
    assert f'lang="{"es-MX" if in_language == "es-MX" else "en"}"' in document
    assert document.count('<section>') == len(sources.READERS) and '<svg' in document


def test_a_new_timestamped_file_every_time_in_the_reports_folder_and_never_an_overwrite(tmp_path):
    report, system = made()
    first = logic.export(report, system)
    second = logic.export(report, system)                                   # the same second
    assert first != second and first.parent == second.parent == paths.reports_dir()
    assert first.name.startswith('health-report-') and second.name.endswith('-2.html')
    first_text = first.read_text(encoding='utf-8')
    third = logic.export(report, system)
    assert first.read_text(encoding='utf-8') == first_text and third.name.endswith('-3.html')
    assert str(paths.data_dir()) in str(first) and HOME not in first.name


def test_new_file_never_opens_an_existing_one(tmp_path):
    path, handle = logic.new_file(tmp_path, 1_800_000_000)
    handle.write('mine')
    handle.close()
    other, handle2 = logic.new_file(tmp_path, 1_800_000_000)
    handle2.close()
    assert other != path and path.read_text() == 'mine'


def test_the_report_is_written_in_the_apps_language(tmp_path):
    language.use(language.SPANISH)
    report, system = made()
    document = text_of(report, system, tmp_path)
    assert texts.DOC_TITLE == 'Informe de salud' and 'Informe de salud' in document
    assert 'Salud del disco' in document and 'Prueba de rendimiento' in document
    assert 'Health report' not in document


def test_what_the_other_tools_saved_is_in_the_file(tmp_path):
    report, system = made()
    sections = {s.key: s for s in report.sections}
    assert sections['speed'].measured and sections['speed'].status == Status.GOOD
    assert any(i.name == 'Download' for i in sections['speed'].items)
    assert sections['benchmark'].measured and sections['benchmark'].items
    net = {i.name: i for i in sections['network'].items}
    assert net[texts.LATENCY_NAMES['router']].status == Status.GOOD and '4' in net[texts.LATENCY_NAMES['router']].value
    document = text_of(report, system, tmp_path)
    assert 'Download' in document and 'Drive write' in document


# ----- missing data -----

def test_a_computer_that_answers_nothing_still_exports(tmp_path, in_language):
    class Broken(BasePlatform):
        name = 'other'

        def __getattribute__(self, attribute):
            if attribute in ('cpu_percent', 'memory', 'disks', 'battery', 'startup_items', 'drive_health',
                             'default_gateway', 'dns_servers', 'connection_type', 'net_totals', 'cpu_count',
                             'computer_name', 'background_programs', 'gpus'):
                raise OSError('the system refused')
            return super().__getattribute__(attribute)

    history = (History(clock=lambda: 1_800_000_000), 1_800_000_000)
    report = logic.gather(Broken(ps=FakePsutil()), history[0], None, True, history[1])
    document = text_of(report, None, tmp_path)
    assert report.verdict.status in (Status.LIMITED, Status.GOOD) and document.count('<section>') == 9
    missing = [s for s in report.sections if not s.measured]
    assert {'speed', 'benchmark'} <= {s.key for s in missing}
    assert texts.NOT_MEASURED in document


def test_a_deleted_tool_is_just_not_measured(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, '_logic', lambda tool: None)
    report, system = made()
    gone = {s.key for s in report.sections if not s.measured}
    assert {'overview', 'speed', 'disk_health', 'battery', 'storage', 'startup_apps', 'benchmark'} <= gone
    assert {'network', 'dns'}.isdisjoint(gone)                    # those only use the platform and the history
    assert logic.export(report, system, tmp_path).is_file()


def test_a_reader_that_raises_becomes_not_measured_with_the_reason():
    def boom(*args):
        raise RuntimeError('boom')
    section = sources.guarded('speed', boom)
    assert not section.measured and section.key == 'speed'
    assert section.headline.startswith(texts.COULD_NOT_READ.split('{')[0])


def test_nothing_saved_yet_says_so_for_speed_benchmark_and_latency(tmp_path):
    report = logic.gather(Computer(), History(clock=lambda: 1_800_000_000), None, True, 1_800_000_000)
    sections = {s.key: s for s in report.sections}
    assert not sections['speed'].measured and sections['speed'].headline == texts.NO_SPEED_YET
    assert not sections['benchmark'].measured
    assert [i.value for i in sections['network'].items if i.name == texts.LATENCY_NAMES['router']] == [texts.NOT_MEASURED]


# ----- the verdict -----

def sec(key, status, measured=True):
    return sources.Section(key, texts.SECTIONS[key], measured, status, 'x')


def test_verdict_names_what_needs_a_look(in_language):
    verdict, summary = logic.judge([sec('battery', Status.WARNING), sec('dns', Status.CRITICAL), sec('speed', None, False)])
    assert verdict.status == Status.CRITICAL
    assert verdict.text == texts.NEED_A_LOOK.format(count=2, names=f"{texts.SECTIONS['battery']}, {texts.SECTIONS['dns']}")
    assert texts.MEASURED_OF.format(measured=2, total=3) in summary and texts.SECTIONS['speed'] in summary
    assert logic.judge([sec('battery', Status.GOOD)])[0] == logic.Verdict(Status.GOOD, texts.ALL_FINE)
    assert logic.judge([sec('speed', None, False)])[0].status == Status.LIMITED


def test_every_text_of_the_file_is_filled_in(tmp_path, in_language):
    report, system = made(hide=False)
    document = text_of(report, system, tmp_path)
    body = re.sub(r'<style>.*?</style>', '', document, flags=re.S)
    assert '{' not in body and '}' not in body


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data, monkeypatch):
    from core.context import Context
    from core.jobs import JobManager
    from features.report import ui
    managers = []

    def make(system=None):
        manager = JobManager()
        managers.append(manager)
        widget = ui.ReportPage(Context(isolated_data, manager, system or Computer()))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=10000)


def test_the_switch_is_on_by_default_and_the_hint_follows_it(make_page, in_language):
    page = make_page()
    page.show()
    assert page.hide_box.isChecked() and page.hint.text() == texts.HIDE_ON
    page.hide_box.setChecked(False)
    assert page.hint.text() == texts.HIDE_OFF and page.export_button.text().strip() == texts.EXPORT
    assert page.done.isHidden() and page.header.isHidden()


def test_export_writes_a_file_and_offers_to_open_it(qtbot, make_page, in_language):
    started = []
    system = Computer()
    system.detached = started.append
    page = make_page(system)
    page.show()
    page.export_button.click()
    assert page.state.kind == 'loading' and page.cancel_button.isVisible()
    qtbot.waitUntil(lambda: page.path is not None and page.export_button.isEnabled(), timeout=15000)
    assert page.path.is_file() and page.path.parent == paths.reports_dir()
    assert page.saved.text() == texts.SAVED.format(name=page.path.name)
    assert not page.done.isHidden() and not page.header.isHidden() and set(page.rows) == {k for k, _ in sources.READERS}
    page.show_in_folder()
    page.open_report()
    assert len(started) == 2 and str(page.path) in ' '.join(map(str, started[0]))
    assert HOST not in page.path.read_text(encoding='utf-8')                    # hiding was on


def test_a_second_export_makes_a_second_file(qtbot, make_page):
    page = make_page()
    page.show()
    page.export_button.click()
    qtbot.waitUntil(lambda: page.path is not None and page.export_button.isEnabled(), timeout=15000)
    first = page.path
    page.export_button.click()
    qtbot.waitUntil(lambda: page.path != first and page.export_button.isEnabled(), timeout=15000)
    assert first.is_file() and page.path.is_file() and len(list(paths.reports_dir().iterdir())) == 2


def test_cancel_writes_no_file(qtbot, make_page, monkeypatch):
    import time as clock

    def slow(system, history, settings, now, hide):
        clock.sleep(0.3)
        return None
    monkeypatch.setattr(sources, 'READERS', tuple((key, slow) for key, _ in sources.READERS))
    page = make_page()
    page.show()
    page.export_button.click()
    qtbot.wait(100)
    page.cancel_button.click()
    qtbot.waitUntil(lambda: page.export_button.isEnabled(), timeout=10000)
    assert page.message.text() == texts.CANCELLED_NOTE and not page.message.isHidden()
    assert not paths.reports_dir().exists() or not list(paths.reports_dir().iterdir())


def test_a_failing_write_shows_an_error_with_try_again(qtbot, make_page, monkeypatch):
    monkeypatch.setattr(logic, 'export', lambda *a, **k: (_ for _ in ()).throw(OSError('disk full')))
    page = make_page()
    page.show()
    page.export_button.click()
    qtbot.waitUntil(lambda: page.state.kind == 'error', timeout=10000)
    assert page.state.title.text() == texts.ERROR_TITLE and page.export_button.isEnabled()


def test_open_failure_is_said_plainly(make_page):
    page = make_page()
    page.show()
    page.path = paths.reports_dir() / 'gone.html'
    page.open_report()
    assert page.message.text() == texts.OPEN_FAILED


# ----- the platform's new calls -----

def test_open_file_asks_the_system_like_reveal_does(tmp_path):
    from core.platform.mac import MacPlatform
    from core.platform.windows import WindowsPlatform
    target = tmp_path / 'r.html'
    target.write_text('x')
    for system, first in ((WindowsPlatform(ps=FakePsutil(), env={'SystemRoot': 'X:\\none'}), 'explorer'),
                          (MacPlatform(ps=FakePsutil()), '/usr/bin/open')):
        seen = []
        system.detached = seen.append
        if first == '/usr/bin/open':
            system.find_program = lambda name: None   # CI hosts can have another 'open' (e.g. R's) on PATH
        assert system.open_file(target) is None
        assert str(target) in seen[0] and first in str(seen[0][0]).replace('\\', '/')
        assert system.open_file(tmp_path / 'gone.html') == Unavailable('not_found')
        assert system.open_file('relative.html') == Unavailable('not_found')
    assert BasePlatform(ps=FakePsutil()).open_file(target) == Unavailable(NOT_SUPPORTED)


def test_the_computer_name_comes_from_the_platform(monkeypatch):
    import socket
    monkeypatch.setattr(socket, 'gethostname', lambda: 'SOME-NAME')
    assert BasePlatform(ps=FakePsutil()).computer_name() == 'SOME-NAME'
