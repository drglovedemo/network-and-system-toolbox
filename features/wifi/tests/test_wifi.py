"""The Wi-Fi tool: its verdicts (weak signal, crowded channel, fine, no Wi-Fi, limited) and its page, with a fake
platform. No real Wi-Fi is read or scanned."""
from __future__ import annotations

import pytest

from core.platform import (BAND_2_4, BAND_5, BAND_6, NO_WIFI, NOT_SUPPORTED, WIFI_LOCATION, Unavailable, WifiDetails,
                           WifiLink, WifiNetwork)
from core.platform.common import BasePlatform
from core.verdict import Status
from core.widgets import RangeStrip
from core.widgets import split_verdict as core_split
from features.wifi import logic, texts


def link(signal=80, rssi=-60, rate=866.7, channel=36, band=BAND_5):
    return WifiDetails(WifiLink(signal, rssi, rate), channel, band)


def net(channel, band=BAND_5, rssi=-70, current=False):
    return WifiNetwork(channel, band, rssi, current)


def row(snapshot, key):
    return next(r for r in snapshot.rows if r.key == key)


# ----- the signal -----

@pytest.mark.parametrize('signal, status', [(100, Status.GOOD), (40, Status.GOOD), (39, Status.WARNING),
                                            (20, Status.WARNING), (19, Status.CRITICAL), (0, Status.CRITICAL),
                                            (None, Status.LIMITED)])
def test_signal_thresholds(signal, status):
    assert logic.signal_status(signal) == status


def test_good_signal_before_any_scan_invites_a_scan():
    found = logic.judge(link(), None)
    assert found.verdict.status == Status.GOOD
    assert found.verdict.text == texts.GOOD_SIGNAL.format(signal=80)
    assert found.advice == '' and found.channels == () and not found.scanned
    assert [r.key for r in found.rows] == ['signal', 'channel', 'rate']
    assert row(found, 'channel').value == '36' and texts.SCAN_TO_CHECK in row(found, 'channel').detail
    assert row(found, 'channel').verdict is None
    assert row(found, 'signal').value == '80%' and '-60 dBm' in row(found, 'signal').detail
    assert row(found, 'rate').value == '867 Mbps'


def test_weak_signal_verdict_and_advice(in_language):
    found = logic.judge(link(signal=30, rssi=-85), None)
    assert found.verdict.status == Status.WARNING
    assert found.verdict.text == texts.WEAK.format(signal=30)
    assert found.advice == texts.ADVICE_SIGNAL
    assert row(found, 'signal').verdict.status == Status.WARNING


def test_very_weak_signal_is_critical():
    found = logic.judge(link(signal=12, rssi=-94), ())
    assert found.verdict.status == Status.CRITICAL
    assert found.verdict.text == texts.VERY_WEAK.format(signal=12)


def test_a_signal_that_is_not_reported_is_limited():
    found = logic.judge(WifiDetails(WifiLink(None, None, 300.0), 36, BAND_5), None)
    assert found.verdict.status == Status.LIMITED and found.verdict.text == texts.SIGNAL_NOT_REPORTED


# ----- the channel -----

CROWDED_5 = (net(36, current=True, rssi=-60), net(36), net(36, rssi=-80), net(36, rssi=-82), net(36, rssi=-90),
             net(44, rssi=-75), net(6, BAND_2_4))


def test_crowded_5ghz_channel_names_the_count_and_a_quieter_channel(in_language):
    found = logic.judge(link(), CROWDED_5)
    assert found.verdict.status == Status.WARNING
    # -90 dBm is too weak to matter; -82 just counts: 3 others
    assert found.verdict.text == texts.CROWDED.format(count=3, channel=36, band=texts.BAND.format(band=BAND_5))
    assert found.advice == texts.ADVICE_CROWDED.format(channel=40)
    assert row(found, 'channel').verdict.status == Status.WARNING
    assert row(found, 'nearby').value == '6'


def test_crowded_2_4ghz_counts_overlapping_channels_and_suggests_5ghz_or_a_free_channel():
    nets = (net(6, BAND_2_4, -50, current=True), net(6, BAND_2_4), net(4, BAND_2_4), net(9, BAND_2_4),
            net(11, BAND_2_4, -60), net(1, BAND_2_4, -95))
    found = logic.judge(link(channel=6, band=BAND_2_4), nets)
    assert found.verdict.status == Status.WARNING
    assert texts.CROWDED.format(count=3, channel=6, band='2.4 GHz') == found.verdict.text
    assert found.advice == texts.ADVICE_CROWDED_2_4.format(channel=1)
    assert [(c.channel, c.yours, c.overlaps) for c in found.channels] == [
        (1, False, False), (4, False, True), (6, True, False), (9, False, True), (11, False, False)]


def test_when_every_channel_is_busy_the_advice_says_so():
    nets = tuple(net(ch, BAND_2_4) for ch in (1, 1, 1, 6, 6, 6, 11, 11, 11)) + (net(6, BAND_2_4, -50, current=True),)
    assert logic.judge(link(channel=6, band=BAND_2_4), nets).advice == texts.ADVICE_CROWDED_2_4_ANY
    nets = tuple(net(ch) for ch in (36, 40, 44, 48, 149, 153, 157, 161) for _ in range(3))
    assert logic.judge(link(), nets).advice == texts.ADVICE_CROWDED_ANY


def test_a_6ghz_channel_gets_no_channel_suggestion():
    nets = (net(5, BAND_6), net(5, BAND_6), net(5, BAND_6))
    assert logic.judge(link(channel=5, band=BAND_6), nets).advice == texts.ADVICE_CROWDED_ANY


def test_fine_signal_and_quiet_channel(in_language):
    nets = (net(36, current=True), net(36, rssi=-88), net(149), net(6, BAND_2_4))
    found = logic.judge(link(), nets)
    assert found.verdict.status == Status.GOOD
    assert found.verdict.text == texts.ALL_GOOD.format(signal=80)
    assert row(found, 'channel').verdict.status == Status.GOOD
    assert found.channels[0] == logic.ChannelRow(BAND_2_4, 6, 1, -70)
    assert found.channels[1] == logic.ChannelRow(BAND_5, 36, 1, -88, yours=True)


def test_weak_signal_and_crowded_channel_lead_with_the_worst_and_give_both_tips():
    found = logic.judge(link(signal=15, rssi=-93), CROWDED_5)
    assert found.verdict.status == Status.CRITICAL
    assert found.verdict.text.startswith(texts.VERY_WEAK.format(signal=15))
    assert found.verdict.text.endswith(texts.ALSO_CROWDED)
    assert texts.ADVICE_SIGNAL in found.advice and texts.ADVICE_CROWDED.format(channel=40) in found.advice


def test_a_scan_that_hears_nothing():
    found = logic.judge(link(), ())
    assert found.channels == () and row(found, 'nearby').detail == texts.NONE_HEARD
    assert found.verdict.status == Status.GOOD


def test_an_unknown_channel_skips_the_crowding_check():
    found = logic.judge(WifiDetails(WifiLink(80, -60, 400.0)), CROWDED_5)
    assert found.verdict.text == texts.GOOD_SIGNAL_UNCHECKED.format(signal=80)      # scanned: no "Click Scan"
    assert row(found, 'channel').value == texts.NOT_READ


# ----- no Wi-Fi and limited -----

def test_no_wifi(in_language):
    found = logic.judge(Unavailable(NO_WIFI), None)
    assert found.verdict.status == Status.LIMITED and found.verdict.text == texts.NOT_ON_WIFI
    assert [r.key for r in found.rows] == ['signal']


def test_mac_location_advice_is_true_whether_or_not_the_app_is_listed(in_language):
    # the app never asks macOS for Location itself, so it may not be listed under Location Services
    found = logic.judge(Unavailable(WIFI_LOCATION), None, 'mac')
    assert found.verdict.status == Status.LIMITED and found.verdict.text == texts.LOCATION_MAC
    assert 'mac' not in texts.LOCATION_WHERE


@pytest.mark.parametrize('system, where', [('windows', 'windows'), ('other', 'other'), ('', 'other')])
def test_location_refused_is_limited_and_says_where_to_allow_it(in_language, system, where):
    found = logic.judge(Unavailable(WIFI_LOCATION), None, system)
    assert found.verdict.status == Status.LIMITED
    assert texts.LOCATION_WHERE[where] in found.verdict.text
    assert row(found, 'signal').verdict.text == texts.SEE_ABOVE


def test_a_scan_refused_keeps_the_link_verdict_and_marks_the_channel_limited():
    found = logic.judge(link(), Unavailable(WIFI_LOCATION), 'windows')
    assert found.verdict.status == Status.GOOD
    channel = row(found, 'channel')
    assert channel.verdict.status == Status.LIMITED and texts.LOCATION_WHERE['windows'] in channel.verdict.text
    assert found.scanned and found.channels == ()
    # the headline does not invite another Scan: it says the crowding could not be checked
    assert found.verdict.text == texts.GOOD_SIGNAL_UNCHECKED.format(signal=80)
    assert found.verdict.text != texts.GOOD_SIGNAL.format(signal=80)


def test_a_platform_without_the_questions_is_not_supported():
    class Old(BasePlatform):
        name = 'other'
    old = Old(ps=object())
    assert logic.read(old) == Unavailable(NOT_SUPPORTED)
    assert logic.scan(old) == Unavailable(NOT_SUPPORTED)
    found = logic.judge(logic.read(old), logic.scan(old))
    assert found.verdict.text == texts.REASONS['not_supported']


def test_strength_words():
    assert logic.strength_words(-67) == texts.STRENGTH.format(rssi=-67, signal=66)
    assert logic.strength_words(None) == texts.NOT_READ


# ----- the page -----

class FakeSystem:
    name = 'windows'

    def __init__(self, details, scanned=()):
        self.details, self.scanned = details, scanned
        self.reads = self.scans = 0

    def wifi_details(self):
        self.reads += 1
        return self.details

    def wifi_scan(self):
        self.scans += 1
        return self.scanned


@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.wifi import ui
    pages = []

    def make(system):
        page = ui.WifiPage(Context(isolated_data, JobManager(), system))
        qtbot.addWidget(page)
        pages.append(page)
        return page
    yield make
    for page in pages:
        page.stop()


def shown(qtbot, page):
    page.show()
    qtbot.waitUntil(lambda: page.snapshot is not None, timeout=5000)


def test_the_feature_spec():
    from features.wifi import feature
    assert feature.ID == 'wifi' and feature.title() == texts.TITLE


def test_the_page_reads_only_once_shown_and_never_scans_by_itself(qtbot, make_page):
    system = FakeSystem(link())
    page = make_page(system)
    qtbot.wait(50)
    assert system.reads == 0
    shown(qtbot, page)
    assert system.reads >= 1 and system.scans == 0
    assert page.snapshot.verdict.text == texts.GOOD_SIGNAL.format(signal=80)
    assert page.verdict.text() == core_split(texts.GOOD_SIGNAL.format(signal=80))[0]
    assert page.hint.isVisibleTo(page) and not page.table.isVisibleTo(page) and page.state.isHidden()
    assert len(page.findChildren(RangeStrip)) == 1                     # the signal against its healthy range
    page.hide()
    assert not page.ticker.running


def test_scan_fills_the_channel_table(qtbot, make_page, in_language):
    system = FakeSystem(link(), CROWDED_5)
    page = make_page(system)
    shown(qtbot, page)
    page.scan_button.click()
    qtbot.waitUntil(lambda: page.scan_button.isEnabled() and page.scanned is not None, timeout=5000)
    assert system.scans == 1
    assert page.table.isVisibleTo(page) and not page.hint.isVisibleTo(page)
    cells = [[page.table.item(r, c).text() for c in range(page.table.columnCount())] for r in range(page.table.rowCount())]
    assert [texts.BAND.format(band=BAND_2_4), '6', '1', logic.strength_words(-70), ''] in cells
    assert [texts.BAND.format(band=BAND_5), '36', '4', logic.strength_words(-70), texts.YOUR_CHANNEL] in cells
    assert page.snapshot.verdict.text.startswith(texts.CROWDED.format(count=3, channel=36, band='5 GHz')[:20])
    assert page.header.status == Status.WARNING
    assert page.advice.isVisibleTo(page)


@pytest.mark.parametrize('details', [Unavailable(NO_WIFI), Unavailable(WIFI_LOCATION), link(signal=25, rssi=-88)])
def test_the_page_builds_for_every_state_in_both_languages(qtbot, make_page, in_language, details):
    page = make_page(FakeSystem(details, Unavailable(WIFI_LOCATION)))
    shown(qtbot, page)
    assert page.status.isVisibleTo(page) and page.verdict.text()
    page.scan_button.click()
    qtbot.waitUntil(lambda: page.scan_button.isEnabled() and page.scanned is not None, timeout=5000)
    assert not page.table.isVisibleTo(page)


def test_a_reading_that_breaks_shows_a_plain_message(qtbot, make_page):
    class Broken(FakeSystem):
        def wifi_details(self):
            raise OSError('boom')
    page = make_page(Broken(None))
    page.show()
    qtbot.waitUntil(lambda: page.state.kind == 'error', timeout=5000)
    assert texts.READ_FAILED.startswith(page.state.title.text()) and page.state.isVisibleTo(page)


@pytest.mark.parametrize('seconds, interval', [(0.01, 5.0), (1.0, 5.0), (2.0, 10.0), (3.0, 15.0), (20.0, 30.0)])
def test_slow_readings_space_the_next_ones_out(seconds, interval):
    assert logic.next_interval(seconds) == interval          # a Mac's 1-3 s system_profiler is not run most of the time


def test_the_page_waits_longer_after_a_slow_reading(qtbot, make_page):
    clock = iter([100.0, 103.0, 200.0, 200.01])               # the first reading takes 3 s, the second is quick
    page = make_page(FakeSystem(link()))
    page.clock = lambda: next(clock)
    page._read()
    assert page.ticker.interval == 15.0
    page._read()
    assert page.ticker.interval == logic.INTERVAL


def test_a_long_verdict_keeps_its_full_height_in_a_short_window(qtbot, make_page):
    page = make_page(FakeSystem(Unavailable(WIFI_LOCATION)))
    page.resize(520, 380)
    shown(qtbot, page)
    page.hide()                                             # the ticker stops; the reading stays on the page
    page.show()
    qtbot.waitUntil(lambda: page.verdict.isVisible())

    def full_height():                                      # once the layout has settled (slower on some machines)
        return all(words.height() >= words.heightForWidth(words.width())
                   for words in (page.verdict, page.advice) if words.isVisible())
    qtbot.waitUntil(full_height, timeout=5000)


# ----- your router's own extra networks (guest, smart-home, mesh) -----

def test_your_routers_own_extra_networks_do_not_make_the_channel_crowded(in_language):
    # Windows lists every radio identity: main (ours) + guest + smart-home at the same strength, a mesh point, a neighbour
    nets = (net(36, rssi=-50, current=True), net(36, rssi=-50), net(36, rssi=-52), net(36, rssi=-66),
            net(36, rssi=-75))
    found = logic.judge(link(rssi=-50), nets)
    assert found.verdict.status == Status.GOOD and not found.advice
    assert row(found, 'channel').detail.endswith(texts.SHARED.format(count=2))
    mine = next(c for c in found.channels if c.yours)
    assert (mine.others, mine.own) == (2, 2)
    assert logic.channel_note(mine) == texts.YOUR_CHANNEL_OWN.format(count=2)


def test_a_neighbour_a_bit_weaker_than_yours_still_counts():
    nets = (net(36, rssi=-50, current=True), net(36, rssi=-53), net(36, rssi=-60), net(36, rssi=-70))
    found = logic.judge(link(rssi=-50), nets)
    assert found.verdict.status == Status.WARNING                     # 3 dB away is not your router's own
    assert logic.own_radios(nets) == []


def test_own_networks_need_your_exact_channel_and_band():
    nets = (net(6, BAND_2_4, -50, current=True), net(6, BAND_2_4, -51), net(5, BAND_2_4, -50), net(6, BAND_6, -50))
    assert logic.own_radios(nets) == [net(6, BAND_2_4, -51)]
    assert logic.own_radios((net(6, BAND_2_4, -50),)) == []          # nothing marked as yours: nothing taken out


# ----- the scan gets old when the link moves -----

def test_a_scan_is_outdated_when_the_link_moves_channel_or_band():
    key = logic.link_key(CROWDED_5, link(channel=149))       # the scan's own mark wins over the reading
    assert key == (36, BAND_5)
    assert not logic.scan_outdated(key, link())
    assert logic.scan_outdated(key, link(channel=149))
    assert logic.scan_outdated((1, BAND_2_4), link(channel=1, band=BAND_6))
    assert not logic.scan_outdated(key, Unavailable(NO_WIFI))       # Wi-Fi off: nothing to compare
    assert not logic.scan_outdated(None, link())
    assert logic.link_key(Unavailable(WIFI_LOCATION), link()) == (36, BAND_5)


def test_the_page_drops_a_scan_when_the_link_moves(qtbot, make_page, in_language):
    system = FakeSystem(link(), CROWDED_5)
    page = make_page(system)
    shown(qtbot, page)
    page.scan_button.click()
    qtbot.waitUntil(lambda: page.scan_button.isEnabled() and page.scanned is not None, timeout=5000)
    page.apply_reading(link())                                       # same channel: the scan stays
    assert page.scanned is not None
    page.apply_reading(link(channel=149))                            # roamed to another channel
    assert page.scanned is None and page.message.text() == texts.SCAN_OUTDATED
    assert page.snapshot.verdict.text == texts.GOOD_SIGNAL.format(signal=80)
    assert not page.table.isVisibleTo(page)


def test_a_scan_failure_stays_on_screen_after_the_next_reading(qtbot, make_page):
    class ScanBreaks(FakeSystem):
        def wifi_scan(self):
            raise OSError('driver')
    page = make_page(ScanBreaks(link()))
    shown(qtbot, page)
    page.scan_button.click()
    qtbot.waitUntil(lambda: page.scan_problem.isVisibleTo(page), timeout=5000)
    assert page.scan_problem.text().startswith(texts.SCAN_FAILED.split('(')[0]) and page.scan_button.isEnabled()
    page.apply_reading(link())                                       # the next 5-s reading
    assert page.scan_problem.isVisibleTo(page)


# ----- light / dark: nothing keeps a colour from the mode it was built in (DESIGN.md hard rule) -----

def test_the_page_after_a_light_dark_switch_looks_like_a_fresh_dark_build(qtbot, make_page):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.verdict import Verdict  # noqa: F401 (some builds use it)
    manager = appearance.manager()
    manager.start(QApplication.instance(), None)

    def build():
        page = make_page(FakeSystem(link(signal=30, rssi=-85)))
        page.apply_reading(link(signal=30, rssi=-85))
        page.scanned = CROWDED_5
        page.scan_key = logic.link_key(CROWDED_5, page.details)
        page._show()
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


def test_the_report_survives_every_width_from_narrow_to_wide(qtbot, make_page, in_language):
    """Hiding columns by width must never start a resize loop (it once overflowed the stack in Spanish)."""
    from PySide6.QtWidgets import QApplication
    page = make_page(FakeSystem(link(signal=30, rssi=-85)))
    page.apply_reading(link(signal=30, rssi=-85))
    page.show()
    for width in list(range(420, 1201, 20)) + list(range(1200, 419, -40)):
        page.resize(width, 600)
        QApplication.processEvents()
    assert page.report.rows and page.report.rows[0].strip is not None
