"""Battery: health %, the thresholds, the verdict and rows (made-up BatteryInfo answers, in English and Spanish), and
the page built offscreen with a fake computer."""
from __future__ import annotations

import pytest

from core.platform import (BATTERY_NORMAL, BATTERY_SERVICE, BATTERY_WORN, NEEDS_ADMIN, NO_BATTERY, NOT_SUPPORTED,
                           BatteryInfo, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.battery import logic, texts


def pct(value) -> str:
    """A percentage as the current language writes it: '92%' in English, '92 %' in Spanish (Mexico)."""
    from core import language
    return f'{value}%' if language.current() == language.ENGLISH else f'{value} %'


def battery(full=46000, design=50000, **changes):
    values = dict(percent=76.0, plugged=False, charging=False, seconds_left=8100, design_capacity=design,
                  full_capacity=full, unit='mWh', cycles=312)
    values.update(changes)
    return BatteryInfo(**values)


class Computer(BasePlatform):
    def __init__(self, answer, **kwargs):
        super().__init__(**kwargs)
        self.answer = answer
        self.asked = 0

    def battery(self):
        self.asked += 1
        return self.answer


def rows(report):
    return {row.key: row for row in report.rows}


# ----- health and thresholds -----

@pytest.mark.parametrize('full, status', [(50000, Status.GOOD), (40000, Status.GOOD), (39750, Status.GOOD),
                                          (39700, Status.WARNING), (30000, Status.WARNING), (29700, Status.CRITICAL),
                                          (20000, Status.CRITICAL)])
def test_thresholds_80_and_60_percent_of_the_original_capacity(full, status):
    assert logic.judge(battery(full)).verdict.status == status


def test_healthy_verdict_comes_first_with_the_numbers_underneath(in_language):
    report = logic.judge(battery())
    assert report.verdict == logic.Verdict(Status.GOOD, texts.HEALTHY.format(percent=92))
    assert pct(92) in report.verdict.text and not report.note
    health = rows(report)['health']
    assert (health.value, health.percent, health.status) == (pct(92), 92.0, Status.GOOD)
    assert '46,000' in health.detail and '50,000' in health.detail and 'mWh' in health.detail
    assert rows(report)['cycles'].value == '312'
    assert [row.key for row in report.rows] == ['health', 'cycles', 'charge', 'time']


def test_worn_battery_suggests_replacing_it(in_language):
    report = logic.judge(battery(34000))
    assert report.verdict == logic.Verdict(Status.WARNING, texts.WORN.format(percent=68))
    assert rows(report)['health'].status == Status.WARNING


def test_worn_out_battery_is_critical(in_language):
    assert logic.judge(battery(25000)).verdict == logic.Verdict(Status.CRITICAL, texts.WORN_OUT.format(percent=50))


def test_service_recommended_by_the_system_is_never_good(in_language):
    report = logic.judge(battery(4335, 4563, unit='mAh', condition=BATTERY_SERVICE, os_health=88.0))
    assert report.verdict == logic.Verdict(Status.WARNING, texts.OS_SERVICE.format(percent=88))
    assert texts.SYSTEM_SAYS['service'] in rows(report)['health'].detail
    worse = logic.judge(battery(2500, 4563, unit='mAh', condition=BATTERY_SERVICE, os_health=55.0))
    assert worse.verdict.status == Status.CRITICAL and '55' in worse.verdict.text


def test_system_says_worn_while_the_numbers_look_fine(in_language):
    report = logic.judge(battery(condition=BATTERY_WORN))
    assert report.verdict == logic.Verdict(Status.WARNING, texts.OS_WORN.format(percent=92))


def test_the_systems_own_maximum_capacity_wins_on_a_mac(in_language):
    report = logic.judge(battery(4290, 4563, unit='mAh', condition=BATTERY_NORMAL, os_health=95.0))
    assert report.verdict.text == texts.HEALTHY.format(percent=95)
    detail = rows(report)['health'].detail
    assert texts.SYSTEM_SHOWS.format(percent=95) in detail and texts.SYSTEM_SAYS['normal'] in detail


def test_a_battery_above_its_rating_reads_100_percent_in_the_verdict():
    report = logic.judge(battery(51500))
    assert report.verdict.text == texts.HEALTHY.format(percent=100) and rows(report)['health'].percent == 100.0


def test_relative_capacities(in_language):
    detail = rows(logic.judge(battery(87, 100, unit='')))['health'].detail
    assert detail == texts.HOLDS_RELATIVE.format(full='87', design='100')


# ----- missing parts -----

def test_no_battery_is_a_plain_limited_fact(in_language):
    report = logic.judge(Unavailable(NO_BATTERY))
    assert report.verdict == logic.Verdict(Status.LIMITED, texts.NO_BATTERY)
    assert report.note == texts.NO_BATTERY_NOTE and report.rows == ()


@pytest.mark.parametrize('reason', [NOT_SUPPORTED, NEEDS_ADMIN, 'something_new'])
def test_unreadable_battery_says_why(in_language, reason):
    report = logic.judge(Unavailable(reason))
    assert report.verdict.status == Status.LIMITED and report.note and report.rows == ()


@pytest.mark.parametrize('reason', [NOT_SUPPORTED, NEEDS_ADMIN])
def test_charge_without_capacities_is_limited_with_the_reason(in_language, reason):
    info = BatteryInfo(percent=40.0, plugged=True, charging=True, details=Unavailable(reason))
    report = logic.judge(info)
    assert report.verdict == logic.Verdict(Status.LIMITED, texts.HEALTH_UNKNOWN)
    assert report.note == texts.REASONS[reason]
    found = rows(report)
    assert found['health'].value == texts.NOT_REPORTED and found['health'].status == Status.LIMITED
    assert (found['charge'].value, found['charge'].detail) == (pct(40), texts.PLUGGED_CHARGING)
    assert (found['cycles'].value, found['cycles'].detail) == (texts.NOT_REPORTED, texts.CYCLES_UNKNOWN)
    assert (found['time'].value, found['time'].detail) == (texts.NOT_REPORTED, texts.TIME_PLUGGED)


def test_service_without_numbers_still_warns(in_language):
    report = logic.judge(BatteryInfo(percent=50.0, condition=BATTERY_SERVICE, details=Unavailable(NOT_SUPPORTED)))
    assert report.verdict == logic.Verdict(Status.WARNING, texts.OS_SERVICE_NO_NUMBER) and not report.note


# ----- charge and time -----

@pytest.mark.parametrize('plugged, charging, words', [(True, True, 'PLUGGED_CHARGING'),
                                                      (True, False, 'PLUGGED_NOT_CHARGING'),
                                                      (True, None, 'PLUGGED'), (False, None, 'ON_BATTERY')])
def test_charger_words(in_language, plugged, charging, words):
    assert rows(logic.judge(battery(plugged=plugged, charging=charging)))['charge'].detail == getattr(texts, words)


@pytest.mark.parametrize('seconds, words', [(8100, '2 h 15 min'), (3600, '1 h 0 min'), (60, '1 minute'),
                                            (20, '1 minute'), (2700, '45 minutes')])
def test_time_left_in_words(seconds, words):
    time = rows(logic.judge(battery(seconds_left=seconds)))['time']
    assert (time.value, time.detail) == (words, texts.TIME_ESTIMATE)


def test_on_battery_without_an_estimate_yet():
    assert rows(logic.judge(battery(seconds_left=None)))['time'].detail == texts.TIME_NONE


def test_every_text_is_filled_in(in_language):
    for answer in (battery(), battery(30000, condition=BATTERY_WORN), Unavailable(NO_BATTERY),
                   BatteryInfo(details=Unavailable(NEEDS_ADMIN)), battery(condition=BATTERY_SERVICE, os_health=70.0)):
        report = logic.read(Computer(answer))
        assert report.verdict.text and '{' not in report.verdict.text + report.note
        assert all('{' not in row.value + row.detail for row in report.rows)


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.battery import ui
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.BatteryPage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finished(qtbot, page):
    qtbot.waitUntil(lambda: page.report is not None and page.refresh_button.isEnabled(), timeout=5000)


def test_nothing_is_read_until_the_page_is_shown(qtbot, make_page):
    system = Computer(battery())
    page = make_page(system)
    assert page.job is None and system.asked == 0


def test_page_shows_the_verdict_and_rows(qtbot, make_page, in_language):
    page = make_page(Computer(battery(34000)))
    page.show()
    assert page.state.kind == 'loading' and not page.state.isHidden()     # the first reading: title + thin bar
    finished(qtbot, page)
    assert page.state.isHidden() and page.busy.isHidden() and not page.header.isHidden()
    assert page.header.sentence.text() == texts.WORN.format(percent=68) and page.header.status == Status.WARNING
    assert page.header.meta.text().startswith(texts.CHECKED_AT.split('{')[0])
    health = page.rows['health']
    assert health.result.text() == pct(68) and health.badge.status == Status.WARNING
    assert health.strip is not None and health.strip.value == 68.0 and health.strip.band_low == logic.GOOD_FROM
    assert page.rows['time'].result.text() == '2 h 15 min' and page.rows['time'].badge is None
    assert page.rows['time'].strip is None and page.limited.isHidden()


def test_unknown_health_is_limited_with_the_reason_in_the_limited_note(qtbot, make_page, in_language):
    page = make_page(Computer(battery(full=None, design=None, details=Unavailable(NEEDS_ADMIN))))
    page.show()
    finished(qtbot, page)
    assert page.rows['health'].badge.status == Status.LIMITED and page.rows['health'].strip is None
    assert not page.limited.isHidden() and page.limited.message.text() == texts.REASONS[NEEDS_ADMIN]


def test_page_on_a_computer_without_a_battery_is_a_calm_fact(qtbot, make_page, in_language):
    page = make_page(Computer(Unavailable(NO_BATTERY)))
    page.show()
    finished(qtbot, page)
    assert page.state.kind == 'empty' and page.header.isHidden() and page.body.isHidden()
    assert page.state.title.text() == texts.NO_BATTERY and page.state.sentence.text() == texts.NO_BATTERY_NOTE
    assert page.state.icon.isHidden() and page.state.action is None      # a calm fact: no status shape, no action
    page.refresh_button.click() if page.refresh_button.isVisible() else page.refresh()
    assert page.state.kind == 'empty'                         # reading again does not flash the loading state


def test_refresh_and_showing_again_read_again(qtbot, make_page):
    system = Computer(battery())
    page = make_page(system)
    page.show()
    finished(qtbot, page)
    system.answer = battery(percent=40.0)
    page.refresh_button.click()
    assert page.state.isHidden() and not page.busy.isHidden()    # the old result stays while it reads again
    qtbot.waitUntil(lambda: page.rows['charge'].result.text() == pct(40), timeout=5000)
    page.hide()
    page.show()
    qtbot.waitUntil(lambda: system.asked == 3 and page.refresh_button.isEnabled(), timeout=5000)


def test_a_failing_read_is_the_error_state_with_try_again(qtbot, make_page, in_language):
    class Broken(BasePlatform):
        def battery(self):
            raise RuntimeError('driver went away')
    page = make_page(Broken())
    page.show()
    qtbot.waitUntil(lambda: page.failed and page.try_button.isEnabled(), timeout=5000)
    assert page.state.kind == 'error' and page.state.title.text() == texts.FAILED_TITLE
    assert 'driver went away' in page.state.sentence.text() and page.state.action is page.try_button
    assert page.try_button.text().strip() == texts.TRY_AGAIN and page.header.isHidden()


def test_after_a_light_dark_switch_the_page_looks_exactly_like_a_fresh_build(qtbot, make_page, qapp):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    appearance.manager().start(qapp, None)
    report = logic.judge(battery(34000), checked='14:32')

    def build():
        page = make_page(Computer(battery()))
        page.refresh = lambda: None                           # no real reading: the made-up report only
        page.resize(1000, 600)
        page.show_report(report)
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


# ----- the daily history (M8 integration) -----

class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


DAY = 86400
NOON = 400 * DAY + 12 * 3600


def test_the_first_reading_of_each_day_is_saved(tmp_path):
    from core.history import BatteryRow, History
    saved = History(tmp_path / 'h.db', clock=Clock(NOON + 2 * DAY))
    logic.read(Computer(battery()), saved, now=NOON)
    logic.read(Computer(battery(full=40000, cycles=313)), saved, now=NOON + 600)      # later the same day: kept out
    logic.read(Computer(battery(full=45000, cycles=None)), saved, now=NOON + DAY)
    assert saved.battery() == [BatteryRow(NOON, 92.0, 312), BatteryRow(NOON + DAY, 90.0, None)]


@pytest.mark.parametrize('answer', [Unavailable(NO_BATTERY), Unavailable(NOT_SUPPORTED),
                                    battery(full=None, design=None, cycles=None)])
def test_nothing_is_saved_without_a_battery_or_numbers(tmp_path, answer):
    from core.history import History
    saved = History(tmp_path / 'h.db', clock=Clock(NOON))
    logic.read(Computer(answer), saved, now=NOON)
    assert saved.battery() == []


def test_old_days_go_with_the_history_length(tmp_path):
    from core.history import History
    saved = History(tmp_path / 'h.db', clock=Clock(NOON))
    logic.read(Computer(battery()), saved, now=NOON - 400 * DAY)
    logic.read(Computer(battery()), saved, now=NOON, keep_days=365)
    assert [row.time for row in saved.battery()] == [NOON]


def test_a_broken_history_never_hides_the_battery(tmp_path, in_language):
    from core.history import History
    broken = tmp_path / 'h.db'
    broken.write_bytes(b'this is not a database' * 50)
    report = logic.read(Computer(battery()), History(broken), now=NOON)
    assert report.verdict.status == Status.GOOD and report.not_saved.startswith(texts.NOT_SAVED.split('(')[0])
    assert not report.note


def test_the_systems_own_maximum_capacity_is_the_health_and_the_raw_ratio_stays_a_detail(in_language):
    """Mac: ioreg says 4100 of 4563 (90 %) but System Settings shows 84 %: the page shows 84 %, like Settings."""
    report = logic.judge(battery(4100, 4563, unit='mAh', condition=BATTERY_NORMAL, os_health=84.0))
    health = rows(report)['health']
    assert health.value == pct(84) and health.percent == 84.0
    assert '4,100' in health.detail and '4,563' in health.detail
    assert report.verdict.text == texts.HEALTHY.format(percent=84)
