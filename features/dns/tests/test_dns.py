"""DNS tools: cleaning a typed name, asking with fake DNS servers (real dnspython exceptions), the verdicts for one
server and for the comparison, cancelling, and the page."""
from __future__ import annotations

import types

import dns.exception
import dns.resolver
import pytest

from core.errors import Cancelled
from core.platform import NO_DNS, Unavailable
from core.platform.common import BasePlatform
from core.verdict import Status
from features.dns import logic


class Clock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


class FakeDns:
    """Fake DNS servers. ``servers[address]`` is how that server answers: ``(milliseconds, addresses)`` for an answer,
    or an exception to raise (after the time it takes). ``kinds`` can hold answers for 'AAAA' as ('AAAA', address)."""

    def __init__(self, clock, servers):
        self.clock, self.servers = clock, servers
        self.questions = []

    def factory(self, address):
        outer = self

        class Resolver:
            def resolve(self, name, kind, lifetime=None):
                outer.questions.append((address, name, kind))
                answer = outer.servers[address]
                if isinstance(answer, dict):
                    answer = answer.get(kind, dns.resolver.NoAnswer())
                if isinstance(answer, BaseException):
                    outer.clock.now += 0.002
                    raise answer
                ms, addresses = answer
                outer.clock.now += ms / 1000
                return [types.SimpleNamespace(address=a) for a in addresses]
        return Resolver()


def fake(servers):
    clock = Clock()
    return FakeDns(clock, servers), clock


# ----- the typed name -----

@pytest.mark.parametrize('typed, name', [
    ('example.com', 'example.com'), ('  Example.COM  ', 'example.com'), ('https://www.Example.com/a/b?x=1#top', 'www.example.com'),
    ('example.com:8080/path', 'example.com'), ('http://user:pass@host.example/', 'host.example'),
    ('example.com.', 'example.com'), ('', ''), ('   ', '')])
def test_clean_name(typed, name):
    assert logic.clean_name(typed) == name


# ----- asking -----

@pytest.mark.parametrize('error, code', [
    (dns.resolver.NXDOMAIN(), 'nxdomain'), (dns.resolver.NoAnswer(), 'no_answer'),
    (dns.resolver.LifetimeTimeout(timeout=2, errors=[]), 'timeout'), (dns.resolver.NoNameservers(), 'refused'),
    (dns.exception.DNSException('x'), 'failed'), (OSError('network is unreachable'), 'failed'),
    (ValueError('bad label'), 'failed')])
def test_a_server_that_does_not_answer_is_a_result_with_a_reason(error, code):
    server, clock = fake({'9.9.9.9': error})
    answer = logic.ask('example.com', '9.9.9.9', factory=server.factory, clock=clock)
    assert not answer.ok and answer.error == code and answer.addresses == ()


def test_an_answer_has_sorted_addresses_and_the_time_it_took():
    server, clock = fake({'1.1.1.1': (23.0, ['9.9.9.9', '1.2.3.4'])})
    answer = logic.ask('example.com', '1.1.1.1', factory=server.factory, clock=clock)
    assert answer.ok and answer.addresses == ('1.2.3.4', '9.9.9.9') and answer.ms == pytest.approx(23.0)


# ----- one name, one server -----

CF = logic.Server('1.1.1.1', 'Cloudflare')


def test_lookup_shows_both_address_kinds_and_the_time():
    server, clock = fake({'1.1.1.1': {'A': (14.0, ['93.184.216.34']), 'AAAA': (16.0, ['2606:2800::1'])}})
    result = logic.lookup('example.com', CF, factory=server.factory, clock=clock)
    assert result.verdict.status == Status.GOOD and '2 addresses in 14 ms' in result.verdict.text
    assert [(r.key, r.value, r.answers) for r in result.rows] == [('A', '14 ms', '93.184.216.34'),
                                                                  ('AAAA', '16 ms', '2606:2800::1')]


def test_a_name_with_only_ipv4_is_fine_and_the_missing_kind_is_limited():
    server, clock = fake({'1.1.1.1': {'A': (14.0, ['1.2.3.4'])}})
    result = logic.lookup('example.com', CF, factory=server.factory, clock=clock)
    assert result.verdict.status == Status.GOOD
    assert result.rows[1].verdict.status == Status.LIMITED and result.rows[1].answers == logic.texts.NOT_READ


@pytest.mark.parametrize('ms, status', [(99, Status.GOOD), (101, Status.WARNING), (299, Status.WARNING),
                                        (301, Status.CRITICAL)])
def test_a_slow_lookup(ms, status):
    server, clock = fake({'1.1.1.1': {'A': (ms, ['1.2.3.4'])}})
    assert logic.lookup('example.com', CF, factory=server.factory, clock=clock).verdict.status == status


@pytest.mark.parametrize('answer, status, words', [
    (dns.resolver.NXDOMAIN(), Status.WARNING, 'does not exist'),
    (dns.resolver.NoAnswer(), Status.WARNING, 'no IPv4 or IPv6'),
    (dns.resolver.LifetimeTimeout(timeout=2, errors=[]), Status.CRITICAL, 'did not answer in time'),
    (dns.resolver.NoNameservers(), Status.CRITICAL, 'refused')])
def test_a_lookup_without_an_answer_says_why(answer, status, words):
    server, clock = fake({'1.1.1.1': answer})
    verdict = logic.lookup('nope.example', CF, factory=server.factory, clock=clock).verdict
    assert verdict.status == status and words in verdict.text


def test_lookup_texts_exist_in_spanish(in_language):
    server, clock = fake({'1.1.1.1': {'A': (150, ['1.2.3.4'])}})
    assert logic.lookup('example.com', CF, factory=server.factory, clock=clock).verdict.text


def test_the_exact_speed_limits():
    assert [logic._slowness(ms) for ms in (None, 99.9, 100, 299.9, 300)] == [
        Status.CRITICAL, Status.GOOD, Status.WARNING, Status.WARNING, Status.CRITICAL]


# ----- the servers to compare -----

def system_with(fake_ps, servers):
    return BasePlatform(ps=fake_ps, dns_config=lambda: types.SimpleNamespace(nameservers=servers))


def test_own_servers_come_first_and_public_ones_already_among_them_are_not_asked_twice(fake_ps):
    found = logic.servers_for(system_with(fake_ps, ['192.168.1.1', '8.8.8.8']))
    assert [(s.address, s.system) for s in found] == [('192.168.1.1', True), ('8.8.8.8', True),
                                                      ('1.1.1.1', False), ('9.9.9.9', False)]


def test_at_most_three_of_the_computers_own_servers(fake_ps):
    found = logic.servers_for(system_with(fake_ps, ['10.0.0.1', '10.0.0.2', '10.0.0.3', '10.0.0.4']))
    assert sum(s.system for s in found) == logic.MAX_SYSTEM_SERVERS


def test_without_own_servers_only_the_public_ones_are_listed(fake_ps):
    system = BasePlatform(ps=fake_ps, dns_config=lambda: 1 / 0)
    assert system.dns_servers() == Unavailable(NO_DNS)
    assert [s.system for s in logic.servers_for(system)] == [False, False, False]


# ----- comparing -----

HOME = logic.Server('192.168.1.1', '', True)
GOOGLE = logic.Server('8.8.8.8', 'Google')
QUAD9 = logic.Server('9.9.9.9', 'Quad9')
SITE = ['93.184.216.34']


def compare(servers, answers):
    fake_dns, clock = fake(answers)
    return logic.compare('example.com', servers, factory=fake_dns.factory, clock=clock), fake_dns


def test_everything_agrees_and_is_fast():
    result, fake_dns = compare([HOME, CF, GOOGLE], {'192.168.1.1': (8.0, SITE), '1.1.1.1': (12.0, SITE),
                                                    '8.8.8.8': (20.0, SITE)})
    assert result.verdict.status == Status.GOOD and 'answers in 8.0 ms' in result.verdict.text
    assert len(fake_dns.questions) == 3 * logic.TRIES
    assert [r.verdict.status for r in result.rows] == [Status.GOOD] * 3
    assert result.rows[1].verdict.text == logic.texts.ROW_SAME and result.rows[0].value == 'typically 8.0 ms'


def test_the_computers_dns_down_while_public_servers_work_blames_its_dns():
    result, _ = compare([HOME, CF, GOOGLE], {'192.168.1.1': dns.resolver.LifetimeTimeout(timeout=2, errors=[]),
                                             '1.1.1.1': (12.0, SITE), '8.8.8.8': (20.0, SITE)})
    assert result.verdict.status == Status.CRITICAL and result.verdict.text == logic.texts.SYSTEM_DOWN
    assert result.rows[0].verdict.status == Status.CRITICAL and result.rows[0].value == logic.texts.NO_ANSWER_SHORT


def test_a_slow_computer_dns_names_the_faster_public_one():
    result, _ = compare([HOME, CF, GOOGLE], {'192.168.1.1': (180.0, SITE), '1.1.1.1': (15.0, SITE),
                                             '8.8.8.8': (40.0, SITE)})
    assert result.verdict.status == Status.WARNING
    assert 'Cloudflare answers in 15 ms' in result.verdict.text and '180 ms' in result.verdict.text
    assert result.rows[0].verdict.text == logic.texts.ROW_SLOW


def test_slow_everywhere_does_not_blame_the_computers_dns_alone():
    result, _ = compare([HOME, CF], {'192.168.1.1': (150.0, SITE), '1.1.1.1': (120.0, SITE)})
    assert result.verdict.text == logic.texts.SYSTEM_SLOW_ALONE.format(ms='150')


def test_very_slow_is_critical():
    result, _ = compare([HOME, CF], {'192.168.1.1': (400.0, SITE), '1.1.1.1': (20.0, SITE)})
    assert result.verdict.status == Status.CRITICAL


def test_different_answers_need_no_shared_address():
    shared, _ = compare([HOME, CF], {'192.168.1.1': (8.0, ['1.1.1.1', '2.2.2.2']), '1.1.1.1': (9.0, ['2.2.2.2', '3.3.3.3'])})
    assert shared.verdict.status == Status.GOOD
    apart, _ = compare([HOME, CF, GOOGLE], {'192.168.1.1': (8.0, ['10.9.9.9']), '1.1.1.1': (9.0, SITE),
                                            '8.8.8.8': (9.0, SITE)})
    assert apart.verdict.text == logic.texts.SYSTEM_DIFFERENT and apart.verdict.status == Status.WARNING
    assert apart.rows[1].verdict.text == logic.texts.ROW_DIFFERENT


def test_a_server_that_fails_sometimes_says_how_often():
    answers = iter([dns.resolver.LifetimeTimeout(timeout=2, errors=[]), (30.0, SITE), (30.0, SITE)])

    class Flaky:
        def __getitem__(self, address):
            return next(answers) if address == '192.168.1.1' else (30.0, SITE)
    fake_dns, clock = fake(Flaky())
    result = logic.compare('example.com', [HOME, CF], factory=fake_dns.factory, clock=clock)
    assert '1 of 3 failed' in result.rows[0].value


def test_a_name_that_does_not_exist_anywhere_is_a_spelling_warning_not_an_outage():
    result, _ = compare([HOME, CF], {'192.168.1.1': dns.resolver.NXDOMAIN(), '1.1.1.1': dns.resolver.NXDOMAIN()})
    assert result.verdict.status == Status.WARNING and 'does not exist' in result.verdict.text


def test_no_server_answering_points_to_the_connection():
    result, _ = compare([HOME, CF], {'192.168.1.1': OSError('down'), '1.1.1.1': OSError('down')})
    assert result.verdict.text == logic.texts.NONE_ANSWERED and result.verdict.status == Status.CRITICAL


def test_only_public_servers_are_fine_when_the_own_ones_are_unknown():
    result, _ = compare([CF, GOOGLE], {'1.1.1.1': (12.0, SITE), '8.8.8.8': (20.0, SITE)})
    assert result.verdict.text == logic.texts.PUBLIC_ONLY_GOOD


def test_no_servers_at_all():
    assert logic.compare('example.com', []).verdict.status == Status.LIMITED


def test_progress_is_reported_and_cancel_stops_the_comparison():
    import time

    class Slow:
        def resolve(self, name, kind, lifetime=None):
            time.sleep(0.05)
            return [types.SimpleNamespace(address='1.2.3.4')]
    seen = []
    logic.compare('example.com', [HOME, CF], factory=lambda a: Slow(), progress=lambda d, t: seen.append((d, t)))
    assert seen == [(1, 2), (2, 2)]

    def stop():
        raise Cancelled()
    with pytest.raises(Cancelled):
        logic.compare('example.com', [HOME, CF], factory=lambda a: Slow(), check=stop)


def test_comparison_texts_exist_in_spanish(in_language):
    result, _ = compare([HOME, CF, GOOGLE], {'192.168.1.1': (180.0, SITE), '1.1.1.1': (15.0, SITE),
                                             '8.8.8.8': dns.resolver.NXDOMAIN()})
    assert result.verdict.text and all(row.name and row.verdict.text for row in result.rows)


# ----- the page -----

@pytest.fixture
def page(qtbot, isolated_data, fake_ps, monkeypatch):
    from core.context import Context
    from core.jobs import JobManager
    from features.dns import ui
    system = system_with(fake_ps, ['192.168.1.1'])
    fake_dns, clock = fake({'192.168.1.1': (9.0, SITE), '1.1.1.1': (12.0, SITE), '8.8.8.8': (15.0, SITE),
                            '9.9.9.9': (18.0, SITE)})
    monkeypatch.setattr(logic, 'make_resolver', fake_dns.factory)
    for name in ('ask', 'lookup', 'compare'):             # the default arguments were fixed when logic was imported
        original = getattr(logic, name)
        monkeypatch.setattr(logic, name, lambda *a, _o=original, **k: _o(*a, **{'factory': fake_dns.factory, **k}))
    widget = ui.DnsPage(Context(isolated_data, JobManager(), system))
    qtbot.addWidget(widget)
    return widget


def finish(qtbot, page):
    qtbot.waitUntil(lambda: page.job is not None and not page.job.active and page.look_up_button.isEnabled(),
                    timeout=5000)


def test_the_page_looks_up_a_name(qtbot, page):
    page.name.setText('https://Example.com/x')
    page.look_up()
    assert not page.look_up_button.isEnabled()                 # busy while the job runs
    finish(qtbot, page)
    assert page.look_up_button.isEnabled() and not page.verdict.isHidden()
    assert 'example.com' in page.verdict.text() and len(page._row_widgets) == 10


def test_the_page_compares_servers(qtbot, page):
    page.compare()
    finish(qtbot, page)
    assert page.verdict.text().startswith('DNS works') and len(page._row_widgets) == 5 * 4


def test_an_empty_name_is_explained_and_nothing_starts(qtbot, page):
    page.name.setText('  ')
    page.look_up()
    assert page.job is None and page.problem.text() == logic.texts.EMPTY_NAME and not page.problem.isHidden()
