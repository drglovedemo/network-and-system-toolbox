"""``platform.route_to``: through which kind of adapter traffic to an address leaves this computer (a VPN's tunnel, the
normal connection, or this computer itself). Saved ``route -n get`` outputs (Mac) and a fake IP Helper (Windows); one
check calls the real Windows IP Helper (skipped elsewhere). Nothing is sent: the routing table is only read."""
from __future__ import annotations

import sys

import pytest

from core.errors import ProgramProblem
from core.platform import (NO_GATEWAY, NOT_SUPPORTED, ROUTE_LOCAL, ROUTE_NORMAL, ROUTE_VPN, Unavailable)
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform, route_kind
from core.platform.windows import IpHelper, WindowsPlatform, tunnel_adapter
from tests.test_network_platform import FakeIpHelper, mac_runner

ROUTE_VIA_TUNNEL = '''   route to: 203.0.113.53
destination: default
       mask: default
    gateway: 10.64.0.1
  interface: utun4
      flags: <UP,GATEWAY,DONE,STATIC,PRIVATE>
'''
ROUTE_VIA_WIFI = '''   route to: 192.0.2.53
destination: 192.0.2.0
       mask: 255.255.255.0
  interface: en0
      flags: <UP,DONE,CLONING,STATIC>
'''
ROUTE_NONE = 'route: writing to routing socket: not in table\n'


def mac(fake_ps, answers, **kwargs):
    return MacPlatform(ps=fake_ps, runner=mac_runner(answers), which=lambda name: f'/sbin/{name}', **kwargs)


@pytest.mark.parametrize('interface, kind', [
    ('utun4', ROUTE_VPN), ('ipsec0', ROUTE_VPN), ('ppp0', ROUTE_VPN), ('tun0', ROUTE_VPN), ('wg0', ROUTE_VPN),
    ('en0', ROUTE_NORMAL), ('en4', ROUTE_NORMAL), ('bridge0', ROUTE_NORMAL), ('awdl0', ROUTE_NORMAL),
    ('lo0', ROUTE_LOCAL)])
def test_mac_interface_names_become_route_kinds(interface, kind):
    assert route_kind(interface) == kind


@pytest.mark.parametrize('output, kind', [(ROUTE_VIA_TUNNEL, ROUTE_VPN), (ROUTE_VIA_WIFI, ROUTE_NORMAL)])
def test_the_mac_reads_the_interface_of_the_route(fake_ps, output, kind):
    system = mac(fake_ps, {'route': (0, output)})
    assert system.route_to('192.0.2.53') == kind
    assert system.runner.calls[-1][1:] == ['-n', 'get', '192.0.2.53']             # only the routing table is read


def test_the_mac_asks_the_ipv6_table_for_an_ipv6_address(fake_ps):
    system = mac(fake_ps, {'route': (0, ROUTE_VIA_WIFI)})
    assert system.route_to('2001:db8::53') == ROUTE_NORMAL
    assert system.runner.calls[-1][1:] == ['-n', 'get', '-inet6', '2001:db8::53']


def test_the_mac_says_local_for_a_loopback_address_without_asking(fake_ps):
    system = mac(fake_ps, {})
    assert system.route_to('127.0.0.1') == ROUTE_LOCAL and system.route_to('::1') == ROUTE_LOCAL
    assert system.runner.calls == []


def test_the_mac_without_a_route_or_a_program_or_a_valid_address(fake_ps):
    assert mac(fake_ps, {'route': (1, ROUTE_NONE)}).route_to('192.0.2.53') == Unavailable(NO_GATEWAY)
    assert mac(fake_ps, {'route': (0, 'nothing useful')}).route_to('192.0.2.53') == Unavailable(NO_GATEWAY)
    no_program = MacPlatform(ps=fake_ps, runner=mac_runner({}))
    no_program.find_program = lambda name, extra_dirs=(): None                         # not on this Mac, wherever it runs
    assert no_program.route_to('192.0.2.53') == Unavailable(NOT_SUPPORTED)
    assert mac(fake_ps, {}).route_to('example.com') == Unavailable(NOT_SUPPORTED)

    def broken(args, timeout=10.0):
        raise ProgramProblem('too slow')
    assert MacPlatform(ps=fake_ps, runner=broken, which=lambda name: '/sbin/route').route_to(
        '192.0.2.53') == Unavailable(NOT_SUPPORTED)


def test_a_computer_without_route_knowledge_says_not_supported(fake_ps):
    assert BasePlatform(ps=fake_ps).route_to('192.0.2.53') == Unavailable(NOT_SUPPORTED)


# ----- Windows -----

@pytest.mark.parametrize('if_type, description, tunnel', [
    (131, '', True), (23, 'WAN Miniport (PPP)', True),                                  # tunnel / PPP types
    (6, 'TAP-Windows Adapter V9', True), (6, 'Wintun Userspace Tunnel', True), (6, 'WireGuard Tunnel', True),
    (6, 'Cisco AnyConnect Secure Mobility Client Virtual Miniport Adapter', True), (6, 'NordLynx Tunnel', True),
    (6, 'Intel(R) Ethernet Connection (7) I219-V', False), (71, 'Intel(R) Wi-Fi 6 AX201 160MHz', False),
    (6, 'Hyper-V Virtual Ethernet Adapter', False),                                      # virtual, but not a VPN
    (24, 'Software Loopback Interface 1', False), (None, '', False)])
def test_which_windows_adapters_are_a_vpn(if_type, description, tunnel):
    assert tunnel_adapter(if_type, description) is tunnel


class RouteHelper(FakeIpHelper):
    def __init__(self, description='', **kwargs):
        super().__init__(**kwargs)
        self.description = description

    def interface_description(self, index):
        return self.description


def windows(fake_ps, **kwargs):
    return WindowsPlatform(ps=fake_ps, iphelper=RouteHelper(**kwargs))


def test_windows_tells_a_vpn_route_from_a_normal_one(fake_ps):
    assert windows(fake_ps, route=('10.8.0.1', 21), if_type=6, description='TAP-Windows Adapter V9').route_to(
        '198.51.100.53') == ROUTE_VPN
    assert windows(fake_ps, route=('192.0.2.1', 13), if_type=6, description='Intel(R) Ethernet').route_to(
        '198.51.100.53') == ROUTE_NORMAL
    assert windows(fake_ps, route=(None, 13), if_type=71, description='Intel(R) Wi-Fi').route_to(
        '192.0.2.53') == ROUTE_NORMAL                                                     # on the same network


def test_windows_loopback_ipv6_bad_text_no_route_and_a_broken_library(fake_ps):
    system = windows(fake_ps, route=('192.0.2.1', 13), if_type=6)
    assert system.route_to('127.0.0.1') == ROUTE_LOCAL and system.route_to('::1') == ROUTE_LOCAL
    assert system.route_to('2001:db8::53') == Unavailable(NOT_SUPPORTED)
    assert system.route_to('example.com') == Unavailable(NOT_SUPPORTED)
    assert windows(fake_ps, route=None).route_to('192.0.2.53') == Unavailable(NO_GATEWAY)
    assert windows(fake_ps, error=OSError('no dll')).route_to('192.0.2.53') == Unavailable(NOT_SUPPORTED)


@pytest.mark.skipif(sys.platform != 'win32', reason='the IP Helper library only exists on Windows')
def test_real_windows_answers_about_a_route_and_an_adapter_without_admin():
    system = WindowsPlatform()
    assert system.route_to('127.0.0.1') == ROUTE_LOCAL
    answer = system.route_to('1.1.1.1')
    assert answer in (ROUTE_VPN, ROUTE_NORMAL) or isinstance(answer, Unavailable)
    found = IpHelper().best_route('1.1.1.1')
    if found:
        assert isinstance(IpHelper().interface_description(found[1]), str)
