"""Slow-internet wizard, the rules and a whole run: given these measurements, this verdict. A fake platform (pings,
router, Wi-Fi, DNS servers), fake DNS servers, a fake clock and a fake speed test: nothing here connects to the
network."""
from __future__ import annotations

from pathlib import Path

import dns.resolver
import pytest

from core.checks import dns as dns_checks
from core.checks import ping, speed
from core.errors import Cancelled, HealthError
from core.history import History, SpeedRow
from core.platform import (CONNECTION_OTHER, CONNECTION_UNKNOWN, CONNECTION_WIFI, CONNECTION_WIRED, NO_GATEWAY, NO_PING,
                           NOT_SUPPORTED, PING_TIMEOUT, WIFI_LOCATION, PingResult, Unavailable, WifiLink)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.wizard import logic, texts
from tests.test_checks_dns import fake as fake_dns
from tests.test_checks_speed import FakeJob

OK = lambda ms: PingResult(True, ms)           # noqa: E731
LOST = PingResult(False, None, PING_TIMEOUT)
ROUTER, PUBLIC = '192.168.1.1', '1.1.1.1'
SITE = ['1.1.1.1', '1.0.0.1']
NOW = 1_800_000_000


class Clock:
    """A fake clock; ``sleep`` moves it on."""

    def __init__(self):
        self.now = 100.0
        self.slept = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


class FakeSystem(BasePlatform):
    """Answers like a computer: ``replies[address]`` is the list of ping answers in order (the last one repeats)."""

    def __init__(self, fake_ps, *, kind=CONNECTION_WIRED, gateway=ROUTER, wifi=None, replies=None, dns=(ROUTER,),
                 installed=True, clock=None):
        super().__init__(ps=fake_ps)
        self.kind, self.gateway, self.wifi, self.installed = kind, gateway, wifi, installed
        self.replies = {ROUTER: [OK(1.5)], PUBLIC: [OK(15.0)]} if replies is None else replies
        self.servers = list(dns)
        self.asked: list[str] = []
        self.fake_clock = clock

    def connection_type(self):
        return self.kind

    def default_gateway(self):
        return self.gateway

    def wifi_link(self):
        return self.wifi if self.wifi is not None else Unavailable(NOT_SUPPORTED)

    def ping(self, host, timeout=1.0):
        self.asked.append(host)
        answers = self.replies.get(host, [LOST])
        if isinstance(answers, Unavailable):
            return answers
        number = sum(1 for a in self.asked if a == host) - 1
        answer = answers[min(number, len(answers) - 1)]
        if self.fake_clock is not None:
            self.fake_clock.now += answer.ms / 1000 if answer.ok else timeout
        return answer

    def dns_servers(self):
        return self.servers or Unavailable('no_dns')

    def program_path(self, name):
        return Path('librespeed-cli') if self.installed else None


def speed_test(download=600.0, upload=550.0, ping_ms=12.0, jitter=1.0, connection='wired', fail=None, seen=None):
    """A fake core.checks.speed.run_test: reports progress, saves the row in the history like the real one."""
    def run_test(system, settings, job, history=None):
        if seen is not None:
            seen.append(job)
        job.report(0.0, 'Choosing the nearest server…')
        job.report(50.0, 'Measuring download… 600 Mbps')
        if fail:
            raise fail
        job.report(100.0, 'Measuring upload…')
        row = SpeedRow(NOW, connection, 'Test server', download, upload, ping_ms, jitter)
        if history is not None:
            history.add_speedtest(row)
        return speed.Outcome(row, speed.assess(row))
    return run_test


def wizard(fake_ps, tmp_path, *, settings=None, earlier=(), dns_answers=None, test=None, job=None, rows=None,
           **system):
    clock = Clock()
    fake = FakeSystem(fake_ps, clock=clock, **system)
    history = History(tmp_path / 'history.db', clock=lambda: NOW + 10)
    for row in earlier:
        history.add_speedtest(row)
    answers = dns_answers or {ROUTER: (8.0, SITE), PUBLIC: (9.0, SITE), '8.8.8.8': (12.0, SITE),
                              '9.9.9.9': (14.0, SITE)}
    server, dns_clock = fake_dns(answers)
    job = job or FakeJob()
    result = logic.run(fake, settings, job, on_check=rows.append if rows is not None else None, history=history,
                       speed_test=test or speed_test(), resolver=server.factory, sleep=clock.sleep, clock=clock,
                       dns_clock=dns_clock, now=lambda: NOW + 10)
    return result, fake, job, history


def by_key(result):
    return {check.key: check for check in result.checks}


def earlier_tests(count, download=1000.0, upload=900.0, connection='wired'):
    return [SpeedRow(NOW - (i + 1) * 86400, connection, 'Test server', download, upload, 10.0, 1.0)
            for i in range(count)]


# ----- 1. the connection -----

@pytest.mark.parametrize('kind', [CONNECTION_WIRED, CONNECTION_WIFI, CONNECTION_OTHER])
def test_a_known_kind_of_connection_is_connected(kind):
    row, cause = logic.link_check(kind, ROUTER)
    assert row.verdict.status == Status.GOOD and cause is None
    assert row.verdict.text == texts.CONNECTED[kind] and ROUTER in row.value


def test_no_route_out_at_all_is_not_connected_which_is_a_verdict():
    row, cause = logic.link_check(CONNECTION_UNKNOWN, Unavailable(NO_GATEWAY))
    assert row.verdict.status == Status.CRITICAL
    assert (cause.status, cause.text, cause.advice) == (Status.CRITICAL, texts.NOT_CONNECTED,
                                                         texts.ADVICE_NOT_CONNECTED)


def test_a_computer_that_does_not_say_is_limited_and_the_check_goes_on():
    row, cause = logic.link_check(CONNECTION_UNKNOWN, Unavailable(NOT_SUPPORTED))
    assert row.verdict.status == Status.LIMITED and cause is None


def test_a_vpn_without_a_router_address_still_counts_as_connected():
    row, cause = logic.link_check(CONNECTION_OTHER, Unavailable(NO_GATEWAY))
    assert row.verdict.status == Status.GOOD and cause is None and row.value == texts.NO_ROUTER_ADDRESS


# ----- 1b. the Wi-Fi signal -----

@pytest.mark.parametrize('signal, status', [(100, Status.GOOD), (logic.SIGNAL_WEAK, Status.GOOD),
                                            (logic.SIGNAL_WEAK - 1, Status.WARNING),
                                            (logic.SIGNAL_VERY_WEAK, Status.WARNING),
                                            (logic.SIGNAL_VERY_WEAK - 1, Status.CRITICAL)])
def test_wifi_signal_limits(signal, status):
    assert logic.wifi_check(WifiLink(signal)).verdict.status == status


def test_wifi_row_shows_signal_strength_and_link_speed_only():
    row = logic.wifi_check(WifiLink(78, -61, 866.7))
    assert row.value == 'Signal 78 % (-61 dBm) · link speed 867 Mbps'


def test_hidden_wifi_details_are_limited_with_the_reason():
    row = logic.wifi_check(Unavailable(WIFI_LOCATION))
    assert row.verdict.status == Status.LIMITED and row.verdict.text == texts.REASONS[WIFI_LOCATION]
    assert logic.wifi_check(WifiLink(None, None, 300.0)).verdict.status == Status.LIMITED


# ----- 2 and 3. a series of pings -----

def series(fake_ps, answers, check=None):
    clock = Clock()
    system = FakeSystem(fake_ps, replies={ROUTER: answers}, clock=clock)
    return logic.ping_series(system, ROUTER, check=check, sleep=clock.sleep, clock=clock), clock


def test_sixty_quick_pings_one_every_tenth_of_a_second(fake_ps):
    found, clock = series(fake_ps, [OK(2.0)])
    assert len(found) == logic.PINGS == 60
    assert clock.now == pytest.approx(100.0 + (logic.PINGS - 1) * logic.PING_EVERY + 0.002)


def test_no_answer_at_all_stops_after_five_pings(fake_ps):
    found, _ = series(fake_ps, [LOST])
    assert len(found) == ping.DOWN_AFTER


def test_once_enough_pings_are_lost_to_be_critical_it_stops(fake_ps):
    found, _ = series(fake_ps, [OK(2.0), LOST] * 30)
    assert sum(not p.ok for p in found) == logic.GIVE_UP_LOST == 6 and len(found) == 12
    assert ping.status_for(ping.ROUTER, ping.stats_of(found)) == Status.CRITICAL


def test_pings_the_computer_will_not_send(fake_ps):
    clock = Clock()
    system = FakeSystem(fake_ps, replies={ROUTER: Unavailable(NO_PING)})
    assert logic.ping_series(system, ROUTER, sleep=clock.sleep, clock=clock) == Unavailable(NO_PING)


def test_cancel_stops_the_pings(fake_ps):
    calls = []

    def check():
        calls.append(1)
        if len(calls) > 3:
            raise Cancelled()
    with pytest.raises(Cancelled):
        series(fake_ps, [OK(2.0)], check=check)


# ----- 2 and 3. which side is bad -----

def target(key, items, address=ROUTER):
    return logic.Target(key, address, ping.stats_of(items))


def steady(key, ms, lost=0):
    return target(key, [LOST] * lost + [OK(ms)] * (60 - lost))


def test_router_and_internet_fine():
    router_row, public_row, cause = logic.ping_checks(steady(ping.ROUTER, 2), steady(ping.PUBLIC, 18))
    assert cause is None and router_row.verdict.status == public_row.verdict.status == Status.GOOD
    assert router_row.value == 'Average 2.0 ms · 0 of 60 pings lost'


@pytest.mark.parametrize('router, status, words', [
    (steady(ping.ROUTER, 2, lost=2), Status.WARNING, '3.3 % of pings are lost'),
    (steady(ping.ROUTER, 45), Status.WARNING, 'pings take 45 ms on average'),
    (steady(ping.ROUTER, 120, lost=6), Status.CRITICAL, '10 % of pings are lost and pings take 120 ms')])
def test_a_bad_router_blames_the_home_network(router, status, words):
    cause = logic.router_cause(router, None)
    assert cause.status == status and words in cause.text and 'home network' in cause.text
    assert cause.advice == texts.ADVICE_HOME_WIRED


def test_a_bad_router_on_weak_wifi_names_the_signal():
    cause = logic.router_cause(steady(ping.ROUTER, 2, lost=3), 30)
    assert 'Wi-Fi signal is weak (30 %)' in cause.text and cause.advice == texts.ADVICE_HOME_WIFI


def test_a_router_that_ignores_pings_while_the_internet_works_is_not_a_problem():
    silent = target(ping.ROUTER, [LOST] * 5)
    assert logic.router_cause(silent, None) is None
    router_row, public_row, cause = logic.ping_checks(silent, steady(ping.PUBLIC, 18))
    assert cause is None and router_row.verdict == logic.Verdict(Status.LIMITED, texts.ROUTER_SILENT)
    _, _, cause = logic.ping_checks(silent, steady(ping.PUBLIC, 18), typed=True)
    assert logic.ping_checks(silent, steady(ping.PUBLIC, 18), typed=True)[0].verdict.text == texts.ROUTER_SILENT_TYPED


def test_router_and_internet_both_silent_is_the_home_network():
    silent = target(ping.ROUTER, [LOST] * 5)
    router_row, public_row, cause = logic.ping_checks(silent, target(ping.PUBLIC, [LOST] * 5, PUBLIC))
    assert (cause.status, cause.text) == (Status.CRITICAL, texts.ROUTER_DOWN)
    assert router_row.verdict.status == public_row.verdict.status == Status.CRITICAL


def test_good_router_and_no_internet_is_beyond_the_router():
    _, public_row, cause = logic.ping_checks(steady(ping.ROUTER, 2), target(ping.PUBLIC, [LOST] * 5, PUBLIC))
    assert (cause.status, cause.text, cause.advice) == (Status.CRITICAL, texts.INTERNET_DOWN,
                                                         texts.ADVICE_INTERNET_DOWN)
    assert public_row.verdict.text == texts.NO_ANSWER


@pytest.mark.parametrize('public, status', [(steady(ping.PUBLIC, 120), Status.WARNING),
                                            (steady(ping.PUBLIC, 20, lost=6), Status.CRITICAL)])
def test_good_router_and_a_bad_internet_blames_the_provider(public, status):
    _, _, cause = logic.ping_checks(steady(ping.ROUTER, 2), public)
    assert cause.status == status and 'internet provider' in cause.text and cause.advice == texts.ADVICE_INTERNET_BAD


def test_without_a_router_address_the_internet_decides_alone():
    unknown = logic.Target(ping.ROUTER, None, reason=NO_GATEWAY)
    router_row, _, cause = logic.ping_checks(unknown, target(ping.PUBLIC, [LOST] * 5, PUBLIC))
    assert router_row.verdict == logic.Verdict(Status.LIMITED, texts.REASONS[NO_GATEWAY])
    assert (cause.text, cause.advice) == (texts.UNSURE_DOWN, texts.ADVICE_UNSURE)
    _, _, cause = logic.ping_checks(unknown, steady(ping.PUBLIC, 300))
    assert cause.status == Status.CRITICAL and 'could not be checked' in cause.text
    assert logic.ping_checks(unknown, steady(ping.PUBLIC, 20))[2] is None


def test_no_pings_allowed_means_both_limited_and_no_cause():
    router = logic.Target(ping.ROUTER, ROUTER, reason=NO_PING)
    public = logic.Target(ping.PUBLIC, PUBLIC, reason=NO_PING)
    router_row, public_row, cause = logic.ping_checks(router, public)
    assert cause is None and router_row.verdict.status == public_row.verdict.status == Status.LIMITED


# ----- 4. DNS -----

HOME = dns_checks.Server(ROUTER, '', True)
CF = dns_checks.Server(PUBLIC, 'Cloudflare')


@pytest.mark.parametrize('finding, cause_text, hint', [
    (dns_checks.Finding(dns_checks.GOOD, Status.GOOD, 9.0), None, False),
    (dns_checks.Finding(dns_checks.PUBLIC_ONLY, Status.GOOD), None, False),
    (dns_checks.Finding(dns_checks.SYSTEM_DOWN, Status.CRITICAL), texts.DNS_DOWN, False),
    (dns_checks.Finding(dns_checks.SYSTEM_DIFFERENT, Status.WARNING, 9.0), texts.DNS_DIFFERENT, False),
    (dns_checks.Finding(dns_checks.NONE_ANSWERED, Status.CRITICAL), texts.DNS_NONE, False),
    (dns_checks.Finding(dns_checks.NOT_FOUND, Status.WARNING), texts.DNS_NOT_FOUND, False),
    (dns_checks.Finding(dns_checks.SLOW_EVERYWHERE, Status.WARNING, 150.0), None, True)])
def test_dns_findings(finding, cause_text, hint):
    row, cause, found_hint = logic.dns_check(finding)
    assert row.verdict.status == finding.status and row.verdict.text == texts.DNS_ROWS[finding.kind]
    assert (cause.text if cause else None) == cause_text
    assert (found_hint is not None) == hint


def test_a_slow_dns_names_the_faster_public_one_and_its_address():
    finding = dns_checks.Finding(dns_checks.SYSTEM_SLOW, Status.WARNING, 180.0, CF, 12.0)
    _, cause, _ = logic.dns_check(finding)
    assert '180 ms' in cause.text and 'Cloudflare takes 12 ms' in cause.text
    assert cause.advice == texts.ADVICE_DNS_SLOW.format(name='Cloudflare', address=PUBLIC)


# ----- 5. speed against your usual -----

def row(download=600.0, upload=550.0, connection='wired'):
    return SpeedRow(NOW, connection, 'Test server', download, upload, 12.0, 1.0)


def test_typical_is_the_middle_value_of_the_same_kind_of_connection():
    rows = earlier_tests(3, 100) + [earlier_tests(1, 5000)[0]] + earlier_tests(5, 10, connection='wifi')
    usual = logic.usual_of(rows, 'wired')
    assert (usual.count, usual.download) == (4, 100.0)
    assert logic.usual_of(earlier_tests(2), 'wired') == logic.Usual(2, None, None)


@pytest.mark.parametrize('percent, said', [(29.9, 30), (40.2, 40), (42.6, 45), (1.0, 5)])
def test_about_rounds_to_five(percent, said):
    assert logic.about(percent) == said


def test_about_40_percent_below_your_usual_is_a_warning():
    check, status, said = logic.speed_check(row(600, 550), speed.assess(row(600, 550)),
                                            logic.usual_of(earlier_tests(5), 'wired'))
    assert status == Status.WARNING and check.verdict.status == Status.WARNING
    assert 'Download is about 40 % below your usual (1000 Mbps).' in said
    assert 'Upload is about 40 % below your usual (900 Mbps).' in said
    assert 'Usually 1000 / 900 Mbps (5 tests over cable in the last 90 days)' in check.value


def test_a_speed_like_usual_is_good():
    check, status, said = logic.speed_check(row(900, 800), speed.assess(row(900, 800)),
                                            logic.usual_of(earlier_tests(5), 'wired'))
    assert status == Status.GOOD and said.startswith(texts.AS_USUAL)


@pytest.mark.parametrize('drop, status', [(logic.BELOW_USUAL - 0.1, Status.GOOD), (logic.BELOW_USUAL, Status.WARNING)])
def test_the_below_usual_limit(drop, status):
    download = 1000 * (1 - drop / 100)
    _, found, _ = logic.speed_check(row(download, 900), speed.assess(row(download, 900)),
                                    logic.usual_of(earlier_tests(3), 'wired'))
    assert found == status


def test_too_few_earlier_tests_are_said_and_not_compared():
    check, status, _ = logic.speed_check(row(), speed.assess(row()), logic.Usual(2, None, None))
    assert status == Status.GOOD and 'Not enough earlier tests over cable to compare (2 of 3).' in check.value


# ----- a whole run -----

def test_everything_fine(fake_ps, tmp_path):
    seen = []
    result, system, job, history = wizard(fake_ps, tmp_path, earlier=earlier_tests(4, 620, 560), rows=seen)
    assert result.verdict.status == Status.GOOD
    assert result.verdict.text == texts.ALL_GOOD.format(speed=texts.AS_USUAL)          # short: the row has the rest
    assert 'fine for browsing' in by_key(result)['speed'].verdict.text
    assert result.advice == texts.ADVICE_ALL_GOOD
    assert [c.key for c in result.checks] == ['link', 'router', 'internet', 'dns', 'speed']
    assert all(c.state == logic.DONE for c in result.checks)
    assert [(c.key, c.state) for c in seen][:2] == [('link', logic.RUNNING), ('link', logic.DONE)]
    progress = [p for p, _ in job.reports if p is not None]
    assert progress == sorted(progress) and progress[-1] == 100.0
    assert system.asked.count(ROUTER) == 60 and system.asked.count(PUBLIC) == 60
    assert len(history.speedtests(0)) == 5                      # the wizard's test joins the history
    assert by_key(result)['dns'].value == 'Yours: 8.0 ms · fastest public: Cloudflare 9.0 ms'


def test_not_connected_stops_at_once(fake_ps, tmp_path):
    seen = []
    result, system, _, _ = wizard(fake_ps, tmp_path, kind=CONNECTION_UNKNOWN, gateway=Unavailable(NO_GATEWAY),
                                  test=speed_test(seen=seen))
    assert (result.verdict.status, result.verdict.text) == (Status.CRITICAL, texts.NOT_CONNECTED)
    assert [c.state for c in result.checks] == [logic.DONE] + [logic.SKIPPED] * 4
    assert system.asked == [] and seen == []


def test_a_lossy_router_stops_before_the_internet(fake_ps, tmp_path):
    result, system, _, _ = wizard(fake_ps, tmp_path, replies={ROUTER: [OK(2.0), LOST, OK(2.0)] * 20})
    assert result.verdict.status == Status.CRITICAL and 'home network' in result.verdict.text
    rows = by_key(result)
    assert rows['router'].verdict.status == Status.CRITICAL and rows['internet'].state == logic.SKIPPED
    assert PUBLIC not in system.asked


def test_a_wrong_router_address_in_settings_is_limited_and_the_check_goes_on(fake_ps, tmp_path):
    result, system, _, _ = wizard(fake_ps, tmp_path, settings={ping.ROUTER_KEY: '192.168.99.99'},
                                  earlier=earlier_tests(3, 620, 560))
    rows = by_key(result)
    assert rows['router'].verdict == logic.Verdict(Status.LIMITED, texts.ROUTER_SILENT_TYPED)
    assert system.asked.count('192.168.99.99') == ping.DOWN_AFTER
    assert result.verdict.status == Status.GOOD and rows['speed'].state == logic.DONE
    assert result.verdict.text.startswith('No problem found: the connection, the internet and DNS work; your router '
                                          'could not be checked')


def test_internet_down_beyond_a_good_router(fake_ps, tmp_path):
    result, _, _, _ = wizard(fake_ps, tmp_path, replies={ROUTER: [OK(1.0)], PUBLIC: [LOST]})
    assert result.verdict.text == texts.INTERNET_DOWN
    assert [c.state for c in result.checks][-2:] == [logic.SKIPPED, logic.SKIPPED]


def test_a_dns_that_does_not_answer(fake_ps, tmp_path):
    timeout = dns.resolver.LifetimeTimeout(timeout=2, errors=[])
    result, _, _, _ = wizard(fake_ps, tmp_path, dns_answers={ROUTER: timeout, PUBLIC: (9.0, SITE),
                                                             '8.8.8.8': (9.0, SITE), '9.9.9.9': (9.0, SITE)})
    assert (result.verdict.status, result.verdict.text) == (Status.CRITICAL, texts.DNS_DOWN)
    assert by_key(result)['speed'].state == logic.SKIPPED


def test_a_slow_speed_on_weak_wifi(fake_ps, tmp_path):
    result, _, _, _ = wizard(fake_ps, tmp_path, kind=CONNECTION_WIFI, wifi=WifiLink(30, -85, 72.0),
                             earlier=earlier_tests(5, 100, 20, connection='wifi'),
                             test=speed_test(40.0, 10.0, connection='wifi'))
    assert result.verdict.status == Status.WARNING
    assert 'Download is about 60 % below your usual (100 Mbps).' in result.verdict.text
    assert 'Wi-Fi signal is weak (30 %)' in result.verdict.text and result.advice == texts.ADVICE_SPEED_WIFI
    assert [c.key for c in result.checks] == ['link', 'wifi', 'router', 'internet', 'dns', 'speed']
    assert by_key(result)['wifi'].verdict.status == Status.WARNING


def test_weak_wifi_with_everything_else_fine_is_the_verdict(fake_ps, tmp_path):
    result, _, _, _ = wizard(fake_ps, tmp_path, kind=CONNECTION_WIFI, wifi=WifiLink(35),
                             test=speed_test(connection='wifi'))
    assert (result.verdict.status, result.verdict.text) == (Status.WARNING, texts.WIFI_HINT.format(signal=35))


def test_without_the_speed_program_the_rest_still_gives_a_verdict(fake_ps, tmp_path):
    result, _, _, _ = wizard(fake_ps, tmp_path, installed=False)
    assert (result.verdict.status, result.verdict.text) == (Status.GOOD, texts.ALL_GOOD_NO_SPEED)
    assert result.advice == texts.ADVICE_NO_SPEED
    assert by_key(result)['speed'].verdict == logic.Verdict(Status.LIMITED, texts.SPEED_NOT_INSTALLED)


def test_a_speed_test_that_fails_is_limited_not_fatal(fake_ps, tmp_path):
    result, _, _, _ = wizard(fake_ps, tmp_path, test=speed_test(fail=HealthError('The server went away.')))
    assert result.verdict.text == texts.ALL_GOOD_NO_SPEED and result.advice == texts.ADVICE_SPEED_FAILED
    assert 'The server went away.' in by_key(result)['speed'].verdict.text


def test_the_speed_test_gets_its_own_part_of_the_progress_bar(fake_ps, tmp_path):
    _, _, job, _ = wizard(fake_ps, tmp_path)
    speed_reports = [p for p, m in job.reports if m and 'download' in m.lower() and '600' in m]
    start, end = logic.PROGRESS[logic.SPEED]
    assert speed_reports == [pytest.approx(start + (end - start) / 2)]


def test_cancel_during_the_speed_test(fake_ps, tmp_path):
    with pytest.raises(Cancelled):
        wizard(fake_ps, tmp_path, test=speed_test(fail=Cancelled()))


def test_cancel_before_anything_runs(fake_ps, tmp_path):
    job = FakeJob()
    job.token.cancel()
    with pytest.raises(Cancelled):
        wizard(fake_ps, tmp_path, job=job)


def test_no_pings_allowed_still_checks_dns_and_speed(fake_ps, tmp_path):
    result, system, _, _ = wizard(fake_ps, tmp_path, replies={ROUTER: Unavailable(NO_PING)})
    rows = by_key(result)
    assert rows['router'].verdict.status == rows['internet'].verdict.status == Status.LIMITED
    assert system.asked == [ROUTER] and rows['speed'].state == logic.DONE


def test_a_history_that_cannot_be_read_does_not_hide_the_speed(fake_ps, tmp_path):
    class Broken(History):
        def speedtests(self, since=0, until=None):
            raise HealthError('The history file is damaged.')
    clock = Clock()
    fake = FakeSystem(fake_ps, clock=clock)
    server, _ = fake_dns({ROUTER: (8.0, SITE), PUBLIC: (9.0, SITE), '8.8.8.8': (9.0, SITE), '9.9.9.9': (9.0, SITE)})
    result = logic.run(fake, None, FakeJob(), history=Broken(tmp_path / 'h.db'), speed_test=speed_test(),
                       resolver=server.factory, sleep=clock.sleep, clock=clock)
    assert 'The history file is damaged.' in by_key(result)['speed'].value and result.verdict.status == Status.GOOD


def test_every_verdict_formats_in_both_languages(fake_ps, tmp_path, in_language):
    for options in ({}, {'kind': CONNECTION_UNKNOWN, 'gateway': Unavailable(NO_GATEWAY)},
                    {'replies': {ROUTER: [OK(2.0), LOST] * 30}}, {'replies': {ROUTER: [OK(1.0)], PUBLIC: [OK(400.0)]}},
                    {'kind': CONNECTION_WIFI, 'wifi': WifiLink(30, -85, 72.0), 'test': speed_test(5.0, 1.0)}):
        result, _, _, _ = wizard(fake_ps, tmp_path / str(len(str(options))), earlier=earlier_tests(3), **options)
        assert result.verdict.text and result.advice and '{' not in result.verdict.text
        assert all('{' not in c.value for c in result.checks)


def test_without_earlier_tests_the_verdict_says_what_the_speed_is_good_for(fake_ps, tmp_path):
    result, _, _, _ = wizard(fake_ps, tmp_path)
    assert result.verdict.status == Status.GOOD and 'fine for browsing and email' in result.verdict.text
    assert 'Not enough earlier tests over cable' in by_key(result)['speed'].value


def test_only_the_connection_can_be_judged_says_so_and_what_to_do(in_language):
    """Regression: this branch used a missing ADVICE_NOTHING_CHECKED text and the verdict showed the advice."""
    checks = {'link': logic.Check('link', logic.DONE, logic.Verdict(Status.GOOD, 'Connected.')),
              'router': logic.Check('router', logic.DONE, logic.Verdict(Status.LIMITED, 'No answer.')),
              'internet': logic.Check('internet', logic.DONE, logic.Verdict(Status.LIMITED, 'No answer.'))}
    result = logic.conclude(checks, None, [], None)
    assert result.verdict == logic.Verdict(Status.LIMITED, texts.NOTHING_CHECKED)
    assert result.advice == texts.ADVICE_NOTHING_CHECKED
    assert result.verdict.text and result.advice and result.verdict.text != result.advice
    assert '{' not in result.verdict.text + result.advice
