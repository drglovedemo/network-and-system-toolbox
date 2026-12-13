"""``platform.connections``: which programs have connections or open ports, from a fake psutil. The two real shapes:
a whole-computer list with process numbers (Windows) and a refusal of that list followed by asking each program for its
own (a Mac, checked for real on 12 December 2026). Nothing real is read."""
from __future__ import annotations

import pytest

from conftest import AccessDenied, FakeProgram, NoSuchProcess, ZombieProcess, connection
from core.platform import (CONN_CLOSING, CONN_CONNECTED, CONN_CONNECTING, CONN_LISTENING, CONN_OPEN, NEEDS_ADMIN,
                           NOT_SUPPORTED, Connection, ConnectionList, Unavailable)
from core.platform.common import BasePlatform

TCP, UDP = 1, 2


def owned(pid, **kwargs):
    found = connection(**kwargs)
    found.pid = pid
    return found


def test_a_whole_computer_list_is_named_by_process_number(fake_ps):
    fake_ps.everything = [owned(10, laddr=('192.0.2.10', 50000), raddr=('203.0.113.5', 443)),
                          owned(11, laddr=('0.0.0.0', 8080), raddr=(), status='LISTEN')]
    fake_ps.programs = [FakeProgram(10, 'browser.exe', []), FakeProgram(11, 'server.exe', [])]
    found = BasePlatform(ps=fake_ps).connections()
    assert found == ConnectionList((
        Connection('browser.exe', 10, 'tcp', CONN_CONNECTED, '192.0.2.10', 50000, '203.0.113.5', 443),
        Connection('server.exe', 11, 'tcp', CONN_LISTENING, '0.0.0.0', 8080)), None)


def test_a_program_that_cannot_be_named_is_listed_and_the_list_says_something_is_missing(fake_ps):
    fake_ps.everything = [owned(10), owned(0), owned(12), owned(13)]
    fake_ps.programs = [FakeProgram(10, 'browser.exe', []), FakeProgram(12, 'x', [])]
    fake_ps.programs[1].name = lambda: (_ for _ in ()).throw(AccessDenied())          # 12: the system refuses its name
    found = BasePlatform(ps=fake_ps).connections()                                    # 13: ended; 0: no owner at all
    assert [c.program for c in found.items] == ['browser.exe', '', '', '']
    assert [c.pid for c in found.items] == [10, None, 12, 13]
    assert found.hidden == Unavailable(NEEDS_ADMIN)


def test_every_program_named_means_nothing_is_hidden(fake_ps):
    fake_ps.everything = [owned(10), owned(10, laddr=('192.0.2.10', 50001))]
    fake_ps.programs = [FakeProgram(10, 'browser.exe', [])]
    found = BasePlatform(ps=fake_ps).connections()
    assert len(found.items) == 2 and found.hidden is None


def test_each_program_is_asked_for_its_name_once(fake_ps):
    asked = []

    class Counting(FakeProgram):
        def name(self):
            asked.append(self.pid)
            return super().name()
    fake_ps.everything = [owned(10), owned(10), owned(10)]
    fake_ps.programs = [Counting(10, 'browser.exe', [])]
    BasePlatform(ps=fake_ps).connections()
    assert asked == [10]


def test_when_the_whole_list_is_refused_each_programs_own_answer_is_used(fake_ps):
    fake_ps.everything = AccessDenied()
    fake_ps.programs = [
        FakeProgram(1, 'mine', [connection(laddr=('192.0.2.10', 50000), raddr=('203.0.113.5', 443)),
                                connection(laddr=('::', 5353), raddr=(), kind=UDP, status='NONE', family=30)]),
        FakeProgram(2, 'rootdaemon', AccessDenied()),
        FakeProgram(3, 'gone', NoSuchProcess()),
        FakeProgram(4, 'zombie', ZombieProcess()),
        FakeProgram(5, 'quiet', [])]
    found = BasePlatform(ps=fake_ps).connections()
    assert found.items == (
        Connection('mine', 1, 'tcp', CONN_CONNECTED, '192.0.2.10', 50000, '203.0.113.5', 443),
        Connection('mine', 1, 'udp', CONN_OPEN, '::', 5353))
    assert found.hidden == Unavailable(NEEDS_ADMIN)                       # the refusing program is the reason


def test_when_no_program_refuses_nothing_is_said_to_be_hidden(fake_ps):
    fake_ps.everything = PermissionError('denied')
    fake_ps.programs = [FakeProgram(1, 'mine', [connection()])]
    found = BasePlatform(ps=fake_ps).connections()
    assert len(found.items) == 1 and found.hidden is None


@pytest.mark.parametrize('status, state', [
    ('LISTEN', CONN_LISTENING), ('ESTABLISHED', CONN_CONNECTED), ('SYN_SENT', CONN_CONNECTING),
    ('SYN_RECV', CONN_CONNECTING), ('TIME_WAIT', CONN_CLOSING), ('CLOSE_WAIT', CONN_CLOSING),
    ('FIN_WAIT1', CONN_CLOSING), ('LAST_ACK', CONN_CLOSING), ('CLOSING', CONN_CLOSING)])
def test_tcp_states_become_plain_ones(fake_ps, status, state):
    fake_ps.everything = [owned(1, status=status)]
    fake_ps.programs = [FakeProgram(1, 'p', [])]
    assert BasePlatform(ps=fake_ps).connections().items[0].state == state


def test_udp_ports_are_open_never_connected(fake_ps):
    fake_ps.everything = [owned(1, kind=UDP, status='NONE', raddr=())]
    fake_ps.programs = [FakeProgram(1, 'p', [])]
    found = BasePlatform(ps=fake_ps).connections().items[0]
    assert (found.protocol, found.state, found.remote_address, found.remote_port) == ('udp', CONN_OPEN, '', None)


def test_a_computer_that_will_not_say_at_all_says_not_supported(fake_ps):
    fake_ps.everything = OSError('no such table')
    assert BasePlatform(ps=fake_ps).connections() == Unavailable(NOT_SUPPORTED)
    fake_ps.everything = AccessDenied()

    def broken(attrs=None):
        raise OSError('cannot list programs')
    fake_ps.process_iter = broken
    assert BasePlatform(ps=fake_ps).connections() == Unavailable(NOT_SUPPORTED)


def test_the_real_computer_answers_without_admin_and_without_crashing():
    """Reads the real process list of the computer running the tests (read-only; no admin; no network traffic)."""
    from core import platform
    platform.use(None)
    found = platform.current().connections()
    assert isinstance(found, (ConnectionList, Unavailable))
    if isinstance(found, ConnectionList):
        assert all(c.protocol in ('tcp', 'udp') and isinstance(c.local_port, int) for c in found.items)
