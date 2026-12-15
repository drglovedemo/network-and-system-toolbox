"""The platform side of Home devices (M7): the home network from psutil, saying hello (UDP), the Mac's Local Network
refusal, the neighbour table (Windows GetIpNetTable2 rows, Mac ``arp -an``) and names. Fake OS answers only, with
made-up addresses (10.0.0.x / 192.168.0.x) and documentation-range hardware addresses (00:00:5e:00:53:xx). One test
reads the real Windows table (skipped elsewhere) and checks only its shape: nothing of it is printed or kept."""
from __future__ import annotations

import errno
import socket
import sys
import types

import pytest

from core.platform import (LOCAL_NETWORK, NO_GATEWAY, NO_HOME_NETWORK, NOT_SUPPORTED, HomeNetwork, Neighbour,
                           Unavailable, process)
from core.platform.common import BasePlatform, hardware_text, unicast_hardware
from core.platform.mac import MacPlatform, parse_arp
from core.platform.windows import (NL_INCOMPLETE, NL_UNREACHABLE, WindowsPlatform, _neighbour_row_type,
                                   neighbours_from_rows)

LINK = -1           # psutil.AF_LINK on Windows


def entry(family, address, netmask=None):
    return types.SimpleNamespace(family=family, address=address, netmask=netmask, broadcast=None, ptp=None)


class Ps:
    AF_LINK = LINK

    def __init__(self, addresses, up=None):
        self.addresses, self.up = addresses, up or {}

    def net_if_addrs(self):
        return self.addresses

    def net_if_stats(self):
        return {name: types.SimpleNamespace(isup=self.up.get(name, True)) for name in self.addresses}


class Routed(BasePlatform):
    def __init__(self, gateway, **kwargs):
        super().__init__(**kwargs)
        self.gateway = gateway

    def default_gateway(self):
        return self.gateway


ADDRESSES = {
    'Loopback Pseudo-Interface 1': [entry(socket.AF_INET, '127.0.0.1', '255.0.0.0')],
    'vEthernet (WSL)': [entry(LINK, '00-00-5E-00-53-AA'), entry(socket.AF_INET, '10.0.5.1', '255.255.255.0')],
    'Ethernet': [entry(LINK, '00-00-5E-00-53-14'), entry(socket.AF_INET6, 'fe80::1', None),
                 entry(socket.AF_INET, '192.168.0.20', '255.255.255.0')],
}


# ----- the home network -----

def test_the_home_network_is_the_one_that_holds_the_router():
    found = Routed('192.168.0.1', ps=Ps(ADDRESSES)).home_network()
    assert found == HomeNetwork('192.168.0.20', 24, '192.168.0.1', '00:00:5e:00:53:14')


def test_no_router_and_a_router_on_no_local_network():
    assert Routed(Unavailable(NO_GATEWAY), ps=Ps(ADDRESSES)).home_network() == Unavailable(NO_GATEWAY)
    assert Routed('10.8.0.1', ps=Ps(ADDRESSES)).home_network() == Unavailable(NO_HOME_NETWORK)


def test_an_adapter_that_is_down_is_not_the_home_network():
    found = Routed('192.168.0.1', ps=Ps(ADDRESSES, up={'Ethernet': False})).home_network()
    assert found == Unavailable(NO_HOME_NETWORK)


def test_a_psutil_without_addresses_is_not_supported():
    assert Routed('192.168.0.1', ps=types.SimpleNamespace()).home_network() == Unavailable(NOT_SUPPORTED)


# ----- hardware addresses -----

@pytest.mark.parametrize('raw, text', [(b'\x00\x00\x5e\x00\x53\x01', '00:00:5e:00:53:01'),
                                       ('00-00-5E-00-53-0A', '00:00:5e:00:53:0a'), ('0:0:5e:0:53:b', '00:00:5e:00:53:0b'),
                                       ('(incomplete)', ''), (b'\x00\x00\x5e', ''), ('zz:00:5e:00:53:01', '')])
def test_hardware_text(raw, text):
    assert hardware_text(raw) == text


@pytest.mark.parametrize('text, unicast', [('00:00:5e:00:53:01', True), ('02:00:5e:00:53:01', True),
                                           ('ff:ff:ff:ff:ff:ff', False), ('01:00:5e:00:00:fb', False),
                                           ('00:00:00:00:00:00', False), ('', False)])
def test_only_real_devices_count(text, unicast):
    assert unicast_hardware(text) is unicast


# ----- saying hello -----

class Sock:
    def __init__(self, error=None):
        self.error, self.sent, self.closed = error, [], False

    def sendto(self, data, where):
        if self.error:
            raise self.error
        self.sent.append((data, where))

    def close(self):
        self.closed = True


def factory(sock):
    def make(family, kind, *args):
        assert family == socket.AF_INET and kind == socket.SOCK_DGRAM
        return sock
    return make


def test_hello_is_one_empty_udp_message_to_the_discard_port():
    sock = Sock()
    assert BasePlatform(ps=Ps({}), sockets=factory(sock)).touch('192.168.0.5') is True
    assert sock.sent == [(b'', ('192.168.0.5', 9))] and sock.closed


@pytest.mark.parametrize('code', [errno.EHOSTUNREACH, errno.EPERM])
def test_a_refused_hello_is_just_false_on_windows_and_local_network_on_a_mac(code):
    error = OSError(code, 'refused')
    assert WindowsPlatform(ps=Ps({}), sockets=factory(Sock(error))).touch('192.168.0.5') is False
    mac = MacPlatform(ps=Ps({}), sockets=factory(Sock(error)))
    assert mac.touch('192.168.0.5') == Unavailable(LOCAL_NETWORK)


def test_other_send_errors_on_a_mac_are_not_a_permission_problem():
    mac = MacPlatform(ps=Ps({}), sockets=factory(Sock(OSError(errno.ENOBUFS, 'busy'))))
    assert mac.touch('192.168.0.5') is False


def test_no_udp_socket_at_all_is_not_supported():
    def refuse(*args):
        raise OSError('no')
    assert BasePlatform(ps=Ps({}), sockets=refuse).touch('192.168.0.5') == Unavailable(NOT_SUPPORTED)


# ----- the neighbour table: Windows -----

ROWS = [('192.168.0.1', b'\x00\x00\x5e\x00\x53\x01', 5),            # reachable
        ('192.168.0.5', b'\x00\x00\x5e\x00\x53\x05', 4),            # stale: still a device that answered
        ('192.168.0.6', b'\x00\x00\x00\x00\x00\x00', NL_UNREACHABLE),
        ('192.168.0.7', b'\x00\x00\x5e\x00\x53\x07', NL_INCOMPLETE),
        ('192.168.0.255', b'\xff\xff\xff\xff\xff\xff', 6),          # permanent broadcast entry
        ('224.0.0.251', b'\x01\x00\x5e\x00\x00\xfb', 6),            # multicast
        ('10.0.0.9', b'\x02\x00\x5e\x00\x53\x09', 2)]               # probing, private hardware address


def test_windows_rows_keep_only_devices_that_answered():
    assert neighbours_from_rows(ROWS) == [Neighbour('192.168.0.1', '00:00:5e:00:53:01'),
                                          Neighbour('192.168.0.5', '00:00:5e:00:53:05'),
                                          Neighbour('10.0.0.9', '02:00:5e:00:53:09')]


def test_windows_rows_answered_keeps_only_entries_confirmed_just_now():
    # stale (4) and probing (2) entries may be devices that left: the re-check after the hellos leaves them out
    assert neighbours_from_rows(ROWS, answered=True) == [Neighbour('192.168.0.1', '00:00:5e:00:53:01')]
    system = WindowsPlatform(ps=Ps({}))
    system.neighbour_table = types.SimpleNamespace(read=lambda: ROWS)
    assert system.confirms_neighbours and system.neighbours(answered=True) == [Neighbour('192.168.0.1',
                                                                                          '00:00:5e:00:53:01')]


def test_windows_reads_the_table_through_its_reader_and_survives_a_failure():
    system = WindowsPlatform(ps=Ps({}))
    system.neighbour_table = types.SimpleNamespace(read=lambda: ROWS[:1])
    assert system.neighbours() == [Neighbour('192.168.0.1', '00:00:5e:00:53:01')]

    def broken():
        raise OSError(87, 'GetIpNetTable2')
    system.neighbour_table = types.SimpleNamespace(read=broken)
    assert system.neighbours() == Unavailable(NOT_SUPPORTED)


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows sizes: c_ulong is 8 bytes on a Mac')
def test_the_windows_row_layout_is_88_bytes():
    import ctypes
    assert ctypes.sizeof(_neighbour_row_type()) == 88


@pytest.mark.skipif(sys.platform != 'win32', reason='the real IP Helper is only on Windows')
def test_the_real_windows_table_can_be_read():
    found = WindowsPlatform().neighbours()          # only read: nothing is sent; nothing of it is printed
    assert isinstance(found, list) and all(isinstance(n, Neighbour) and unicast_hardware(n.hardware) for n in found)


# ----- the neighbour table: Mac -----

ARP = """? (192.168.0.1) at 0:0:5e:0:53:1 on en0 ifscope [ethernet]
? (192.168.0.5) at 0:0:5e:0:53:5 on en0 ifscope [ethernet]
? (192.168.0.7) at (incomplete) on en0 ifscope [ethernet]
? (192.168.0.255) at ff:ff:ff:ff:ff:ff on en0 ifscope [ethernet]
? (224.0.0.251) at 1:0:5e:0:0:fb on en0 ifscope permanent [ethernet]
? (169.254.1.9) at 2:0:5e:0:53:9 on en0 [ethernet]
"""


def test_mac_arp_lines_keep_only_complete_device_entries():
    assert parse_arp(ARP) == [Neighbour('192.168.0.1', '00:00:5e:00:53:01'),
                              Neighbour('192.168.0.5', '00:00:5e:00:53:05'),
                              Neighbour('169.254.1.9', '02:00:5e:00:53:09')]


def mac(code=0, out=ARP, error=None):
    calls = []

    def run(args, timeout=10.0):
        calls.append([str(a) for a in args])
        if error:
            raise error
        return process.Result(code, out, '')
    return MacPlatform(ps=Ps({}), runner=run, which=lambda name: f'/usr/sbin/{name}'), calls


def test_mac_runs_arp_with_numbers_only():
    system, calls = mac()
    assert len(system.neighbours()) == 3
    assert [c[1:] for c in calls] == [['-an']] and calls[0][0].replace('\\', '/') == '/usr/sbin/arp'


def test_mac_arp_that_fails_is_not_supported():
    from core.errors import ProgramProblem
    assert mac(code=1)[0].neighbours() == Unavailable(NOT_SUPPORTED)
    assert mac(error=ProgramProblem('slow'))[0].neighbours() == Unavailable(NOT_SUPPORTED)
    no_arp = MacPlatform(ps=Ps({}), which=lambda name: None)
    no_arp.known_places = lambda name: []
    assert no_arp.neighbours() == Unavailable(NOT_SUPPORTED)


# ----- names -----

def test_names_come_from_the_network_or_are_empty():
    system = BasePlatform(ps=Ps({}))
    system.reverse_lookup = lambda address: ('printer.home.', [], [address])
    assert system.host_name('192.168.0.9') == 'printer.home'
    system.reverse_lookup = lambda address: (address, [], [address])
    assert system.host_name('192.168.0.9') == ''

    def unknown(address):
        raise socket.herror(1, 'Unknown host')
    system.reverse_lookup = unknown
    assert system.host_name('192.168.0.9') == ''


def test_other_systems_have_no_neighbour_table():
    assert BasePlatform(ps=Ps({})).neighbours() == Unavailable(NOT_SUPPORTED)
