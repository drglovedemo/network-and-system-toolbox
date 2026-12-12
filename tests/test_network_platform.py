"""The network path of the platform layer: ping without admin and without reading translated text, the router address,
the kind of connection and the DNS servers. Fake OS answers everywhere; two checks use the real Windows IP Helper
library (only on Windows)."""
from __future__ import annotations

import json
import socket
import struct
import sys
import types

import pytest

from core import platform
from core.errors import ProgramProblem
from core.platform import (CONNECTION_OTHER, CONNECTION_UNKNOWN, CONNECTION_WIFI, CONNECTION_WIRED, NO_DNS, NO_GATEWAY,
                           NO_PING, NO_WIFI, NOT_SUPPORTED, PING_TIMEOUT, PING_UNREACHABLE, WIFI_LOCATION, PingResult,
                           Unavailable, WifiLink, icmp, process)
from core.platform.common import BasePlatform
from core.platform.mac import (MacPlatform, connection_kind, parse_airport, parse_hardware_ports, parse_route_get)
from core.platform.windows import (IpHelper, WindowsPlatform, WlanReading, connection_kind as windows_kind,
                                   ping_result)


class Clock:
    def __init__(self):
        self.now = 10.0

    def __call__(self):
        return self.now


class FakeSocket:
    """An ICMP socket that answers from a script of (seconds that pass, what arrives). 'reply' echoes our request."""

    def __init__(self, clock, script, refuse_send=False):
        self.clock, self.script, self.refuse_send = clock, list(script), refuse_send
        self.sent = None
        self.closed = False

    def settimeout(self, seconds):
        pass

    def sendto(self, packet, address):
        if self.refuse_send:
            raise OSError('network is unreachable')
        self.sent = packet

    def recvfrom(self, size):
        passes, kind = self.script.pop(0)
        self.clock.now += passes
        if kind == 'timeout':
            raise TimeoutError()
        token = self.sent[8:]
        if kind == 'reply':
            return b'\x00\x00\x00\x00' + self.sent[4:], ('1.1.1.1', 0)
        if kind == 'reply_with_ip_header':
            return b'\x45' + b'\0' * 19 + b'\x00\x00\x00\x00' + self.sent[4:], ('1.1.1.1', 0)
        if kind == 'other_reply':                 # somebody else's ping reply: not ours
            return b'\x00\x00\x00\x00\x00\x01\x00\x01' + b'someone-else-', ('8.8.8.8', 0)
        if kind == 'unreachable':                 # "destination unreachable" quoting our packet
            return b'\x03\x01\x00\x00\x00\x00\x00\x00' + b'\x45' + b'\0' * 19 + self.sent, ('192.168.1.1', 0)
        raise AssertionError(kind + token.hex())

    def close(self):
        self.closed = True


def sockets_for(clock, script, refuse_send=False, made=None):
    def make(family, kind, protocol):
        sock = FakeSocket(clock, script, refuse_send)
        if made is not None:
            made.append(sock)
        return sock
    return make


# ----- ICMP over an unprivileged socket (Mac, Linux) -----

def test_checksum_of_a_packet_with_its_own_checksum_is_zero():
    packet = icmp.build_echo(b'abcdefgh', 7)
    assert icmp.checksum(packet) == 0
    assert packet[0] == icmp.ECHO_REQUEST and struct.unpack('!H', packet[6:8])[0] == 7


@pytest.mark.parametrize('script, ok, reason', [
    ([(0.012, 'reply')], True, ''),
    ([(0.012, 'reply_with_ip_header')], True, ''),                 # macOS puts the IP header in front
    ([(0.2, 'other_reply'), (0.015, 'reply')], True, ''),         # somebody else's reply is skipped
    ([(1.5, 'timeout')], False, PING_TIMEOUT),
    ([(0.3, 'other_reply'), (0.8, 'other_reply')], False, PING_TIMEOUT),   # only noise until the time is up
    ([(0.02, 'unreachable')], False, PING_UNREACHABLE),
])
def test_socket_ping_answers_are_results(script, ok, reason):
    clock, made = Clock(), []
    result = icmp.socket_ping('1.1.1.1', 1.0, sock_factory=sockets_for(clock, script, made=made), clock=clock)
    assert result.ok is ok and result.reason == reason
    assert (result.ms is not None) is ok
    assert made[0].closed


def test_socket_ping_measures_the_delay():
    clock = Clock()
    result = icmp.socket_ping('1.1.1.1', 1.0, sock_factory=sockets_for(clock, [(0.0125, 'reply')]), clock=clock)
    assert result.ms == pytest.approx(12.5)


def test_socket_ping_with_no_route_is_unreachable_not_an_error():
    clock = Clock()
    result = icmp.socket_ping('1.1.1.1', 1.0, sock_factory=sockets_for(clock, [], refuse_send=True), clock=clock)
    assert result == PingResult(False, None, PING_UNREACHABLE)


def test_a_system_that_refuses_the_socket_raises_ping_not_allowed():
    def refuse(*args):
        raise PermissionError('not allowed')
    with pytest.raises(icmp.PingNotAllowed):
        icmp.socket_ping('1.1.1.1', 1.0, sock_factory=refuse)


@pytest.mark.parametrize('text', ['64 bytes from 1.1.1.1: icmp_seq=0 ttl=57 time=12.345 ms',
                                  '64 bytes from 1.1.1.1: icmp_seq=0 ttl=57 time=12,345 ms'])
def test_ping_program_output_is_read_by_its_time_not_by_words(text):
    assert icmp.parse_ping_output(0, text) == PingResult(True, 12.345)


@pytest.mark.parametrize('code, text, reason', [
    (2, 'Request timeout for icmp_seq 0', PING_TIMEOUT),
    (2, '', PING_TIMEOUT),
    (68, 'ping: cannot resolve: Unknown host', PING_TIMEOUT),
    (2, 'ping: sendto: No route to host', PING_UNREACHABLE),
    (2, 'ping: sendto: Network is down', PING_UNREACHABLE),
])
def test_ping_program_without_a_time_is_a_lost_ping(code, text, reason):
    result = icmp.parse_ping_output(code, text)
    assert not result.ok and result.reason == reason


# ----- the base platform (Linux and anything else) -----

def test_base_platform_pings_through_the_socket(fake_ps):
    clock = Clock()
    system = BasePlatform(ps=fake_ps, sockets=sockets_for(clock, [(0.004, 'reply')]), clock=clock)
    assert system.ping('192.168.1.1') == PingResult(True, pytest.approx(4.0))


def test_base_platform_says_when_pinging_is_not_allowed(fake_ps):
    def refuse(*args):
        raise PermissionError('no')
    assert BasePlatform(ps=fake_ps, sockets=refuse).ping('1.1.1.1') == Unavailable(NO_PING)


@pytest.mark.parametrize('host', ['', 'router', 'not an address', '::1', '999.1.1.1'])
def test_a_host_that_is_not_an_ipv4_address_is_unreachable_without_asking_the_os(fake_ps, host):
    system = BasePlatform(ps=fake_ps, sockets=lambda *a: pytest.fail('no socket should be opened'))
    assert system.ping(host) == PingResult(False, None, PING_UNREACHABLE)


def test_base_platform_knows_no_router_and_an_unknown_connection(fake_ps):
    system = BasePlatform(ps=fake_ps)
    assert system.default_gateway() == Unavailable(NOT_SUPPORTED)
    assert system.connection_type() == CONNECTION_UNKNOWN


# ----- DNS servers -----

def test_dns_servers_come_from_the_system_settings(fake_ps):
    system = BasePlatform(ps=fake_ps, dns_config=lambda: types.SimpleNamespace(nameservers=['192.168.1.1', '8.8.8.8']))
    assert system.dns_servers() == ['192.168.1.1', '8.8.8.8']


def test_scoped_link_local_addresses_are_left_out(fake_ps):
    system = BasePlatform(ps=fake_ps, dns_config=lambda: types.SimpleNamespace(nameservers=['fe80::1%12', '9.9.9.9']))
    assert system.dns_servers() == ['9.9.9.9']


@pytest.mark.parametrize('config', [lambda: types.SimpleNamespace(nameservers=[]), lambda: 1 / 0])
def test_no_dns_servers_or_an_unreadable_setting_is_unavailable(fake_ps, config):
    assert BasePlatform(ps=fake_ps, dns_config=config).dns_servers() == Unavailable(NO_DNS)


# ----- Windows: IP Helper answers (a fake with the same three methods) -----

class FakeIpHelper:
    def __init__(self, status=0, route=('192.168.1.1', 12), if_type=71, error=None):
        self.status, self.route, self.if_type, self.error = status, route, if_type, error
        self.asked = []

    def echo(self, address, timeout_ms):
        self.asked.append((address, timeout_ms))
        if self.error:
            raise self.error
        return self.status

    def best_route(self, destination):
        if self.error:
            raise self.error
        return self.route

    def interface_type(self, index):
        return self.if_type


def windows(fake, fake_ps, clock=None):
    return WindowsPlatform(ps=fake_ps, iphelper=fake, clock=clock or Clock())


@pytest.mark.parametrize('status, ok, reason', [
    (0, True, ''),
    (11010, False, PING_TIMEOUT),          # IP_REQ_TIMED_OUT
    (11002, False, PING_UNREACHABLE),      # network unreachable
    (11003, False, PING_UNREACHABLE),      # host unreachable
    (11013, False, PING_UNREACHABLE),      # TTL expired
    (11050, False, PING_UNREACHABLE),      # general failure: no working network
])
def test_windows_ping_codes_become_results_in_every_language(status, ok, reason):
    result = ping_result(status, 7.0)
    assert result.ok is ok and result.reason == reason and (result.ms == 7.0) is ok


def test_windows_ping_measures_with_its_own_clock(fake_ps):
    clock = Clock()

    class Slow(FakeIpHelper):
        def echo(self, address, timeout_ms):
            clock.now += 0.0183
            return super().echo(address, timeout_ms)

    helper = Slow()
    result = windows(helper, fake_ps, clock).ping('1.1.1.1', 1.0)
    assert result.ok and result.ms == pytest.approx(18.3)
    assert helper.asked == [('1.1.1.1', 1000)]


def test_windows_ping_rejects_what_is_not_an_address(fake_ps):
    helper = FakeIpHelper()
    assert windows(helper, fake_ps).ping('router.local') == PingResult(False, None, PING_UNREACHABLE)
    assert helper.asked == []


def test_windows_without_the_ip_helper_library_cannot_ping(fake_ps):
    assert windows(FakeIpHelper(error=OSError('no dll')), fake_ps).ping('1.1.1.1') == Unavailable(NO_PING)


def test_windows_router_and_connection_type(fake_ps):
    system = windows(FakeIpHelper(route=('192.168.100.1', 13), if_type=6), fake_ps)
    assert system.default_gateway() == '192.168.100.1'
    assert system.connection_type() == CONNECTION_WIRED
    assert windows(FakeIpHelper(if_type=71), fake_ps).connection_type() == CONNECTION_WIFI


@pytest.mark.parametrize('route', [None, (None, 5)])
def test_windows_without_a_router_says_why(fake_ps, route):
    system = windows(FakeIpHelper(route=route), fake_ps)
    assert system.default_gateway() == Unavailable(NO_GATEWAY)


def test_windows_helper_failure_is_not_a_crash(fake_ps):
    system = windows(FakeIpHelper(error=OSError('boom')), fake_ps)
    assert system.default_gateway() == Unavailable(NO_GATEWAY)
    assert system.connection_type() == CONNECTION_UNKNOWN


@pytest.mark.parametrize('if_type, kind', [(6, CONNECTION_WIRED), (71, CONNECTION_WIFI), (131, CONNECTION_OTHER),
                                           (243, CONNECTION_OTHER), (None, CONNECTION_UNKNOWN)])
def test_windows_interface_types(if_type, kind):
    assert windows_kind(if_type) == kind


@pytest.mark.skipif(sys.platform != 'win32', reason='the IP Helper library only exists on Windows')
def test_real_windows_can_ping_itself_without_admin():
    result = WindowsPlatform().ping('127.0.0.1', 2.0)
    assert result.ok and result.ms >= 0


@pytest.mark.skipif(sys.platform != 'win32', reason='the IP Helper library only exists on Windows')
def test_real_windows_answers_about_its_route_without_crashing():
    found = IpHelper().best_route('1.1.1.1')
    assert found is None or (isinstance(found[1], int) and (found[0] is None or socket.inet_aton(found[0])))


# ----- Mac: saved command outputs -----

ROUTE_GET = '''   route to: default
destination: default
       mask: default
    gateway: 192.168.1.1
  interface: en0
      flags: <UP,GATEWAY,DONE,STATIC,PRCLONING,GLOBAL>
'''
PORTS = '''Hardware Ports:

Hardware Port: Ethernet Adapter (en4)
Device: en4
Ethernet Address: aa:bb:cc:dd:ee:ff

Hardware Port: Wi-Fi
Device: en0
Ethernet Address: 11:22:33:44:55:66

Hardware Port: Thunderbolt Bridge
Device: bridge0
Ethernet Address: N/A
'''


def mac_runner(answers):
    calls = []

    def run(args, timeout=10.0):
        calls.append([str(a) for a in args])
        for key, (code, out) in answers.items():
            if key in str(args[0]) or key in args:
                return process.Result(code, out, '')
        return process.Result(1, '', '')
    run.calls = calls
    return run


def test_parse_route_get_and_hardware_ports():
    assert parse_route_get(ROUTE_GET) == ('192.168.1.1', 'en0')
    assert parse_route_get('route: writing to routing socket: not in table') == (None, None)
    assert parse_hardware_ports(PORTS) == {'en4': 'Ethernet Adapter (en4)', 'en0': 'Wi-Fi', 'bridge0': 'Thunderbolt Bridge'}


@pytest.mark.parametrize('port, kind', [('Wi-Fi', CONNECTION_WIFI), ('AirPort', CONNECTION_WIFI),
                                        ('Ethernet Adapter (en4)', CONNECTION_WIRED), ('USB 10/100/1000 LAN', CONNECTION_WIRED),
                                        ('iPhone USB', CONNECTION_OTHER), (None, CONNECTION_UNKNOWN)])
def test_mac_connection_kinds(port, kind):
    assert connection_kind(port) == kind


def make_mac(fake_ps, answers, **kwargs):
    return MacPlatform(ps=fake_ps, runner=mac_runner(answers), which=lambda name: f'/sbin/{name}', **kwargs)


def test_mac_router_and_wifi(fake_ps):
    system = make_mac(fake_ps, {'route': (0, ROUTE_GET), 'networksetup': (0, PORTS)})
    assert system.default_gateway() == '192.168.1.1'
    assert system.connection_type() == CONNECTION_WIFI


def test_mac_without_a_default_route(fake_ps):
    system = make_mac(fake_ps, {'route': (1, 'route: writing to routing socket: not in table')})
    assert system.default_gateway() == Unavailable(NO_GATEWAY)
    assert system.connection_type() == CONNECTION_UNKNOWN


def test_mac_route_program_that_cannot_run_is_no_router(fake_ps):
    def broken(args, timeout=10.0):
        raise ProgramProblem('cannot start')
    system = MacPlatform(ps=fake_ps, runner=broken, which=lambda name: '/sbin/route')
    assert system.default_gateway() == Unavailable(NO_GATEWAY)


def test_mac_pings_through_the_socket_first(fake_ps):
    clock = Clock()
    system = make_mac(fake_ps, {}, sockets=sockets_for(clock, [(0.02, 'reply')]), clock=clock)
    assert system.ping('1.1.1.1').ok
    assert system.runner.calls == []


def test_mac_falls_back_to_the_ping_program_when_the_socket_is_refused(fake_ps):
    def refuse(*args):
        raise PermissionError('no')
    out = '64 bytes from 1.1.1.1: icmp_seq=0 ttl=57 time=21.5 ms\n'
    system = make_mac(fake_ps, {'ping': (0, out)}, sockets=refuse)
    assert system.ping('1.1.1.1', 1.0) == PingResult(True, 21.5)
    assert system.runner.calls[0][1:] == ['-n', '-c', '1', '-W', '1000', '1.1.1.1']


def test_mac_without_any_way_to_ping(fake_ps):
    def refuse(*args):
        raise PermissionError('no')
    system = MacPlatform(ps=fake_ps, runner=mac_runner({}), which=lambda name: None, sockets=refuse)
    system.known_places = lambda name: []
    assert system.ping('1.1.1.1') == Unavailable(NO_PING)


def test_every_platform_answers_the_same_network_questions(fake_ps):
    for name in ('win32', 'darwin', 'linux'):
        system = platform.for_system(name)
        for method in ('default_gateway', 'connection_type', 'ping', 'dns_servers', 'wifi_link'):
            assert callable(getattr(system, method))


def test_setting_the_app_identity_never_fails_and_is_a_no_op_off_windows(fake_ps):
    BasePlatform(ps=fake_ps).set_app_identity('X.Y')
    MacPlatform(ps=fake_ps).set_app_identity('X.Y')
    WindowsPlatform(ps=fake_ps).set_app_identity('HealthMultitoolTest.App')


# ----- the Wi-Fi link (signal and link speed; the network's name is never read) -----

class FakeWlan:
    def __init__(self, reading=None, error=None):
        self.reading, self.error = reading, error

    def read(self):
        if self.error:
            raise self.error
        return self.reading


@pytest.mark.parametrize('rssi, signal', [(-30, 100), (-50, 100), (-61, 78), (-75, 50), (-100, 0), (-110, 0)])
def test_signal_quality_from_strength_is_counted_like_windows(rssi, signal):
    assert platform.signal_from_rssi(rssi) == signal


@pytest.mark.parametrize('reading, expected', [
    (WlanReading(0, 78, -61, 866700), WifiLink(78, -61, 866.7)),
    (WlanReading(0, 78, None, 0), WifiLink(78, None, None)),
    (WlanReading(0, None, -75, None), WifiLink(50, -75, None)),         # only the strength was allowed
    (WlanReading(5), Unavailable(WIFI_LOCATION)),                        # Windows 11 without Location permission
    (WlanReading(87), Unavailable(NOT_SUPPORTED)),
    (None, Unavailable(NO_WIFI))])                                       # no Wi-Fi adapter connected
def test_windows_wifi_link(fake_ps, reading, expected):
    system = WindowsPlatform(ps=fake_ps, iphelper=FakeIpHelper(), wlan=FakeWlan(reading))
    assert system.wifi_link() == expected


def test_windows_without_the_wifi_library(fake_ps):
    system = WindowsPlatform(ps=fake_ps, iphelper=FakeIpHelper(), wlan=FakeWlan(error=FileNotFoundError('wlanapi')))
    assert system.wifi_link() == Unavailable(NO_WIFI)


@pytest.mark.skipif(sys.platform != 'win32', reason='the real Native Wi-Fi library exists only on Windows')
def test_the_real_windows_wifi_library_answers_without_admin():
    found = WindowsPlatform().wifi_link()
    assert isinstance(found, WifiLink) or found.reason in (NO_WIFI, WIFI_LOCATION, NOT_SUPPORTED)


AIRPORT = {'SPAirPortDataType': [{
    'spairport_airport_interfaces': [
        {'_name': 'awdl0', 'spairport_status_information': 'spairport_status_connected'},
        {'_name': 'en0', 'spairport_status_information': 'spairport_status_connected',
         'spairport_current_network_information': {
             '_name': 'Home Network', 'spairport_network_channel': '149 (5GHz, 80MHz)', 'spairport_network_rate': 866,
             'spairport_signal_noise': '-61 dBm / -94 dBm', 'spairport_network_phymode': '802.11ac'}}],
    'spairport_software_information': {}}]}


def airport(**changes):
    data = json.loads(json.dumps(AIRPORT))
    data['SPAirPortDataType'][0]['spairport_airport_interfaces'][1].update(changes)
    return json.dumps(data)


def test_mac_wifi_link_without_the_network_name(fake_ps):
    system = make_mac(fake_ps, {'system_profiler': (0, json.dumps(AIRPORT))})
    link = system.wifi_link()
    assert link == WifiLink(78, -61, 866.0)
    assert 'Home Network' not in repr(link)
    assert system.runner.calls[0][1:] == ['-json', 'SPAirPortDataType']


def test_mac_wifi_details_hidden_or_not_connected(fake_ps):
    hidden = airport(spairport_current_network_information={'_name': '<redacted>'})
    assert parse_airport(hidden) == Unavailable(WIFI_LOCATION)
    gone = json.loads(airport())
    del gone['SPAirPortDataType'][0]['spairport_airport_interfaces'][1]['spairport_current_network_information']
    gone['SPAirPortDataType'][0]['spairport_airport_interfaces'][1]['spairport_status_information'] = 'spairport_status_off'
    gone['SPAirPortDataType'][0]['spairport_airport_interfaces'][0]['spairport_status_information'] = 'x'
    assert parse_airport(json.dumps(gone)) == Unavailable(NO_WIFI)
    assert parse_airport('not json') == Unavailable(NOT_SUPPORTED)
    assert parse_airport('[]') == Unavailable(NO_WIFI)
    assert make_mac(fake_ps, {}).wifi_link() == Unavailable(NOT_SUPPORTED)          # the program failed


def test_other_systems_do_not_read_wifi(fake_ps):
    assert BasePlatform(ps=fake_ps).wifi_link() == Unavailable(NOT_SUPPORTED)
