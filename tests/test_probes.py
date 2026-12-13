"""The platform layer's traceroute probe (one test packet that may travel only so many hops): the ICMP socket reading
(Mac) with packets built like the ones a real Mac delivers, the Windows IP Helper answer codes, and the platforms
around them. Fake sockets and a fake IP Helper: no packet is sent. One check calls the real Windows IP Helper (skipped
elsewhere)."""
from __future__ import annotations

import socket
import struct
import sys

import pytest

from core.platform import (NO_PING, NOT_SUPPORTED, PROBE_HOP, PROBE_REACHED, PROBE_TIMEOUT, PROBE_UNREACHABLE,
                           HopProbe, Unavailable, icmp)
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform
from core.platform.windows import (IP_DEST_UNREACHABLE, IP_REQ_TIMED_OUT, IP_SUCCESS, IP_TTL_EXPIRED_TRANSIT,
                                   WindowsPlatform, probe_result)
from tests.test_network_platform import Clock

US, ROUTER, FAR_ROUTER, SITE = '192.0.2.10', '192.0.2.1', '198.51.100.1', '203.0.113.9'


def ip_header(source, destination, length, protocol=1):
    """A 20-byte IPv4 header (checksum left at zero: the code under test never reads it)."""
    return (struct.pack('!BBHHHBBH', 0x45, 0, length, 0, 0, 64, protocol, 0)
            + socket.inet_aton(source) + socket.inet_aton(destination))


def error_packet(kind, sent, host, sender=ROUTER, with_ip_header=True):
    """What a router sends back when it drops our packet: ICMP type ``kind``, then our IP header and the first 8
    bytes of our message (nothing more, as routers do), as a Mac hands it over (IP header in front)."""
    message = bytes([kind, 0, 0, 0, 0, 0, 0, 0]) + ip_header(US, host, 20 + len(sent)) + sent[:8]
    return (ip_header(sender, US, 20 + len(message)) if with_ip_header else b'') + message


class ProbeSocket:
    """An ICMP socket with a hop limit. ``script``: (seconds that pass, what arrives, who sent it); what arrives is
    'reply', 'hop', 'unreachable', 'hop_other' (an answer to somebody else's probe), 'hop_elsewhere' (our number,
    another destination), 'not_icmp_we_know' or 'timeout'."""

    def __init__(self, clock, script, sequence_of, refuse_send=False, refuse_ttl=False):
        self.clock, self.script, self.refuse_send, self.refuse_ttl = clock, list(script), refuse_send, refuse_ttl
        self.options, self.sent, self.closed, self.host = [], None, False, None

    def setsockopt(self, level, name, value):
        if self.refuse_ttl:
            raise PermissionError('not allowed')
        self.options.append((level, name, value))

    def settimeout(self, seconds):
        pass

    def sendto(self, packet, address):
        if self.refuse_send:
            raise OSError('network is unreachable')
        self.sent, self.host = packet, address[0]

    def recvfrom(self, size):
        passes, kind, sender = self.script.pop(0)
        self.clock.now += passes
        if kind == 'timeout':
            raise TimeoutError()
        if kind == 'reply':
            return ip_header(sender, US, 28 + 8) + b'\x00\x00\x00\x00' + self.sent[4:], (sender, 0)
        if kind == 'hop':
            return error_packet(11, self.sent, self.host, sender), (sender, 0)
        if kind == 'hop_without_ip_header':
            return error_packet(11, self.sent, self.host, sender, with_ip_header=False), (sender, 0)
        if kind == 'unreachable':
            return error_packet(3, self.sent, self.host, sender), (sender, 0)
        if kind == 'hop_other':
            other = self.sent[:6] + struct.pack('!H', (struct.unpack('!H', self.sent[6:8])[0] + 1) & 0xFFFF)
            return error_packet(11, other + self.sent[8:], self.host, sender), (sender, 0)
        if kind == 'hop_elsewhere':
            return error_packet(11, self.sent, '203.0.113.200', sender), (sender, 0)
        if kind == 'echo_request_from_someone':
            return ip_header(sender, US, 36) + b'\x08\x00\x00\x00\x00\x00\x00\x01' + b'12345678', (sender, 0)
        raise AssertionError(kind)

    def close(self):
        self.closed = True


def sockets_for(clock, script, made=None, **options):
    def make(family, kind, protocol):
        sock = ProbeSocket(clock, script, None, **options)
        if made is not None:
            made.append(sock)
        return sock
    return make


def probe(script, ttl=3, timeout=1.0, host=SITE, made=None, **options):
    clock = Clock()
    return icmp.socket_probe(host, ttl, timeout, sock_factory=sockets_for(clock, script, made, **options), clock=clock,
                             sequence=77)


# ----- reading what comes back -----

SENT = icmp.build_echo(b'12345678', 77)


@pytest.mark.parametrize('packet, expected', [
    (error_packet(11, SENT, SITE), 'hop'),
    (error_packet(11, SENT, SITE, with_ip_header=False), 'hop'),                  # Linux style: no IP header in front
    (error_packet(3, SENT, SITE), 'unreachable'),
    (ip_header(SITE, US, 36) + b'\x00\x00\x00\x00' + SENT[4:], 'reply'),
    (error_packet(11, icmp.build_echo(b'12345678', 78), SITE), None),                # an answer to another probe
    (error_packet(11, SENT, '203.0.113.200'), None),                                 # same number, other destination
    (error_packet(5, SENT, SITE), None),                                             # a redirect is not an answer
    (ip_header(SITE, US, 36) + b'\x00\x00\x00\x00' + icmp.build_echo(b'12345678', 78)[4:], None),
    (ip_header(SITE, US, 36) + b'\x00\x00\x00\x00' + SENT[4:8] + b'XXXXXXXX', None),    # our number, not our token
    (error_packet(11, SENT, SITE)[:30], None),                                       # cut short
    (b'', None), (b'\x00\x01', None)])
def test_which_packets_answer_our_probe(packet, expected):
    assert icmp.read_probe_packet(packet, b'12345678', 77, SITE) == expected


# ----- one probe over an ICMP socket -----

def test_the_router_where_the_hop_limit_runs_out_is_a_hop_with_its_address_and_time():
    made = []
    result = probe([(0.0123, 'hop', ROUTER)], ttl=5, made=made)
    assert result.kind == PROBE_HOP and result.address == ROUTER and result.ms == pytest.approx(12.3)
    assert made[0].options == [(socket.IPPROTO_IP, socket.IP_TTL, 5)] and made[0].closed
    assert made[0].host == SITE and made[0].sent[6:8] == struct.pack('!H', 77)       # the probe carries our number


def test_the_site_answering_is_reached_at_its_own_address():
    result = probe([(0.02, 'reply', SITE)])
    assert result.kind == PROBE_REACHED and result.address == SITE and result.ms == pytest.approx(20.0)


def test_a_router_saying_no_way_on_is_unreachable_with_its_address():
    result = probe([(0.01, 'unreachable', FAR_ROUTER)])
    assert result.kind == PROBE_UNREACHABLE and result.address == FAR_ROUTER


def test_answers_to_other_probes_and_other_traffic_are_skipped():
    script = [(0.1, 'hop_other', FAR_ROUTER), (0.1, 'hop_elsewhere', FAR_ROUTER),
              (0.1, 'echo_request_from_someone', FAR_ROUTER), (0.05, 'hop_without_ip_header', ROUTER)]
    result = probe(script)
    assert result.kind == PROBE_HOP and result.address == ROUTER and result.ms == pytest.approx(350.0)


@pytest.mark.parametrize('script', [[(1.5, 'timeout', '')], [(0.6, 'hop_other', ROUTER), (0.6, 'hop_other', ROUTER)]])
def test_no_answer_in_time_is_a_timeout_result_not_an_error(script):
    result = probe(script)
    assert result == HopProbe(PROBE_TIMEOUT)


def test_no_route_out_is_unreachable_not_an_error():
    assert probe([], refuse_send=True) == HopProbe(PROBE_UNREACHABLE)


def test_a_system_that_refuses_the_socket_or_the_hop_limit_raises_ping_not_allowed():
    def refuse(*args):
        raise PermissionError('not allowed')
    with pytest.raises(icmp.PingNotAllowed):
        icmp.socket_probe(SITE, 3, 1.0, sock_factory=refuse)
    made = []
    with pytest.raises(icmp.PingNotAllowed):
        probe([], refuse_ttl=True, made=made)
    assert made[0].closed


# ----- the platforms -----

def test_the_mac_probes_with_a_fresh_number_each_time(fake_ps):
    clock, made = Clock(), []
    script = [(0.01, 'hop', ROUTER)]

    def make(family, kind, protocol):
        sock = ProbeSocket(clock, list(script), None)
        made.append(sock)
        return sock
    mac = MacPlatform(ps=fake_ps, sockets=make, clock=clock)
    first, second = mac.probe(SITE, 2), mac.probe(SITE, 3)
    assert first.kind == second.kind == PROBE_HOP
    numbers = [struct.unpack('!H', sock.sent[6:8])[0] for sock in made]
    assert len(set(numbers)) == 2 and all(1 <= n <= 0xFFFF for n in numbers)
    assert [sock.options[0][2] for sock in made] == [2, 3]


def test_the_mac_without_permission_says_no_ping_and_other_than_ipv4_is_not_supported(fake_ps):
    def refuse(*args):
        raise PermissionError('not allowed')
    mac = MacPlatform(ps=fake_ps, sockets=refuse)
    assert mac.probe(SITE, 3) == Unavailable(NO_PING)
    assert mac.probe('2001:db8::1', 3) == Unavailable(NOT_SUPPORTED)
    assert mac.probe('example.com', 3) == Unavailable(NOT_SUPPORTED)


def test_a_computer_without_a_probe_says_not_supported(fake_ps):
    assert BasePlatform(ps=fake_ps).probe(SITE, 3) == Unavailable(NOT_SUPPORTED)


@pytest.mark.parametrize('status, address, expected', [
    (IP_SUCCESS, SITE, HopProbe(PROBE_REACHED, 20.0, SITE)),
    (IP_TTL_EXPIRED_TRANSIT, ROUTER, HopProbe(PROBE_HOP, 20.0, ROUTER)),
    (11014, ROUTER, HopProbe(PROBE_HOP, 20.0, ROUTER)),
    (IP_REQ_TIMED_OUT, '', HopProbe(PROBE_TIMEOUT)),
    (11003, FAR_ROUTER, HopProbe(PROBE_UNREACHABLE, 20.0, FAR_ROUTER)),           # destination host unreachable
    (11050, '', HopProbe(PROBE_UNREACHABLE)),                                      # general failure: no way out at all
    (1231, '', HopProbe(PROBE_UNREACHABLE))])                                      # Windows error: network unreachable
def test_windows_answer_codes_become_probes(status, address, expected):
    assert probe_result(status, address, 20.0) == expected


def test_every_unreachable_code_of_windows_is_covered():
    assert list(IP_DEST_UNREACHABLE) == [11002, 11003, 11004, 11005]
    assert all(probe_result(code, ROUTER, 5.0).kind == PROBE_UNREACHABLE for code in IP_DEST_UNREACHABLE)


class FakeIpHelper:
    def __init__(self, answers):
        self.answers, self.asked = list(answers), []

    def echo_hop(self, address, ttl, timeout_ms):
        self.asked.append((address, ttl, timeout_ms))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_windows_asks_for_a_probe_with_the_hop_limit_and_reads_the_answer(fake_ps):
    clock = Clock()

    class Helper(FakeIpHelper):
        def echo_hop(self, address, ttl, timeout_ms):
            clock.now += 0.0345
            return super().echo_hop(address, ttl, timeout_ms)
    helper = Helper([(IP_TTL_EXPIRED_TRANSIT, ROUTER), (IP_SUCCESS, SITE)])
    windows = WindowsPlatform(ps=fake_ps, iphelper=helper, clock=clock)
    assert windows.probe(SITE, 4, timeout=1.5) == HopProbe(PROBE_HOP, pytest.approx(34.5), ROUTER)
    assert windows.probe(SITE, 9).kind == PROBE_REACHED
    assert helper.asked == [(SITE, 4, 1500), (SITE, 9, 1000)]


def test_windows_without_the_ip_helper_says_no_ping_and_other_than_ipv4_is_not_supported(fake_ps):
    windows = WindowsPlatform(ps=fake_ps, iphelper=FakeIpHelper([OSError('no iphlpapi')]))
    assert windows.probe(SITE, 3) == Unavailable(NO_PING)
    assert windows.probe('2001:db8::1', 3) == Unavailable(NOT_SUPPORTED)


@pytest.mark.skipif(sys.platform != 'win32', reason='the IP Helper library only exists on Windows')
def test_real_windows_can_probe_itself_without_admin():
    answer = WindowsPlatform().probe('127.0.0.1', 1)
    assert answer.kind == PROBE_REACHED and answer.address == '127.0.0.1'
