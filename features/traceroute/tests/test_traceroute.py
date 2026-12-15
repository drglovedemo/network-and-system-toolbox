"""Traceroute: finding the address, probing hop by hop with a made-up network path (no packet is ever sent), judging
where the path slows down, cancelling, and the page. Addresses are the documentation ranges (192.0.2.x, 198.51.100.x,
203.0.113.x). The platform layer's own probes (ICMP socket, Windows IP Helper) are tested in tests/test_probes.py."""
from __future__ import annotations

import threading
from collections import defaultdict, deque

import dns.resolver
import pytest

from core.errors import Cancelled
from core.platform import (NO_GATEWAY, NO_PING, NOT_SUPPORTED, PROBE_HOP, PROBE_REACHED, PROBE_TIMEOUT,
                           PROBE_UNREACHABLE, HopProbe, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.traceroute import logic, texts
from tests.test_checks_dns import fake as fake_dns
from tests.test_checks_dns import system_with

ROUTER, ISP, FAR, SITE = '192.0.2.1', '198.51.100.1', '198.51.100.77', '203.0.113.9'


def hop(ms, address):
    """What a router on the way answers to every test packet of its hop."""
    return [HopProbe(PROBE_HOP, ms + jitter, address) for jitter in (0.0, 0.4, -0.4)]


def last(ms, address=SITE):
    return [HopProbe(PROBE_REACHED, ms + jitter, address) for jitter in (0.0, 0.4, -0.4)]


def silent():
    return [HopProbe(PROBE_TIMEOUT)] * 3


def stop(ms, address):
    return [HopProbe(PROBE_UNREACHABLE, ms, address)] * 3


class Path(BasePlatform):
    """A computer whose network path is a script: ``hops[ttl]`` = the three answers to that hop's test packets."""

    def __init__(self, hops, gateway=ROUTER, dns_servers=('192.0.2.53',), **kwargs):
        super().__init__(dns_config=lambda: type('R', (), {'nameservers': list(dns_servers)})(), **kwargs)
        self.script = defaultdict(deque, {ttl: deque(answers) for ttl, answers in hops.items()})
        self.gateway = gateway
        self.lock = threading.Lock()
        self.sent = []

    def probe(self, host, ttl, timeout=1.0):
        with self.lock:
            self.sent.append((host, ttl))
            queue = self.script[ttl]
            if not queue:
                return HopProbe(PROBE_TIMEOUT)
            answer = queue.popleft()
            queue.append(answer)                     # a hop answers the same way every time it is asked
            return answer

    def default_gateway(self):
        return self.gateway


def path(*hops_, gateway=ROUTER):
    return Path({number: answers for number, answers in enumerate(hops_, 1)}, gateway=gateway)


def judged(*hops_, gateway=ROUTER, name='example.com'):
    system = path(*hops_, gateway=gateway)
    found = logic.trace(SITE, system)
    return logic.judge(name, found, system.default_gateway() if isinstance(system.default_gateway(), str) else None)


HEALTHY = (hop(2, ROUTER), hop(9, ISP), hop(14, '198.51.100.2'), last(19))


# ----- finding the address -----

def test_an_address_typed_in_is_used_as_it_is(fake_ps):
    assert logic.resolve('203.0.113.9', system_with(fake_ps, [])) == ('203.0.113.9', '')


def test_an_ipv6_address_is_explained(fake_ps):
    assert logic.resolve('2001:db8::1', system_with(fake_ps, [])) == (None, 'ipv6')


def test_a_name_is_asked_of_the_computers_own_dns_first(fake_ps):
    server, clock = fake_dns({'192.0.2.53': (9.0, [SITE]), '1.1.1.1': (9.0, ['203.0.113.200'])})
    system = system_with(fake_ps, ['192.0.2.53'])
    assert logic.resolve('example.com', system, factory=server.factory, clock=clock) == (SITE, '')
    assert [q[0] for q in server.questions] == ['192.0.2.53']


def test_a_silent_own_dns_falls_back_to_a_public_one(fake_ps):
    server, clock = fake_dns({'192.0.2.53': dns.resolver.LifetimeTimeout(timeout=2, errors=[]),
                              '1.1.1.1': (9.0, [SITE])})
    system = system_with(fake_ps, ['192.0.2.53'])
    assert logic.resolve('example.com', system, factory=server.factory, clock=clock) == (SITE, '')


@pytest.mark.parametrize('error, code', [(dns.resolver.NXDOMAIN(), 'nxdomain'), (dns.resolver.NoAnswer(), 'no_answer')])
def test_a_real_answer_of_no_is_not_asked_again(fake_ps, error, code):
    server, clock = fake_dns({'192.0.2.53': error, '1.1.1.1': (9.0, [SITE])})
    system = system_with(fake_ps, ['192.0.2.53'])
    assert logic.resolve('nowhere.example', system, factory=server.factory, clock=clock) == (None, code)
    assert len(server.questions) == 1


def test_when_nobody_answers_the_last_reason_is_given(fake_ps):
    timeout = dns.resolver.LifetimeTimeout(timeout=2, errors=[])
    server, clock = fake_dns({'192.0.2.53': timeout, '1.1.1.1': timeout, '8.8.8.8': timeout, '9.9.9.9': timeout})
    assert logic.resolve('example.com', system_with(fake_ps, ['192.0.2.53']), factory=server.factory,
                         clock=clock) == (None, 'timeout')


# ----- tracing -----

def test_the_trace_stops_when_the_site_answers():
    system = path(*HEALTHY, silent())                       # anything after the site is never asked
    found = logic.trace(SITE, system)
    assert found.end == logic.REACHED and [h.number for h in found.hops] == [1, 2, 3, 4]
    assert max(ttl for _, ttl in system.sent) == 4
    assert found.hops[0].address == ROUTER and found.hops[0].typical == pytest.approx(2.0)
    assert found.hops[3].end == logic.REACHED


def test_each_hop_is_probed_three_times_with_the_sites_address():
    system = path(*HEALTHY)
    logic.trace(SITE, system)
    assert system.sent.count((SITE, 2)) == logic.PROBES_PER_HOP == 3


def test_a_hop_that_does_not_answer_is_normal_and_the_trace_goes_on():
    found = logic.trace(SITE, path(hop(2, ROUTER), silent(), silent(), last(19)))
    assert found.end == logic.REACHED
    assert [bool(h.delays) for h in found.hops] == [True, False, False, True]


def test_a_hop_with_some_lost_probes_keeps_its_answers():
    mixed = [HopProbe(PROBE_HOP, 10.0, ISP), HopProbe(PROBE_TIMEOUT), HopProbe(PROBE_HOP, 14.0, ISP)]
    found = logic.trace(SITE, path(hop(2, ROUTER), mixed, last(19)))
    second = found.hops[1]
    assert second.sent == 3 and sorted(second.delays) == [10.0, 14.0] and second.typical == 12.0
    assert second.address == ISP


def test_when_routers_differ_the_most_frequent_address_is_shown():
    probes = [HopProbe(PROBE_HOP, 5.0, ISP), HopProbe(PROBE_HOP, 5.0, FAR), HopProbe(PROBE_HOP, 5.0, ISP)]
    assert logic.make_hop(3, probes).address == ISP


def test_a_path_that_goes_quiet_ends_after_eight_silent_hops():
    system = path(hop(2, ROUTER), hop(9, ISP), *[silent()] * 20)
    found = logic.trace(SITE, system)
    assert found.end == logic.QUIET and len(found.hops) == 2 + logic.QUIET_STOP
    assert max(ttl for _, ttl in system.sent) == 2 + logic.QUIET_STOP


def test_a_router_that_says_no_way_on_ends_the_trace():
    found = logic.trace(SITE, path(hop(2, ROUTER), hop(9, ISP), stop(12, FAR), last(30)))
    assert found.end == logic.BLOCKED and found.hops[-1].address == FAR and len(found.hops) == 3


def test_a_path_that_never_ends_stops_at_thirty_hops():
    found = logic.trace(SITE, Path({n: hop(n, f'198.51.100.{n}') for n in range(1, 40)}))
    assert found.end == logic.LIMIT and len(found.hops) == logic.MAX_HOPS == 30


def test_a_computer_that_cannot_send_test_packets_says_why():
    class Refusing(BasePlatform):
        def probe(self, host, ttl, timeout=1.0):
            return Unavailable(NO_PING)
    found = logic.trace(SITE, Refusing())
    assert found.end == logic.NO_PROBES and found.reason == NO_PING and found.hops == ()
    result = logic.judge('example.com', found, None)
    assert result.verdict.status == Status.LIMITED and 'administrator' in result.verdict.text and not result.rows


def test_progress_and_every_finished_hop_are_reported_in_order():
    started, done = [], []
    logic.trace(SITE, path(*HEALTHY), progress=started.append, on_hop=lambda h: done.append(h.number))
    assert started == done == [1, 2, 3, 4]


def test_cancel_is_noticed_between_hops():
    calls = []

    def check():
        calls.append(1)
        if len(calls) > 3:
            raise Cancelled()
    with pytest.raises(Cancelled):
        logic.trace(SITE, path(*HEALTHY), check=check)


def test_cancel_is_noticed_while_waiting_for_a_slow_probe():
    release = threading.Event()

    class Slow(BasePlatform):
        def probe(self, host, ttl, timeout=1.0):
            release.wait(5)
            return HopProbe(PROBE_TIMEOUT)
    ticks = []

    def check():
        ticks.append(1)
        if len(ticks) > 4:
            raise Cancelled()
    try:
        with pytest.raises(Cancelled):
            logic.trace(SITE, Slow(), check=check)
    finally:
        release.set()


# ----- where it slows down -----

def test_a_healthy_path_is_good():
    result = judged(*HEALTHY)
    assert result.verdict.status == Status.GOOD
    assert '4 hops' in result.verdict.text and '19 ms' in result.verdict.text
    assert [r.note for r in result.rows] == [texts.NOTES['router'], '', '', texts.NOTES['site']]
    assert all(r.status == Status.GOOD for r in result.rows)


def test_hops_that_do_not_answer_are_marked_normal_and_never_a_problem():
    result = judged(hop(2, ROUTER), silent(), silent(), last(19))
    assert result.verdict.status == Status.GOOD
    assert result.rows[1].note == texts.NOTES['silent'] and result.rows[1].address == texts.NO_ADDRESS
    assert result.rows[1].delay == texts.NO_ANSWER and result.rows[1].status == Status.GOOD


def test_a_hop_with_lost_probes_says_how_many():
    mixed = [HopProbe(PROBE_HOP, 10.0, ISP), HopProbe(PROBE_TIMEOUT), HopProbe(PROBE_HOP, 14.0, ISP)]
    row = judged(hop(2, ROUTER), mixed, last(19)).rows[1]
    assert row.delay == '12 ms · 1 of 3 unanswered'


@pytest.mark.parametrize('router_ms, status', [(29, Status.GOOD), (31, Status.WARNING), (99, Status.WARNING),
                                               (101, Status.CRITICAL)])
def test_a_slow_router_is_your_home_network(router_ms, status):
    result = judged(hop(router_ms, ROUTER), hop(router_ms + 5, ISP), last(router_ms + 10))
    assert result.verdict.status == status
    if status != Status.GOOD:
        assert 'inside your home network' in result.verdict.text
        assert result.rows[0].status == status and result.rows[0].note == texts.NOTES['router']


def test_a_big_jump_beyond_the_router_is_named_with_its_hop():
    result = judged(hop(2, ROUTER), hop(8, ISP), hop(12, '198.51.100.2'), hop(15, '198.51.100.3'),
                    hop(110, FAR), hop(112, '198.51.100.78'), last(115))
    assert result.verdict.status == Status.WARNING
    text = result.verdict.text
    assert 'hop 5 (198.51.100.77)' in text and 'jumps by 95 ms' in text
    assert 'beyond your router' in text and 'Your home network is fine (2.0 ms to the router)' in text
    assert [r.status for r in result.rows] == [Status.GOOD] * 4 + [Status.WARNING] + [Status.GOOD] * 2
    assert result.rows[4].note == texts.NOTES['jump']


def test_a_very_slow_end_is_critical():
    result = judged(hop(2, ROUTER), hop(8, ISP), hop(300, FAR), last(305))
    assert result.verdict.status == Status.CRITICAL and 'hop 3' in result.verdict.text


def test_one_slow_router_among_fast_ones_is_not_blamed():
    """A router can be slow to answer about itself while traffic through it is fast: the later hops are fast again."""
    result = judged(hop(2, ROUTER), hop(9, ISP), hop(140, FAR), hop(12, '198.51.100.2'), last(19))
    assert result.verdict.status == Status.GOOD
    assert logic.find_jump(logic.trace(SITE, path(hop(2, ROUTER), hop(9, ISP), hop(140, FAR), hop(12, '198.51.100.2'),
                                                  last(19))).hops) is None


def test_a_delay_that_adds_up_without_a_big_step_names_no_hop():
    ladder = [hop(2, ROUTER)] + [hop(2 + 20 * n, f'198.51.100.{n}') for n in range(1, 6)] + [last(122)]
    result = judged(*ladder)
    assert result.verdict.status == Status.WARNING
    assert texts.SLOW_GRADUAL in result.verdict.text and 'jumps' not in result.verdict.text
    assert not any(r.note == texts.NOTES['jump'] for r in result.rows)


def test_the_biggest_step_that_stays_is_the_one_named():
    hops = logic.trace(SITE, path(hop(2, ROUTER), hop(40, ISP), hop(45, FAR), hop(130, '198.51.100.2'),
                                  last(132))).hops
    jump = logic.find_jump(hops)
    assert jump.hop.number == 4 and jump.rise == pytest.approx(85, abs=0.5)


def test_a_path_that_goes_quiet_while_still_fast_is_limited_not_a_problem():
    result = judged(hop(2, ROUTER), hop(9, ISP), hop(14, FAR), *[silent()] * 10)
    assert result.verdict.status == Status.LIMITED
    assert 'goes quiet after hop 3 (198.51.100.77)' in result.verdict.text
    assert len(result.rows) == 3                          # the quiet stretch is said in words, not as ten rows


def test_a_path_that_is_already_slow_when_it_goes_quiet_is_a_warning():
    result = judged(hop(2, ROUTER), hop(9, ISP), hop(150, FAR), *[silent()] * 10)
    assert result.verdict.status == Status.WARNING
    assert 'goes quiet' in result.verdict.text and 'hop 3' in result.verdict.text


def test_a_router_that_says_there_is_no_way_on_is_a_warning_beyond_the_router():
    result = judged(hop(2, ROUTER), hop(9, ISP), stop(12, FAR))
    assert result.verdict.status == Status.WARNING
    assert 'hop 3 (198.51.100.77)' in result.verdict.text and 'beyond your router' in result.verdict.text
    assert result.rows[2].note == texts.NOTES['stop']


def test_your_own_router_saying_no_way_on_is_said_to_be_yours():
    result = judged(stop(2, ROUTER))
    assert result.verdict.status == Status.WARNING and 'your own router' in result.verdict.text


def test_no_way_out_of_the_computer_itself_is_not_connected():
    result = judged([HopProbe(PROBE_UNREACHABLE)] * 3, gateway=Unavailable(NO_GATEWAY))
    assert result.verdict.status == Status.CRITICAL and result.verdict.text == texts.NOT_CONNECTED


def test_nothing_answering_is_limited_when_the_computer_has_a_router():
    result = judged(*[silent()] * 10)
    assert result.verdict.status == Status.LIMITED and result.verdict.text == texts.NOTHING_ANSWERED and not result.rows


def test_nothing_answering_without_any_route_out_is_not_connected():
    system = path(*[silent()] * 10, gateway=Unavailable(NO_GATEWAY))
    result = logic.judge('example.com', logic.trace(SITE, system), None, offline=True)
    assert result.verdict.status == Status.CRITICAL and result.verdict.text == texts.NOT_CONNECTED


def test_a_path_longer_than_thirty_hops_says_so():
    system = Path({n: hop(n, f'198.51.100.{n}') for n in range(1, 40)})
    result = logic.judge('example.com', logic.trace(SITE, system), ROUTER)
    assert result.verdict.status == Status.LIMITED and 'longer than 30 hops' in result.verdict.text


def test_without_a_known_router_hop_one_counts_when_its_address_is_private():
    hops = logic.trace(SITE, path(hop(2, '192.168.0.1'), hop(9, ISP), last(19))).hops
    assert logic.router_hop(hops, None).number == 1
    hops = logic.trace(SITE, path(hop(2, '9.9.9.9'), hop(9, FAR), last(19))).hops    # Python counts 198.51.100.x as private
    assert logic.router_hop(hops, None) is None and logic.router_hop(hops, ROUTER) is None


def test_the_routers_hop_is_found_by_the_computers_router_address():
    hops = logic.trace(SITE, path(hop(2, '192.0.2.200'), hop(3, ROUTER), hop(9, ISP), last(19))).hops
    assert logic.router_hop(hops, ROUTER).number == 2


# ----- the whole job -----

def test_run_looks_the_name_up_traces_and_judges(fake_ps):
    server, clock = fake_dns({'192.0.2.53': (9.0, [SITE])})
    system = path(*HEALTHY)
    result = logic.run('example.com', system, factory=server.factory, clock=clock)
    assert result.verdict.status == Status.GOOD and '“example.com”' in result.verdict.text
    assert {host for host, _ in system.sent} == {SITE}


def test_run_with_a_name_that_does_not_exist_explains_it_and_sends_nothing(fake_ps):
    server, clock = fake_dns({'192.0.2.53': dns.resolver.NXDOMAIN()})
    system = path(*HEALTHY)
    result = logic.run('nowhere.example', system, factory=server.factory, clock=clock)
    assert result.verdict.status == Status.WARNING and 'does not exist' in result.verdict.text
    assert result.rows == () and system.sent == []


def test_run_knows_when_the_computer_has_no_route_out():
    system = path(*[silent()] * 10, gateway=Unavailable(NO_GATEWAY))
    assert logic.run('203.0.113.9', system).verdict.text == texts.NOT_CONNECTED


def test_every_verdict_and_row_exists_in_spanish(in_language):
    cases = [judged(*HEALTHY), judged(hop(80, ROUTER), last(90)),
             judged(hop(2, ROUTER), hop(8, ISP), hop(15, FAR), hop(110, '198.51.100.2'), last(115)),
             judged(hop(2, ROUTER), hop(9, ISP), hop(14, FAR), *[silent()] * 10),
             judged(hop(2, ROUTER), hop(9, ISP), stop(12, FAR)), judged(*[silent()] * 10)]
    for result in cases:
        assert result.verdict.text and '{' not in result.verdict.text
        assert all(row.delay and '{' not in row.note for row in result.rows)
    for code in texts.RESOLVE_ERRORS:
        assert '{' not in texts.RESOLVE_ERRORS[code].format(name='example.com')


# ----- the page -----

@pytest.fixture
def make_page(qtbot, isolated_data):
    from core.context import Context
    from core.jobs import JobManager
    from features.traceroute import ui
    managers = []

    def make(system):
        manager = JobManager()
        managers.append(manager)
        widget = ui.TraceroutePage(Context(isolated_data, manager, system))
        qtbot.addWidget(widget)
        return widget
    yield make
    qtbot.waitUntil(lambda: not any(m.active() for m in managers), timeout=5000)


def finish(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.trace_button.isEnabled(), timeout=5000)


def test_the_page_traces_and_shows_the_verdict_and_the_hops(qtbot, make_page):
    page = make_page(path(*HEALTHY))
    page.name.setText(SITE)
    page.start_trace()
    assert not page.trace_button.isEnabled() and not page.cancel_button.isHidden()      # busy while the job runs
    finish(qtbot, page)
    assert page.trace_button.isEnabled() and page.cancel_button.isHidden() and page.state.kind != 'loading'
    assert not page.header.isHidden() and page.header.status == Status.GOOD
    assert '4 hops' in page.verdict.text() + page.header.summary.text()
    assert page.state.kind != 'empty' and page.problem.isHidden() and not page.table.isHidden()
    texts_shown = [page.table.item(r, c).text() for r in range(page.table.rowCount()) for c in range(4)]
    assert ROUTER in texts_shown and SITE in texts_shown and texts.NOTES['site'] in texts_shown


def test_an_empty_site_is_explained_and_nothing_starts(qtbot, make_page):
    page = make_page(path(*HEALTHY))
    page.name.setText('  ')
    page.start_trace()
    assert page.job is None and page.problem.text() == texts.EMPTY_NAME and not page.problem.isHidden()


def test_a_name_that_does_not_exist_is_a_verdict_not_a_crash(qtbot, make_page, monkeypatch):
    monkeypatch.setattr(logic, 'resolve', lambda name, system, **k: (None, 'nxdomain'))
    page = make_page(path(*HEALTHY))
    page.name.setText('nowhere.example')
    page.start_trace()
    finish(qtbot, page)
    assert 'does not exist' in page.verdict.text() and not page.header.isHidden()


def test_cancel_stops_a_trace_and_frees_the_page(qtbot, make_page):
    release = threading.Event()

    class Slow(Path):
        def probe(self, host, ttl, timeout=1.0):
            release.wait(5)
            return HopProbe(PROBE_TIMEOUT)
    page = make_page(Slow({}))
    page.name.setText(SITE)
    page.start_trace()
    qtbot.waitUntil(lambda: page.job.state == 'running', timeout=2000)
    page.cancel_button.click()
    try:
        finish(qtbot, page)
        assert page.job.state == 'cancelled' and page.header.isHidden() and page.problem.isHidden()
        assert page.state.kind == 'empty'                    # nothing was found: back to the start
    finally:
        release.set()


def test_a_trace_that_breaks_shows_a_plain_message(qtbot, make_page, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError('boom')
    monkeypatch.setattr(logic, 'run', broken)
    page = make_page(path(*HEALTHY))
    page.name.setText(SITE)
    page.start_trace()
    finish(qtbot, page)
    assert page.state.kind == 'error' and page.header.isHidden() and page.trace_button.isEnabled()
    assert texts.TRY_AGAIN in page.trace_button.text()


def test_the_page_works_in_spanish(qtbot, make_page, in_language):
    page = make_page(path(*HEALTHY))
    page.name.setText(SITE)
    page.start_trace()
    finish(qtbot, page)
    assert page.verdict.text() and '{' not in page.verdict.text()


# ----- light / dark: nothing keeps a colour from the mode it was built in (DESIGN.md hard rule) -----

def test_the_page_after_a_light_dark_switch_looks_like_a_fresh_dark_build(qtbot, make_page):
    from PySide6.QtWidgets import QApplication
    from core import appearance
    from core.verdict import Verdict  # noqa: F401 (some builds use it)
    manager = appearance.manager()
    manager.start(QApplication.instance(), None)

    def build():
        hops = (logic.Hop(1, '192.0.2.1', (2.0, 2.2, 2.1), 3), logic.Hop(2, '', (), 3),
                logic.Hop(3, '198.51.100.9', (160.0, 161.0, 162.0), 3),
                logic.Hop(4, '203.0.113.9', (164.0, 165.0, 166.0), 3, 'reached'))
        page = make_page(path(*HEALTHY))
        page.show_result(logic.judge('example.com', logic.Trace(hops, 'reached'), '192.0.2.1'))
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
