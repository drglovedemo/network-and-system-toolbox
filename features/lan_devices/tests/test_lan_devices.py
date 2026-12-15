"""Home devices: what is scanned (private ranges only, capped at /24), the scan with a fake home network (no real
network: a fake platform answers), Cancel, the refusals as Limited, both languages, and the page.
Made-up addresses only: 10.0.0.x / 192.168.0.x for home networks, hardware addresses from the documentation range
00:00:5e:00:53:xx (and 02:… for a made-up private one)."""
from __future__ import annotations

import time

import pytest

from core.cancel import CancelToken
from core.context import Context
from core.errors import Cancelled
from core.jobs import JobManager
from core.platform import (LOCAL_NETWORK, NO_GATEWAY, NO_HOME_NETWORK, NOT_SUPPORTED, HomeNetwork, Neighbour,
                           Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.lan_devices import logic, texts, ui

HOME = HomeNetwork('192.168.0.20', 24, '192.168.0.1', '00:00:5e:00:53:20')


def hw(last: int) -> str:
    return f'00:00:5e:00:53:{last:02x}'


class Home(BasePlatform):
    """A fake home network: ``present`` devices (last number → hardware address) answer hello; the neighbour table
    lists those that were greeted (the router is always in it). ``shy`` answer only the second hello."""

    def __init__(self, home=HOME, present=None, shy=(), names=None, touch_answer=True, table=None, **kwargs):
        super().__init__(**kwargs)
        self.home = home
        self.present = {1: hw(1), 5: hw(5), 9: hw(9), 10: hw(10), 77: '02:00:5e:00:53:77'} if present is None else present
        self.shy = set(shy)
        self.names = {'192.168.0.1': 'router.home', '192.168.0.20': 'this-pc.home', '192.168.0.9': 'printer.home'} \
            if names is None else names
        self.touch_answer = touch_answer
        self.table = table
        self.greeted: list[str] = []
        self.met: set[str] = set()

    def home_network(self):
        return self.home

    def touch(self, address):
        self.greeted.append(address)
        if isinstance(self.touch_answer, Unavailable):
            return self.touch_answer
        last = int(address.rsplit('.', 1)[1])
        if last in self.present and (last not in self.shy or self.greeted.count(address) > 1):
            self.met.add(address)
        return True

    def neighbours(self):
        if self.table is not None:
            return self.table
        prefix = self.home.address.rsplit('.', 1)[0]
        found = [Neighbour(address, self.present[int(address.rsplit('.', 1)[1])]) for address in sorted(self.met)]
        found.append(Neighbour('203.0.113.9', hw(99)))                  # another network's entry: left out
        found.append(Neighbour(f'{prefix}.255', hw(98)))                # the network's last address: left out
        return found

    def host_name(self, address):
        return self.names.get(address, '')


def scan(system, **kwargs):
    return logic.run(system, sleep=lambda seconds: None, **kwargs)


# ----- what is scanned -----

@pytest.mark.parametrize('address, prefix', [('8.8.8.8', 24), ('198.51.100.7', 24), ('100.64.3.3', 24),
                                             ('172.32.0.5', 24), ('169.254.10.10', 16), ('9.255.255.1', 7)])
def test_anything_but_a_private_network_is_refused(address, prefix):
    found = logic.plan_for(HomeNetwork(address, prefix, address))
    assert found == Unavailable(logic.NOT_PRIVATE)


@pytest.mark.parametrize('address, prefix, network, capped', [
    ('192.168.0.20', 24, '192.168.0.0/24', False), ('10.0.0.70', 26, '10.0.0.64/26', False),
    ('172.16.5.9', 24, '172.16.5.0/24', False),
    ('10.0.7.20', 16, '10.0.7.0/24', True), ('10.2.3.4', 8, '10.2.3.0/24', True),
    ('172.20.10.2', 12, '172.20.10.0/24', True)])
def test_private_networks_are_scanned_and_big_ones_capped_to_the_computers_own_254(address, prefix, network, capped):
    plan = logic.plan_for(HomeNetwork(address, prefix, address))
    assert str(plan.network) == network and plan.capped is capped
    assert len(logic.targets(plan, HomeNetwork(address, prefix, address))) <= 253


def test_targets_leave_out_this_computer_and_the_networks_edges():
    plan = logic.plan_for(HOME)
    found = logic.targets(plan, HOME)
    assert len(found) == 253 and HOME.address not in found
    assert '192.168.0.0' not in found and '192.168.0.255' not in found and found[0] == '192.168.0.1'


# ----- the scan -----

def test_a_scan_of_a_fake_home_network_lists_who_is_there():
    system = Home()
    result = scan(system)
    assert result.verdict == logic.Verdict(Status.GOOD, '6 devices found on your home network.')
    assert [row.address for row in result.rows] == ['192.168.0.1', '192.168.0.5', '192.168.0.9', '192.168.0.10',
                                                    '192.168.0.20', '192.168.0.77']    # in address order, by number
    rows = {row.address: row for row in result.rows}
    assert rows['192.168.0.1'].name == 'router.home' and rows['192.168.0.1'].note == 'Your router'
    assert rows['192.168.0.20'].note == 'This computer' and rows['192.168.0.20'].hardware == HOME.hardware
    assert rows['192.168.0.5'].name == texts.NO_NAME and rows['192.168.0.5'].hardware == hw(5)
    assert rows['192.168.0.77'].note == texts.PRIVATE_HARDWARE
    assert texts.NOTE_ASLEEP in result.note and 'bigger' not in result.note
    assert system.greeted[0] == HOME.gateway and HOME.address not in system.greeted


def test_only_missing_addresses_get_a_second_hello_and_shy_devices_are_found():
    system = Home(shy={10})
    result = scan(system)
    assert '192.168.0.10' in [row.address for row in result.rows]
    assert system.greeted.count('192.168.0.10') == 2 and system.greeted.count('192.168.0.5') == 1
    assert system.greeted.count('192.168.0.1') == 1                     # the router is greeted once, first
    assert len(system.greeted) == 1 + 252 + (252 - 3)


def test_the_router_is_listed_even_when_the_table_forgets_it():
    system = Home(present={5: hw(5)})
    result = scan(system)
    rows = {row.address: row for row in result.rows}
    assert rows['192.168.0.1'].note == 'Your router' and rows['192.168.0.1'].hardware == texts.NO_HARDWARE
    assert result.verdict.text == '3 devices found on your home network.'


def test_a_big_network_keeps_the_routers_hardware_address_outside_the_scanned_part():
    system = Home(home=HomeNetwork('10.0.5.20', 16, '10.0.0.1'), present={1: hw(1)})
    result = scan(system)
    router = next(row for row in result.rows if row.address == '10.0.0.1')
    assert router.note == 'Your router' and router.hardware == hw(1)         # was "–" before


def test_a_big_network_is_scanned_capped_and_says_so():
    system = Home(home=HomeNetwork('10.0.7.20', 16, '10.0.0.1'), present={})
    result = scan(system)
    assert '10.0.7.0/24' in result.note and len(set(system.greeted)) == 1 + 253


def test_progress_runs_from_zero_to_a_hundred():
    seen = []
    scan(Home(), progress=lambda percent, text: seen.append(percent))
    assert seen[0] == 0 and seen[-1] == 100 and seen == sorted(seen)


def test_cancel_stops_the_scan_midway():
    token, calls = CancelToken(), []

    def check():
        calls.append(1)
        if len(calls) == 4:
            token.cancel()
        token.check()
    system = Home()
    with pytest.raises(Cancelled):
        scan(system, check=check)
    assert len(system.greeted) < 253                                    # it stopped during the first round


def test_names_that_take_too_long_are_left_out():
    clock = iter([0.0, 0.0, 99.0, 99.0, 99.0])
    import threading
    gate = threading.Event()

    class Slow(Home):
        def host_name(self, address):
            gate.wait(2)
            return 'late'
    try:
        names = logic.find_names(Slow(), ['192.168.0.5'], check=lambda: None, clock=lambda: next(clock, 99.0))
    finally:
        gate.set()
    assert names == {}


# ----- refusals: a plain reason with a Limited badge, never a crash -----

@pytest.mark.parametrize('reason, words', [(NO_GATEWAY, 'not on a home network'), (NO_HOME_NETWORK, 'VPN'),
                                           (NOT_SUPPORTED, 'list of nearby devices')])
def test_no_home_network_is_limited_with_a_reason(reason, words):
    result = scan(Home(home=Unavailable(reason)))
    assert result.verdict.status == Status.LIMITED and words in result.verdict.text + result.note
    assert not result.rows


def test_a_public_network_is_refused_before_anything_is_sent():
    system = Home(home=HomeNetwork('198.51.100.7', 24, '198.51.100.1'))
    result = scan(system)
    assert result.verdict.status == Status.LIMITED and 'home addresses' in result.verdict.text
    assert '192.168.' in result.note
    assert system.greeted == []


def test_local_network_refused_on_a_mac_is_limited_after_one_more_try():
    system = Home(touch_answer=Unavailable(LOCAL_NETWORK))
    result = scan(system)
    assert result.verdict.status == Status.LIMITED and 'Local Network' in result.note
    assert system.greeted == [HOME.gateway, HOME.gateway]           # one retry ~2 s later, then nothing more
    assert result.note == texts.HELP[LOCAL_NETWORK]


def test_a_mac_that_refuses_only_the_first_send_scans_after_the_retry(in_language):
    class FirstRefused(Home):
        def touch(self, address):
            if not self.greeted:                # macOS shows its Local Network question and fails this one send
                self.greeted.append(address)
                return Unavailable(LOCAL_NETWORK)
            return super().touch(address)
    slept = []
    system = FirstRefused()
    result = logic.run(system, sleep=slept.append)
    assert result.verdict.status == Status.GOOD and len(result.rows) == 6
    assert system.greeted[:2] == [HOME.gateway, HOME.gateway]
    assert sum(slept[:20]) >= logic.RETRY_WAIT - 0.01


def test_the_limited_mac_advice_says_to_allow_the_question_and_scan_again(in_language):
    assert 'macOS' in texts.HELP[LOCAL_NETWORK] and texts.SCAN in texts.HELP[LOCAL_NETWORK]


def test_an_unreadable_neighbour_table_is_limited():
    result = scan(Home(table=Unavailable(NOT_SUPPORTED)))
    assert result.verdict.status == Status.LIMITED and not result.rows


def test_texts_in_both_languages(in_language):
    result = scan(Home())
    assert '6' in result.verdict.text and '{' not in result.verdict.text + result.note
    one = logic.judge([logic.Device('192.168.0.20', role=logic.THIS_COMPUTER)], logic.plan_for(HOME))
    assert '1' in one.verdict.text and '{' not in one.verdict.text
    for reason in texts.REASONS:
        assert logic.limited(reason).verdict.text == texts.REASONS[reason]
    assert logic.limited('something_new').verdict.text == texts.REASONS[NOT_SUPPORTED]


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data, monkeypatch):
    real = logic.run
    monkeypatch.setattr(logic, 'run', lambda system, **kwargs: real(system, sleep=lambda s: None, **kwargs))
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.LanDevicesPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finished(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.scan_button.isEnabled(),
                    timeout=5000)


def cells(page):
    return [[page.table.item(r, c).text() for c in range(page.table.columnCount())] for r in range(page.table.rowCount())]


def test_nothing_is_scanned_until_scan_is_clicked(qtbot, make_page):
    system = Home()
    page = make_page(system)
    page.show()
    assert page.job is None and system.greeted == [] and page.table.rowCount() == 0 and page.header.isHidden()
    assert page.state.kind == 'empty' and page.state.title.text() == texts.EMPTY_TITLE
    assert page.state.sentence.text() == texts.INTRO


def test_scan_fills_the_table_and_the_verdict(qtbot, make_page, in_language):
    page = make_page(Home())
    page.show()
    page.scan_button.click()
    finished(qtbot, page)
    assert page.table.rowCount() == 6 and not page.header.isHidden() and page.state.kind != 'loading'
    assert page.header.status == Status.GOOD and page.state.kind != 'empty' and not page.table.isHidden()
    assert page.cancel_button.isHidden() and '{' not in page.verdict.text() + page.note.text()
    assert cells(page)[0][1] == '192.168.0.1' and cells(page)[0][3] == texts.ROLES['router']


def test_addresses_sort_as_numbers(qtbot, make_page):
    page = make_page(Home())
    page.show()
    page.scan_button.click()
    finished(qtbot, page)
    page.table.sortItems(1, ui.Qt.SortOrder.DescendingOrder)
    assert [row[1] for row in cells(page)][:3] == ['192.168.0.77', '192.168.0.20', '192.168.0.10']


def test_a_limited_scan_shows_the_badge_and_reason(qtbot, make_page):
    page = make_page(Home(touch_answer=Unavailable(LOCAL_NETWORK)))
    page.show()
    page.scan_button.click()
    finished(qtbot, page)
    assert page.header.status == Status.LIMITED and 'Mac' in page.verdict.text() + page.note.text() and page.table.rowCount() == 0
    assert page.table.isHidden()
    assert 'Local Network' in page.note.text() and not page.note.isHidden()


def test_a_scan_that_breaks_shows_a_plain_message(qtbot, make_page, monkeypatch):
    def broken(system, **kwargs):
        raise RuntimeError('boom')
    page = make_page(Home())
    monkeypatch.setattr(logic, 'run', broken)
    page.show()
    page.scan_button.click()
    finished(qtbot, page)
    assert page.state.kind == 'error' and page.header.isHidden() and page.scan_button.isEnabled()
    assert texts.TRY_AGAIN in page.scan_button.text()


def test_cancel_on_the_page_ends_without_a_result(qtbot, make_page, monkeypatch):
    def slow(system, *, check, progress, **kwargs):
        while True:
            check()
            time.sleep(0.01)
    page = make_page(Home())
    monkeypatch.setattr(logic, 'run', slow)
    page.show()
    page.scan_button.click()
    assert not page.cancel_button.isHidden()
    page.cancel_button.click()
    finished(qtbot, page)
    assert page.header.isHidden() and page.state.kind == 'empty' and page.state.kind != 'loading'


def test_a_long_limited_verdict_keeps_its_full_height_in_a_short_window(qtbot, make_page):
    from core.verdict import Verdict
    page = make_page(BasePlatform())
    page.show_result(logic.Result(Verdict(Status.LIMITED, texts.REASONS[LOCAL_NETWORK]), texts.HELP[LOCAL_NETWORK], ()))
    page.resize(520, 380)                                   # about the smallest window, minus the sidebar
    page.show()
    qtbot.waitUntil(lambda: page.verdict.isVisible())
    for words in (page.verdict, page.note):                # the page scrolls instead of cutting the words off
        assert words.height() >= words.heightForWidth(words.width())


# ----- devices that left a while ago (stale neighbour entries) -----

class Confirming(Home):
    """A Windows-like table: ``gone`` devices still have an old entry after the hellos, but the computer's re-check
    (``answered=True``, read after CONFIRM_AFTER) no longer lists them."""
    confirms_neighbours = True

    def __init__(self, gone=(), **kwargs):
        super().__init__(**kwargs)
        self.gone = set(gone)
        self.confirm_reads = 0

    def neighbours(self, answered=False):
        found = super().neighbours()
        if not answered:
            return found + [Neighbour(f'192.168.0.{last}', hw(last)) for last in sorted(self.gone)]
        self.confirm_reads += 1
        return found


def test_windows_drops_devices_that_did_not_answer_the_re_check(in_language):
    slept = []
    system = Confirming(gone={33, 34})
    result = logic.run(system, sleep=slept.append, clock=lambda: 0.0)
    addresses = [row.address for row in result.rows]
    assert '192.168.0.33' not in addresses and '192.168.0.34' not in addresses and len(addresses) == 6
    assert system.confirm_reads == 1
    assert texts.NOTE_RECENT not in result.note
    assert sum(slept) >= logic.CONFIRM_AFTER - 0.01                 # waited for the computer's re-check


def test_the_router_stays_even_when_the_re_check_misses_it():
    class RouterQuiet(Confirming):
        def neighbours(self, answered=False):
            found = super().neighbours(answered)
            return [n for n in found if n.address != HOME.gateway] if answered else found
    result = scan(RouterQuiet())
    router = next(row for row in result.rows if row.address == HOME.gateway)
    assert router.hardware == hw(1)


def test_a_failed_re_check_keeps_the_list_and_says_it_may_be_old():
    class Broken(Confirming):
        def neighbours(self, answered=False):
            return Unavailable(NOT_SUPPORTED) if answered else super().neighbours()
    result = scan(Broken(gone={33}))
    assert '192.168.0.33' in [row.address for row in result.rows] and texts.NOTE_RECENT in result.note


def test_a_table_without_states_says_recent_leavers_may_show(in_language):
    result = scan(Home())                                # a Mac: arp keeps entries about 20 minutes
    assert texts.NOTE_ASLEEP in result.note and texts.NOTE_RECENT in result.note


# ----- light / dark: nothing keeps a colour from the mode it was built in (DESIGN.md hard rule) -----

def test_the_page_after_a_light_dark_switch_looks_like_a_fresh_dark_build(qtbot, make_page):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.verdict import Verdict  # noqa: F401 (some builds use it)
    manager = appearance.manager()
    manager.start(QApplication.instance(), None)

    def build():
        page = make_page(Home())
        page.show_result(logic.Result(Verdict(Status.GOOD, '2 devices found.'), 'Asleep ones do not show.', (
            logic.Row('No name', '192.0.2.1', '00:00:5e:00:53:01', 'Your router', 1),
            logic.Row('printer.example', '192.0.2.21', '00:00:5e:00:53:15', '', 21))))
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
