"""Asking and comparing DNS servers (``core.checks.dns``, shared by the DNS tools and the slow-internet wizard): fake
DNS servers and a fake clock, no network. The DNS tools' own tests import the fakes from here."""
from __future__ import annotations

import types

import dns.exception
import dns.resolver
import pytest

from core.checks import dns as checks
from core.errors import Cancelled
from core.platform import NO_DNS, Unavailable
from core.platform.common import BasePlatform
from core.verdict import Status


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


@pytest.mark.parametrize('error, code', [
    (dns.resolver.NXDOMAIN(), 'nxdomain'), (dns.resolver.NoAnswer(), 'no_answer'),
    (dns.resolver.LifetimeTimeout(timeout=2, errors=[]), 'timeout'), (dns.resolver.NoNameservers(), 'refused'),
    (dns.exception.DNSException('x'), 'failed'), (OSError('network is unreachable'), 'failed'),
    (ValueError('bad label'), 'failed')])
def test_a_server_that_does_not_answer_is_a_result_with_a_reason(error, code):
    server, clock = fake({'9.9.9.9': error})
    answer = checks.ask('example.com', '9.9.9.9', factory=server.factory, clock=clock)
    assert not answer.ok and answer.error == code and answer.addresses == ()


def test_an_answer_has_sorted_addresses_and_the_time_it_took():
    server, clock = fake({'1.1.1.1': (23.0, ['9.9.9.9', '1.2.3.4'])})
    answer = checks.ask('example.com', '1.1.1.1', factory=server.factory, clock=clock)
    assert answer.ok and answer.addresses == ('1.2.3.4', '9.9.9.9') and answer.ms == pytest.approx(23.0)


def test_the_exact_speed_limits():
    assert [checks.slowness(ms) for ms in (None, 99.9, 100, 299.9, 300)] == [
        Status.CRITICAL, Status.GOOD, Status.WARNING, Status.WARNING, Status.CRITICAL]


def system_with(fake_ps, servers):
    return BasePlatform(ps=fake_ps, dns_config=lambda: types.SimpleNamespace(nameservers=servers))


def test_own_servers_come_first_and_public_ones_already_among_them_are_not_asked_twice(fake_ps):
    found = checks.servers_for(system_with(fake_ps, ['192.168.1.1', '8.8.8.8']))
    assert [(s.address, s.system) for s in found] == [('192.168.1.1', True), ('8.8.8.8', True),
                                                      ('1.1.1.1', False), ('9.9.9.9', False)]


def test_at_most_three_of_the_computers_own_servers(fake_ps):
    found = checks.servers_for(system_with(fake_ps, ['10.0.0.1', '10.0.0.2', '10.0.0.3', '10.0.0.4']))
    assert sum(s.system for s in found) == checks.MAX_SYSTEM_SERVERS


def test_without_own_servers_only_the_public_ones_are_listed(fake_ps):
    system = BasePlatform(ps=fake_ps, dns_config=lambda: 1 / 0)
    assert system.dns_servers() == Unavailable(NO_DNS)
    assert [s.system for s in checks.servers_for(system)] == [False, False, False]


# ----- what the answers say about your DNS -----

HOME = checks.Server('192.168.1.1', '', True)
CF = checks.Server('1.1.1.1', 'Cloudflare')
GOOGLE = checks.Server('8.8.8.8', 'Google')
SITE = ['104.16.1.1', '104.16.2.2']


def find(servers, answers):
    server, clock = fake(answers)
    return checks.find(checks.run_trials('example.com', servers, factory=server.factory, clock=clock))


def test_fast_and_agreeing_is_good():
    finding = find([HOME, CF], {'192.168.1.1': (12.0, SITE), '1.1.1.1': (9.0, SITE[:1])})
    assert finding.kind == checks.GOOD and finding.status == Status.GOOD and finding.ms == pytest.approx(12.0)


def test_own_dns_silent_while_a_public_one_answers():
    finding = find([HOME, CF], {'192.168.1.1': dns.resolver.LifetimeTimeout(timeout=2, errors=[]),
                                '1.1.1.1': (9.0, SITE)})
    assert (finding.kind, finding.status) == (checks.SYSTEM_DOWN, Status.CRITICAL)


@pytest.mark.parametrize('mine, status', [(150.0, Status.WARNING), (400.0, Status.CRITICAL)])
def test_slow_own_dns_names_the_fastest_public_one(mine, status):
    finding = find([HOME, CF, GOOGLE], {'192.168.1.1': (mine, SITE), '1.1.1.1': (30.0, SITE),
                                        '8.8.8.8': (20.0, SITE)})
    assert (finding.kind, finding.status, finding.faster) == (checks.SYSTEM_SLOW, status, GOOGLE)
    assert finding.ms == pytest.approx(mine) and finding.faster_ms == pytest.approx(20.0)


def test_slow_everywhere_is_not_blamed_on_your_dns():
    finding = find([HOME, CF], {'192.168.1.1': (150.0, SITE), '1.1.1.1': (120.0, SITE)})
    assert (finding.kind, finding.status) == (checks.SLOW_EVERYWHERE, Status.WARNING)


def test_answers_sharing_no_address_with_any_public_server():
    finding = find([HOME, CF, GOOGLE], {'192.168.1.1': (12.0, ['10.9.9.9']), '1.1.1.1': (9.0, SITE),
                                        '8.8.8.8': (9.0, SITE[1:])})
    assert (finding.kind, finding.status) == (checks.SYSTEM_DIFFERENT, Status.WARNING)


def test_nobody_answering_and_a_name_that_exists_nowhere():
    timeout = dns.resolver.LifetimeTimeout(timeout=2, errors=[])
    assert find([HOME, CF], {'192.168.1.1': timeout, '1.1.1.1': timeout}).kind == checks.NONE_ANSWERED
    gone = dns.resolver.NXDOMAIN()
    assert find([HOME, CF], {'192.168.1.1': gone, '1.1.1.1': gone}).kind == checks.NOT_FOUND


def test_without_own_servers_only_the_public_ones_count():
    assert find([CF], {'1.1.1.1': (9.0, SITE)}).kind == checks.PUBLIC_ONLY
    assert checks.run_trials('example.com', []) == []


def test_progress_is_reported_and_cancel_stops_the_questions():
    import time

    class Slow:
        def resolve(self, name, kind, lifetime=None):
            time.sleep(0.05)
            return [types.SimpleNamespace(address='1.2.3.4')]
    seen = []
    checks.run_trials('example.com', [HOME, CF], factory=lambda a: Slow(), progress=lambda d, t: seen.append((d, t)))
    assert seen == [(1, 2), (2, 2)]

    def stop():
        raise Cancelled()
    with pytest.raises(Cancelled):
        checks.run_trials('example.com', [HOME, CF], factory=lambda a: Slow(), check=stop)
