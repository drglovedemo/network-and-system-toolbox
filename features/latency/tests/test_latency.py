"""Latency monitor: the rules and the verdict (which side is bad), sampling with fake pings and a fake clock, the
minute summaries in the history, the page and the targets in Settings."""
from __future__ import annotations

import pytest

from core.history import History
from core.platform import (NO_GATEWAY, NO_PING, PING_TIMEOUT, PING_UNREACHABLE, PingResult, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.latency import logic

OK = lambda ms: PingResult(True, ms)           # noqa: E731
LOST = PingResult(False, None, PING_TIMEOUT)


def pings(*items):
    """OK(ms) for numbers, LOST for None: oldest first."""
    return [LOST if item is None else OK(item) for item in items]


def target(key, items, address='10.0.0.1', reason=None):
    return logic.make_target(key, address, pings(*items), reason)


def steady(key, ms, count=60):
    return target(key, [ms] * count)


# ----- targets -----


def test_a_target_with_too_few_pings_has_no_verdict_yet():
    assert not target(logic.ROUTER, [5, 5, 5]).ready


# ----- the verdict: which side is bad -----

def verdict(router, public):
    return logic.verdict_for(router, public)


def test_everything_fine():
    result = verdict(steady('router', 3), steady('public', 20))
    assert result.status == Status.GOOD and '3.0 ms' in result.text and '20 ms' in result.text


def test_router_down_is_the_home_network_when_the_internet_is_down_too():
    result = verdict(target('router', [5] * 10 + [None] * 5), target('public', [20] * 10 + [None] * 5))
    assert result.status == Status.CRITICAL and result.text == logic.texts.ROUTER_DOWN


def test_router_losing_pings_blames_the_home_network_even_if_the_internet_is_bad_too():
    router = target('router', [3, None] * 15)
    public = target('public', [20, None] * 15)
    result = verdict(router, public)
    assert result.status == Status.CRITICAL and 'home network' in result.text and '50 %' in result.text


def test_slow_router_is_a_warning_about_the_home_network():
    result = verdict(steady('router', 45), steady('public', 20))
    assert result.status == Status.WARNING and 'home network' in result.text and 'pings take 45 ms' in result.text


def test_good_router_and_a_bad_internet_blames_the_provider():
    result = verdict(steady('router', 3), target('public', [20, None] * 15))
    assert result.status == Status.CRITICAL and 'beyond your router' in result.text


def test_good_router_and_internet_down():
    result = verdict(steady('router', 3), target('public', [20] * 10 + [None] * 6))
    assert result.status == Status.CRITICAL and result.text == logic.texts.INTERNET_DOWN


def test_slow_internet_with_a_good_router_is_a_warning_about_the_provider():
    result = verdict(steady('router', 3), steady('public', 150))
    assert result.status == Status.WARNING and 'beyond your router' in result.text


def test_loss_and_slowness_are_both_named():
    items = ([180] * 5 + [None]) * 10
    result = verdict(steady('router', 3), target('public', items))
    assert 'lost' in result.text and 'pings take' in result.text


def test_a_router_that_ignores_pings_while_the_internet_works_is_not_a_problem():
    router, public = target('router', [None] * 30), steady('public', 20)
    assert logic.router_is_silent(router, public)
    result = verdict(router, public)
    assert result.status == Status.GOOD and 'could not be checked' in result.text
    row = logic.row_for(router, silent=True)
    assert row.verdict.status == Status.LIMITED and row.verdict.text == logic.texts.ROUTER_SILENT


def test_unknown_router_with_a_good_internet():
    router = target('router', [], address=None, reason=NO_GATEWAY)
    result = verdict(router, steady('public', 20))
    assert result.status == Status.GOOD and 'could not be checked' in result.text


def test_unknown_router_with_the_internet_down_or_bad():
    router = target('router', [], address=None, reason=NO_GATEWAY)
    assert verdict(router, target('public', [None] * 10)).text == logic.texts.UNSURE_DOWN
    bad = verdict(router, steady('public', 400))
    assert bad.status == Status.CRITICAL and 'cannot tell' in bad.text


def test_no_verdict_until_there_are_enough_pings():
    assert verdict(target('router', [3, 3]), target('public', [20, 20])) is None
    assert verdict(steady('router', 3), target('public', [20])) is None


def test_pings_that_are_not_allowed_are_limited_not_bad():
    nothing = target('public', [], address='1.1.1.1', reason=NO_PING)
    result = verdict(target('router', [], address='10.0.0.1', reason=NO_PING), nothing)
    assert result.status == Status.LIMITED


@pytest.mark.parametrize('router_items, public_items', [([3] * 60, [20] * 60), ([3, None] * 30, [20] * 60),
                                                         ([3] * 60, [20, None] * 30), ([None] * 60, [None] * 60),
                                                         ([3] * 60, [400] * 60), ([60] * 60, [20] * 60)])
def test_every_verdict_and_row_text_formats_in_both_languages(in_language, router_items, public_items):
    router, public = target('router', router_items), target('public', public_items)
    assert logic.verdict_for(router, public).text
    assert logic.row_for(router).value and logic.row_for(public).verdict.text


# ----- sampling with fake pings -----

class Clock:
    def __init__(self, now=1_800_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


class FakeSystem(BasePlatform):
    """Answers set by each test: ``replies[address]`` is a list of PingResult / Unavailable (the last one repeats)."""

    def __init__(self, fake_ps, gateway='192.168.1.1', replies=None, connection='wifi'):
        super().__init__(ps=fake_ps)
        self.gateway, self.replies, self.connection = gateway, replies or {}, connection
        self.asked = []
        self.gateway_calls = 0

    def default_gateway(self):
        self.gateway_calls += 1
        return self.gateway

    def connection_type(self):
        return self.connection

    def ping(self, host, timeout=1.0):
        self.asked.append(host)
        answers = self.replies.get(host, [OK(5.0)])
        return answers.pop(0) if len(answers) > 1 else answers[0]


class FakeSettings(dict):
    def get(self, key, default=None):
        return super().get(key, default)


def monitor(fake_ps, history=None, settings=None, **kwargs):
    clock = Clock()
    system = FakeSystem(fake_ps, **kwargs)
    return logic.Monitor(system, settings if settings is not None else FakeSettings(), history, clock=clock), system, clock


def run(mon, clock, seconds):
    snapshot = None
    for _ in range(seconds):
        clock.now += 1
        snapshot = mon.sample()
    return snapshot


def test_a_healthy_connection_over_a_minute(fake_ps):
    mon, system, clock = monitor(fake_ps, replies={'192.168.1.1': [OK(2.0)], '1.1.1.1': [OK(18.0)]})
    snapshot = run(mon, clock, 10)
    assert snapshot.verdict.status == Status.GOOD
    assert [row.address for row in snapshot.rows] == ['192.168.1.1', '1.1.1.1']
    assert snapshot.connection == 'wifi'
    assert len(snapshot.samples) == 10 and snapshot.samples[-1].router.ms == 2.0
    mon.close()


def test_the_first_seconds_say_nothing_yet(fake_ps):
    mon, system, clock = monitor(fake_ps)
    snapshot = run(mon, clock, 2)
    assert snapshot.verdict is None
    assert all(row.value == logic.texts.MEASURING for row in snapshot.rows)
    mon.close()


def test_an_outage_beyond_the_router_is_found_and_then_over(fake_ps):
    mon, system, clock = monitor(fake_ps, replies={'1.1.1.1': [OK(20.0)] * 20 + [LOST]})
    run(mon, clock, 20)
    snapshot = run(mon, clock, 8)
    assert snapshot.verdict.text == logic.texts.INTERNET_DOWN
    assert snapshot.rows[1].verdict.status == Status.CRITICAL and snapshot.rows[0].verdict.status == Status.GOOD
    mon.close()


def test_typed_targets_are_used_and_a_wrong_one_falls_back(fake_ps):
    mon, system, clock = monitor(fake_ps, settings=FakeSettings(latency_router='10.0.0.254', latency_public='8.8.8.8'))
    run(mon, clock, 2)
    assert set(system.asked) == {'10.0.0.254', '8.8.8.8'} and system.gateway_calls == 0
    mon.close()
    mon, system, clock = monitor(fake_ps, settings=FakeSettings(latency_router='my router', latency_public='nope'))
    run(mon, clock, 2)
    assert set(system.asked) == {'192.168.1.1', logic.DEFAULT_PUBLIC}
    mon.close()


def test_the_router_address_is_asked_again_every_ten_seconds(fake_ps):
    mon, system, clock = monitor(fake_ps)
    run(mon, clock, 25)
    assert system.gateway_calls == 3            # at the start, then after 10 s, then after 20 s
    system.gateway = '192.168.0.1'
    run(mon, clock, 10)
    assert '192.168.0.1' in system.asked
    mon.close()


def test_no_router_is_a_limited_row_and_only_the_internet_is_pinged(fake_ps):
    mon, system, clock = monitor(fake_ps, gateway=Unavailable(NO_GATEWAY))
    snapshot = run(mon, clock, 8)
    assert system.asked and set(system.asked) == {'1.1.1.1'}
    assert snapshot.rows[0].verdict.status == Status.LIMITED and snapshot.rows[0].address == logic.texts.NO_ADDRESS
    assert snapshot.verdict.status == Status.GOOD
    mon.close()


def test_pings_the_system_will_not_send_are_limited(fake_ps):
    mon, system, clock = monitor(fake_ps, replies={'192.168.1.1': [Unavailable(NO_PING)], '1.1.1.1': [Unavailable(NO_PING)]})
    snapshot = run(mon, clock, 8)
    assert snapshot.verdict.status == Status.LIMITED
    assert [row.verdict.status for row in snapshot.rows] == [Status.LIMITED, Status.LIMITED]
    mon.close()


def test_the_timeline_keeps_the_last_hour_only(fake_ps):
    mon, system, clock = monitor(fake_ps)
    snapshot = run(mon, clock, logic.MAX_SAMPLES + 50)
    assert len(snapshot.samples) == logic.MAX_SAMPLES
    mon.close()


# ----- the minute summaries -----

def test_each_finished_minute_is_saved_with_its_connection_type(fake_ps, tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock())
    replies = {'192.168.1.1': [OK(2.0), OK(4.0), LOST, OK(6.0)], '1.1.1.1': [OK(20.0)]}
    mon, system, clock = monitor(fake_ps, history, replies=replies, connection='wired')
    clock.now = 1_800_000_000.0 - (1_800_000_000.0 % 60) + 55          # five seconds before a minute ends
    run(mon, clock, 4)                                                 # four seconds, still inside the minute
    assert history.latency(0, 1e12) == []                              # the minute is still open
    run(mon, clock, 6)
    saved = history.latency(0, 1e12)
    router = next(r for r in saved if r.target == 'router')
    public = next(r for r in saved if r.target == 'public')
    assert (router.sent, router.lost, router.connection, router.address) == (4, 1, 'wired', '192.168.1.1')
    assert router.avg_ms == pytest.approx(4.0) and router.max_ms == 6.0
    assert (public.sent, public.lost, public.avg_ms) == (4, 0, 20.0)
    mon.close()


def test_closing_saves_the_minute_in_progress_once(fake_ps, tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock())
    mon, system, clock = monitor(fake_ps, history)
    run(mon, clock, 3)
    mon.close()
    mon.close()
    saved = history.latency(0, 1e12)
    assert sorted((r.target, r.sent) for r in saved) == [('public', 3), ('router', 3)]


def test_a_minute_with_every_ping_lost_has_no_average(fake_ps, tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock())
    mon, system, clock = monitor(fake_ps, history, replies={'192.168.1.1': [LOST], '1.1.1.1': [LOST]})
    run(mon, clock, 3)
    mon.close()
    assert all(r.lost == r.sent == 3 and r.avg_ms is None and r.max_ms is None for r in history.latency(0, 1e12))


def test_a_history_that_cannot_be_saved_is_reported_and_pinging_goes_on(fake_ps, tmp_path):
    path = tmp_path / 'h.db'
    path.write_bytes(b'not a database' * 100)
    mon, system, clock = monitor(fake_ps, History(path, clock=Clock()))
    run(mon, clock, 3)
    mon.flush()
    snapshot = run(mon, clock, 2)
    assert snapshot.history_problem
    assert len(snapshot.samples) == 5
    mon.close()


def test_old_history_is_deleted_once_a_day_using_the_history_length(fake_ps, tmp_path):
    clock_now = Clock()
    history = History(tmp_path / 'h.db', clock=clock_now)
    from core.history import DAY, LatencyRow
    history.add_latency([LatencyRow(int(clock_now.now - 400 * DAY), 'router', 'x', 'wifi', 60, 0, 1.0, 2.0),
                         LatencyRow(int(clock_now.now - 5 * DAY), 'router', 'x', 'wifi', 60, 0, 1.0, 2.0)])
    mon, system, clock = monitor(fake_ps, history, settings=FakeSettings(history_days=365))
    mon.clock = clock_now
    clock_now.now += 1
    mon.sample()
    assert len(history.latency(0, 1e12)) == 1
    mon.close()


# ----- the page and Settings -----

def test_the_page_shows_a_snapshot_in_both_languages(qtbot, isolated_data, fake_ps, in_language):
    from core.context import Context
    from core.jobs import JobManager
    from features.latency.ui import LatencyPage
    system = FakeSystem(fake_ps)
    page = LatencyPage(Context(isolated_data, JobManager(), system))
    qtbot.addWidget(page)
    mon = logic.Monitor(system, FakeSettings(), None, clock=(clock := Clock()))
    snapshot = run(mon, clock, 12)
    page.apply(snapshot)
    assert page.loading.isHidden() and not page.header.isHidden()
    assert snapshot.verdict.text.startswith(page.header.sentence.text().replace('\u00a0', ' ').rstrip('.'))
    assert page.header.meta.text().startswith(logic.texts.META.format(kind='Wi-Fi')[:12])
    assert set(page.rows) == {'router_delay', 'router_loss', 'public_delay', 'public_loss'}
    assert page.rows['router_delay'].badge.status == Status.GOOD and page.rows['router_delay'].strip is not None
    assert page.rows['router_delay'].note.text() == '192.168.1.1'
    assert page.intro.text() == logic.texts.INTRO
    for index in range(page.range.count()):
        page.range.setCurrentIndex(index)
    assert page.timeline.router.count() == 12
    page.ticker.stop()
    mon.close()


def test_the_page_says_measuring_before_there_is_a_verdict(qtbot, isolated_data, fake_ps):
    from core.context import Context
    from core.jobs import JobManager
    from features.latency.ui import LatencyPage
    page = LatencyPage(Context(isolated_data, JobManager(), FakeSystem(fake_ps)))
    qtbot.addWidget(page)
    mon, system, clock = monitor(fake_ps)
    page.apply(run(mon, clock, 1))
    assert page.header.isHidden() and not page.loading.isHidden() and page.loading_bar.value() == 1
    assert page.rows['public_delay'].badge.isHidden() and not page.rows['public_delay'].checking.isHidden()
    page.show_problem('Boom.')
    assert 'Boom.' in page.problem.message.text()
    mon.close()


def _pinged(*answers):
    """Samples one second apart; each answer is ms, or None for a lost ping (the router is never pinged)."""
    from core.platform import PingResult
    return [logic.Sample(float(n), None, PingResult(True, ms) if ms is not None else PingResult(False))
            for n, ms in enumerate(answers)]


def test_lost_pings_in_a_row_are_one_run_with_a_count():
    samples = _pinged(20, None, None, None, 21, None, 22, None, None)
    assert logic.lost_runs(samples, logic.PUBLIC) == [(1.0, 3.0, 3), (5.0, 5.0, 1), (7.0, 8.0, 2)]
    assert logic.lost_runs(samples, logic.ROUTER) == []


def test_the_timeline_draws_one_marker_per_run_and_counts_the_long_ones(qtbot):
    from features.latency.timeline import Timeline
    chart = Timeline()
    qtbot.addWidget(chart)
    chart.resize(800, 260)
    chart.show_samples(_pinged(20, None, None, None, 21, None, 22, 23))
    assert chart.public_lost.count() == 2 and chart.router_lost.count() == 0
    assert [count for _x, _y, count in chart._runs] == [3]
    assert not chart.band_shown                                     # all under 100 ms: the band would fill it all
    chart.show_samples(_pinged(20, 180, 30))
    assert chart.band_shown and chart.y_axis.max() > 200


def test_readings_judge_delay_and_loss_against_the_shared_thresholds():
    router = steady(logic.ROUTER, 40)
    delay, loss = logic.readings_for(router)
    assert delay.status == Status.WARNING and loss.status == Status.GOOD
    assert (delay.scale.high, delay.scale.band_high) == (logic.ROUTER_DELAY_CRITICAL, logic.ROUTER_DELAY_WARNING)
    assert (loss.scale.high, loss.scale.band_high) == (logic.LOSS_CRITICAL, logic.LOSS_WARNING)
    assert delay.reading == 40 and delay.reason


def test_the_page_follows_a_mode_switch_like_a_fresh_build(qtbot, isolated_data, fake_ps):
    """The chart's baked colours are set again on theme_changed: switched to dark it looks like a fresh dark page."""
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.context import Context
    from core.jobs import JobManager
    from features.latency.ui import LatencyPage
    appearance.manager().start(QApplication.instance(), None)
    mon = logic.Monitor(FakeSystem(fake_ps), FakeSettings(), None, clock=(clock := Clock()))
    snapshot = run(mon, clock, 12)
    mon.close()

    def build():
        page = LatencyPage(Context(isolated_data, JobManager(), FakeSystem(fake_ps)))
        qtbot.addWidget(page)
        page.apply(snapshot)
        page.resize(1000, 900)
        return page

    def grab(page):
        QApplication.processEvents()
        page.grab()
        QApplication.processEvents()
        return page.grab().toImage()
    try:
        appearance.manager().set_choice('light')
        first = build()
        light = grab(first)
        appearance.manager().set_choice('dark')
        assert grab(first) == grab(build()) and grab(first) != light
    finally:
        appearance.manager().set_choice('light')


def test_the_timeline_axis_grows_with_the_highest_delay():
    from features.latency.timeline import top_for
    assert [top_for(ms) for ms in (0, 20, 21, 99, 100, 101, 999, 5000)] == [20, 20, 40, 100, 100, 200, 1000, 1000]


def test_targets_in_settings_are_checked_and_saved(qtbot, isolated_data):
    from core.context import Context
    from features.latency.settings_ui import TargetsSection
    section = TargetsSection(Context(isolated_data, None, None))
    qtbot.addWidget(section)
    section.fields['latency_router'].setText('192.168.50.1')
    section.save('latency_router')
    assert isolated_data.get('latency_router') == '192.168.50.1'
    section.fields['latency_public'].setText('not an address')
    section.save('latency_public')
    assert isolated_data.get('latency_public') == logic.DEFAULT_PUBLIC and 'IPv4' in section.message.text()
    section.fields['latency_public'].setText('')                # empty goes back to the standard server
    section.save('latency_public')
    assert section.fields['latency_public'].text() == logic.DEFAULT_PUBLIC
    section.fields['latency_router'].setText('')                # empty router = automatic
    section.save('latency_router')
    assert isolated_data.get('latency_router') == ''
    section.reset()
    assert isolated_data.get('latency_public') == logic.DEFAULT_PUBLIC
