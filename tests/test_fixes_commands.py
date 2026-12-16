"""M11 safe fixes: the exact OS commands each backend builds, and that nothing typed or read from the system can
change their meaning. The elevated runners are fakes that only record; the real ones refuse to run under pytest."""
from __future__ import annotations

import socket
import sys
import types

import pytest

from core.platform import NO_GATEWAY, Unavailable
from core.platform import netconfig_mac as mac
from core.platform import netconfig_windows as win
from core.platform.netconfig import (ADMIN_DECLINED, COMMAND_FAILED, DNS_UNREADABLE, NOT_SUPPORTED, TARGET_GONE,
                                     TIMED_OUT, VPN_ACTIVE, DnsSetting, NetworkTarget)
from core.errors import ProgramProblem
from core.platform.process import Result

GUID = '{12345678-ABCD-4ABC-8ABC-123456789ABC}'
SYSTEM = r'C:\Windows\System32'
CLOUDFLARE = DnsSetting(('1.1.1.1', '1.0.0.1'), ('2606:4700:4700::1111', '2606:4700:4700::1001'))
INJECTIONS = ['1.1.1.1; calc', '1.1.1.1 & calc', '1.1.1.1"; calc; "', "1.1.1.1'; calc; '", '$(calc)', '`calc`',
              '1.1.1.1\ncalc', '01.1.1.1', ' 1.1.1.1', 'fe80::1%5', '1.1.1.1|calc']


# ---------------------------------------------------------------- Windows: the scripts

def test_windows_switch_script_is_exactly_the_template():
    script = win.dns_script('12', DnsSetting(), CLOUDFLARE)
    assert script == (
        "$ErrorActionPreference = 'Stop'; $env:PSModulePath = Join-Path $PSHOME 'Modules'; "
        "Get-DnsClientServerAddress -InterfaceIndex 12 -AddressFamily IPv4 | "
        "Set-DnsClientServerAddress -ServerAddresses '1.1.1.1','1.0.0.1'; "
        "Get-DnsClientServerAddress -InterfaceIndex 12 -AddressFamily IPv6 | "
        "Set-DnsClientServerAddress -ServerAddresses '2606:4700:4700::1111','2606:4700:4700::1001'")
    assert win.powershell_parameters(script) == f'-NoProfile -NonInteractive -WindowStyle Hidden -Command "{script}"'


def test_windows_restore_to_automatic_resets_only_the_families_that_changed():
    script = win.dns_script('7', DnsSetting(('1.1.1.1',), None), DnsSetting())
    assert script == (win.PREAMBLE + "Get-DnsClientServerAddress -InterfaceIndex 7 "
                      "-AddressFamily IPv4 | Set-DnsClientServerAddress -ResetServerAddresses")


def test_windows_renew_script_names_the_adapter_by_number_only():
    assert win.renew_script('12') == (
        "$ErrorActionPreference = 'Stop'; $env:PSModulePath = Join-Path $PSHOME 'Modules'; "
        "$a = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration "
        "-Filter 'InterfaceIndex = 12'; if (-not $a) { exit 3 }; "
        "$r = Invoke-CimMethod -InputObject $a -MethodName RenewDHCPLease; "
        "if ($r.ReturnValue -le 1) { exit 0 } else { exit 4 }")
    win.powershell_parameters(win.renew_script('12'))          # passes the character check


@pytest.mark.parametrize('device', ['Ethernet', '12; calc', '12 ', '-1', '0', '１２', '12a', '', '99999999999'])
def test_windows_refuses_anything_but_an_interface_number(device):
    with pytest.raises(ValueError):
        win.dns_script(device, DnsSetting(), CLOUDFLARE)
    with pytest.raises(ValueError):
        win.renew_script(device)


@pytest.mark.parametrize('bad', INJECTIONS)
def test_windows_refuses_any_server_not_in_standard_form(bad):
    with pytest.raises(ValueError):
        win.dns_script('12', DnsSetting(), DnsSetting((bad,), None))


@pytest.mark.parametrize('character', ['"', '\\', '`', '&', '<', '>', '%', '\n', '^'])
def test_the_script_can_never_leave_its_quotes(character):
    with pytest.raises(ValueError):
        win.powershell_parameters(f"$ErrorActionPreference = 'Stop'{character}")


def test_windows_family_mixups_are_refused():
    with pytest.raises(ValueError):
        win.dns_script('12', DnsSetting(), DnsSetting(('2606:4700:4700::1111',), None))
    with pytest.raises(ValueError):
        win.dns_script('12', DnsSetting(), DnsSetting((), None))       # an empty list is written as None
    with pytest.raises(ValueError):
        win.dns_script('12', CLOUDFLARE, CLOUDFLARE)                    # nothing to change


# ---------------------------------------------------------------- Windows: the backend with fakes

class FakeIpHelper:
    def __init__(self, route=('192.168.1.1', 12), kind=6, description='Intel Ethernet'):
        self.route, self.kind, self.description = route, kind, description

    def best_route(self, _destination):
        return self.route

    def interface_type(self, _index):
        return self.kind

    def interface_description(self, _index):
        return self.description


class FakeAdapters:
    def __init__(self, alias='Ethernet'):
        self.alias = alias

    def guid_of(self, index):
        return GUID if index == 12 else None

    def index_of(self, guid):
        return 12 if guid == GUID else None

    def alias_of(self, _index):
        return self.alias


class FakeRegistry:
    def __init__(self, four=None, six=None):
        self.keys = {win.TCPIP.format(guid=GUID): four if four is not None else
                     {'NameServer': '', 'DhcpNameServer': '192.168.1.1', 'EnableDHCP': 1},
                     win.TCPIP6.format(guid=GUID): six if six is not None else {'NameServer': ''}}

    def read(self, hive, path, view=0):
        assert hive == 'HKLM'
        if path not in self.keys:
            raise FileNotFoundError(path)
        return list(self.keys[path].items())


class Elevate:
    def __init__(self, answer=0):
        self.answer, self.calls = answer, []

    def __call__(self, program, parameters, directory):
        self.calls.append((program, parameters, directory))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def windows(*, alias='Ethernet', registry=None, elevate=None, iphelper=None, runner=None, v6=True):
    addresses = [types.SimpleNamespace(family=socket.AF_INET, address='192.168.1.20')]
    if v6:
        addresses.append(types.SimpleNamespace(family=socket.AF_INET6, address='fe80::1'))
    platform = types.SimpleNamespace(iphelper=iphelper or FakeIpHelper(),
                                     ps=types.SimpleNamespace(net_if_addrs=lambda: {alias: addresses}),
                                     runner=runner or (lambda args, timeout=10: Result(0, '', '')))
    return win.WindowsFixes(platform, adapters=FakeAdapters(alias), registry=registry or FakeRegistry(),
                            elevate=elevate or Elevate(), system_folder=SYSTEM)


def test_windows_finds_the_internet_adapter_and_reads_its_dns():
    fixes = windows()
    target = fixes.target()
    assert target == NetworkTarget('12', 'Ethernet', GUID, dhcp=True, ipv6=True)
    setting = fixes.read_dns(target)
    assert setting.automatic and setting.from_router == ('192.168.1.1',)
    fixes = windows(registry=FakeRegistry({'NameServer': '1.1.1.1,1.0.0.1', 'EnableDHCP': 1},
                                          {'NameServer': '2606:4700:4700::1111 2606:4700:4700::1001'}))
    assert fixes.read_dns(target) == CLOUDFLARE


@pytest.mark.parametrize('four', [{'NameServer': 'fe80::1%5'}, {'NameServer': '1.1.1.1;calc'},
                                  {'NameServer': '2606:4700:4700::1111'}, {'NameServer': 5}])
def test_windows_refuses_to_touch_a_setting_it_cannot_read_exactly(four):
    fixes = windows(registry=FakeRegistry(four))
    assert fixes.read_dns(fixes.target()) == Unavailable(DNS_UNREADABLE)


def test_windows_no_network_vpn_and_unknown_adapter():
    assert windows(iphelper=FakeIpHelper(route=None)).target() == Unavailable(NO_GATEWAY)
    assert windows(iphelper=FakeIpHelper(kind=53, description='WireGuard Tunnel')).target() == Unavailable(VPN_ACTIVE)
    assert windows(iphelper=FakeIpHelper(route=('192.168.1.1', 99))).target() == Unavailable(NOT_SUPPORTED)


def test_windows_switch_elevates_exactly_one_powershell_and_never_the_adapter_name():
    elevate = Elevate()
    weird = 'Ethernet" & calc & "\'; Remove-Item C:\\ -Recurse; \''
    fixes = windows(alias=weird, elevate=elevate)
    target = fixes.target()
    assert target.name == weird
    assert fixes.set_dns(target, CLOUDFLARE) is None
    [(program, parameters, directory)] = elevate.calls
    assert program == SYSTEM + r'\WindowsPowerShell\v1.0\powershell.exe' and directory == SYSTEM
    assert parameters == win.powershell_parameters(win.dns_script('12', DnsSetting(), CLOUDFLARE))
    assert 'calc' not in parameters and 'Remove-Item' not in parameters


def test_windows_declined_and_failing_commands():
    fixes = windows(elevate=Elevate(win.Declined()))
    assert fixes.set_dns(fixes.target(), CLOUDFLARE) == Unavailable(ADMIN_DECLINED)
    fixes = windows(elevate=Elevate(1))
    assert fixes.set_dns(fixes.target(), CLOUDFLARE) == Unavailable(COMMAND_FAILED)
    assert fixes.renew(fixes.target()) == Unavailable(COMMAND_FAILED)
    fixes = windows(elevate=Elevate(OSError('ShellExecuteExW failed')))
    assert fixes.renew(fixes.target()) == Unavailable(COMMAND_FAILED)
    fixes = windows(elevate=Elevate(win.TimedOut('still running')))
    assert fixes.set_dns(fixes.target(), CLOUDFLARE) == Unavailable(TIMED_OUT)
    fixes = windows()
    assert fixes.set_dns(fixes.target(), DnsSetting((), None)) == Unavailable(COMMAND_FAILED)   # refused, not a crash


def test_windows_flush_runs_ipconfig_without_admin():
    calls = []

    def runner(args, timeout=10):
        calls.append(args)
        return Result(0, 'whatever the language', '')
    elevate = Elevate()
    fixes = windows(runner=runner, elevate=elevate)
    assert fixes.flush_dns() is None
    assert calls == [[SYSTEM + r'\ipconfig.exe', '/flushdns']] and elevate.calls == []
    fixes = windows(runner=lambda args, timeout=10: Result(1, '', ''))
    assert fixes.flush_dns() == Unavailable(COMMAND_FAILED)


def test_windows_finds_the_adapter_again_by_its_guid():
    fixes = windows()
    saved = NetworkTarget('5', 'old name', GUID)
    assert fixes.find(saved).device == '12'
    assert fixes.find(NetworkTarget('12', 'x', '{00000000-0000-4000-8000-000000000000}')) == Unavailable(TARGET_GONE)
    assert fixes.find(NetworkTarget('12', 'x', '12 & calc')) == Unavailable(TARGET_GONE)
    assert fixes.find(NetworkTarget('12', 'x', GUID + '\n')) == Unavailable(TARGET_GONE)


def test_windows_ipv6_off_is_noticed():
    assert windows(v6=False).target().ipv6 is False


def test_the_real_elevation_refuses_to_run_in_tests():
    with pytest.raises(RuntimeError):
        win.run_elevated('powershell.exe', '-Command exit', SYSTEM)
    with pytest.raises(RuntimeError):
        mac.run_admin(['/usr/bin/osascript', '-e', 'return'])


# ---------------------------------------------------------------- Mac: the commands

SERVICE_ORDER = """An asterisk (*) denotes that a network service is disabled.
(1) USB 10/100/1000 LAN
(Hardware Port: USB 10/100/1000 LAN, Device: en7)

(2) Wi-Fi
(Hardware Port: Wi-Fi, Device: en0)

(*) Thunderbolt Bridge
(Hardware Port: Thunderbolt Bridge, Device: bridge0)

(3) Example VPN
(Hardware Port: Example VPN, Device: )
"""


def test_mac_service_order_is_read():
    assert mac.parse_service_order(SERVICE_ORDER) == [
        ('USB 10/100/1000 LAN', 'en7', True), ('Wi-Fi', 'en0', True), ('Thunderbolt Bridge', 'bridge0', False),
        ('Example VPN', '', True)]


def test_mac_dns_answers():
    assert mac.parse_dns_servers("There aren't any DNS Servers set on Wi-Fi.\n") == DnsSetting()
    assert mac.parse_dns_servers('1.1.1.1\n2606:4700:4700::1111\n1.0.0.1\n') == DnsSetting(
        ('1.1.1.1', '1.0.0.1'), ('2606:4700:4700::1111',))
    for text in ('', '** Error: The parameters were not valid.', '1.1.1.1\nsomething else', 'fe80::1%en0'):
        with pytest.raises(ValueError):
            mac.parse_dns_servers(text)


def test_mac_switch_command_keeps_every_value_out_of_the_script():
    command = mac.dns_command('Wi-Fi', CLOUDFLARE, 'Prompt.')
    script = [line for flag, line in zip(command[1::2], command[2::2]) if flag == '-e']
    assert command[0] == '/usr/bin/osascript' and tuple(script) == mac.DNS_SCRIPT
    assert command[1 + 2 * len(mac.DNS_SCRIPT):] == ['Prompt.', 'Wi-Fi', '1.1.1.1', '1.0.0.1', '2606:4700:4700::1111',
                                                       '2606:4700:4700::1001']
    assert mac.dns_command('Wi-Fi', DnsSetting(), 'Prompt.')[-2:] == ['Wi-Fi', 'Empty']


def test_mac_weird_service_names_only_travel_as_one_argument():
    weird = 'My "LAN"; rm -rf ~ $(reboot) `id` \'x\''
    command = mac.dns_command(weird, CLOUDFLARE, 'Prompt.')
    assert command.count(weird) == 1 and all(weird not in line for line in mac.DNS_SCRIPT)
    assert 'quoted form of (item i of argv)' in mac.DNS_SCRIPT[3]


@pytest.mark.parametrize('name', ['-setdnsservers', '', ' Wi-Fi', 'Wi-Fi\n', 'Wi\x00Fi', 'x' * 129])
def test_mac_refuses_unsafe_service_names(name):
    with pytest.raises(ValueError):
        mac.dns_command(name, CLOUDFLARE, 'Prompt.')


@pytest.mark.parametrize('bad', INJECTIONS)
def test_mac_refuses_any_server_not_in_standard_form(bad):
    with pytest.raises(ValueError):
        mac.dns_command('Wi-Fi', DnsSetting((bad,), ()), 'Prompt.')


def test_mac_renew_and_flush_commands():
    assert mac.renew_command('en0', 'Prompt.')[-2:] == ['Prompt.', 'en0']
    for bad in ('en0; reboot', 'en0 ', 'en0\n', '-en0', 'EN0', '../en0', 'utun3x'):
        with pytest.raises(ValueError):
            mac.renew_command(bad, 'Prompt.')
    assert mac.flush_command('Prompt.')[-1] == 'Prompt.'
    assert '/usr/bin/dscacheutil -flushcache; /usr/bin/killall -HUP mDNSResponder' in mac.FLUSH_SCRIPT[1]
    with pytest.raises(ValueError):
        mac.flush_command('-e do something')


# ---------------------------------------------------------------- Mac: the backend with fakes

class MacRunner:
    def __init__(self, dns='There aren\'t any DNS Servers set on Wi-Fi.', info='DHCP Configuration\nIP address: 192.168.1.20'):
        self.dns, self.info, self.calls = dns, info, []

    def __call__(self, args, timeout=10):
        self.calls.append(list(args))
        if args[:2] == [mac.NETWORKSETUP, '-listnetworkserviceorder']:
            return Result(0, SERVICE_ORDER, '')
        if args[:2] == [mac.NETWORKSETUP, '-getdnsservers']:
            return Result(0, self.dns, '')
        if args[:2] == [mac.NETWORKSETUP, '-getinfo']:
            return Result(0, self.info, '')
        raise AssertionError(f'unexpected command {args}')


class Admin:
    def __init__(self, result=Result(0, '', '')):
        self.result, self.calls = result, []

    def __call__(self, command):
        self.calls.append(command)
        return self.result


def mac_fixes(route=('192.168.1.1', 'en0'), runner=None, admin=None):
    platform = types.SimpleNamespace(_default_route=lambda: route, runner=runner or MacRunner())
    return mac.MacFixes(platform, admin_runner=admin or Admin())


def test_mac_finds_the_service_and_reads_dns():
    fixes = mac_fixes()
    target = fixes.target()
    assert target == NetworkTarget('en0', 'Wi-Fi', 'Wi-Fi', dhcp=True, ipv6=True)
    assert fixes.read_dns(target) == DnsSetting()
    assert mac_fixes(route=(None, None)).target() == Unavailable(NO_GATEWAY)
    assert mac_fixes(route=('10.0.0.1', 'utun3')).target() == Unavailable(VPN_ACTIVE)
    assert mac_fixes(route=('192.168.1.1', 'bridge0')).target() == Unavailable(NOT_SUPPORTED)   # disabled service
    assert mac_fixes(runner=MacRunner(info='Manually Using DHCP Router Configuration\n')).target().dhcp is False
    assert mac_fixes(runner=MacRunner(info='Manual Configuration\n')).target().dhcp is False


def test_mac_changes_go_through_the_admin_prompt_only():
    admin = Admin()
    fixes = mac_fixes(admin=admin)
    target = fixes.target()
    assert fixes.set_dns(target, CLOUDFLARE) is None
    assert fixes.renew(target) is None and fixes.flush_dns() is None
    assert [c[-1] for c in admin.calls] == ['2606:4700:4700::1001', 'en0', mac.DEFAULT_PROMPT]
    assert all(c[0] == '/usr/bin/osascript' for c in admin.calls)


def test_mac_declined_and_failing_prompts():
    fixes = mac_fixes(admin=Admin(Result(1, '', 'execution error: User canceled. (-128)')))
    assert fixes.set_dns(fixes.target(), CLOUDFLARE) == Unavailable(ADMIN_DECLINED)
    fixes = mac_fixes(admin=Admin(Result(1, '', 'execution error: networksetup failed (1)')))
    assert fixes.renew(fixes.target()) == Unavailable(COMMAND_FAILED)
    fixes = mac_fixes(admin=Admin(Result(1, '', 'Service -128 not found (2)')))
    assert fixes.renew(fixes.target()) == Unavailable(COMMAND_FAILED)          # -128 only as the error number

    def slow(command):
        raise ProgramProblem('too slow')
    fixes = mac_fixes(admin=slow)
    assert fixes.set_dns(fixes.target(), CLOUDFLARE) == Unavailable(TIMED_OUT)


def test_mac_finds_the_service_again_by_name():
    fixes = mac_fixes()
    assert fixes.find(NetworkTarget('en9', 'Wi-Fi', 'Wi-Fi')).device == 'en0'
    assert fixes.find(NetworkTarget('en0', 'Gone', 'Gone')) == Unavailable(TARGET_GONE)
    assert fixes.find(NetworkTarget('bridge0', 'x', 'Thunderbolt Bridge')) == Unavailable(TARGET_GONE)


def test_privileged_programs_are_named_by_full_path():
    assert mac.OSASCRIPT == '/usr/bin/osascript' and mac.NETWORKSETUP == '/usr/sbin/networksetup'
    assert mac.IPCONFIG == '/usr/sbin/ipconfig'
    for script in (mac.FLUSH_SCRIPT, mac.DNS_SCRIPT, mac.RENEW_SCRIPT):
        assert 'with administrator privileges' in script[-2]


@pytest.mark.skipif(not sys.platform.startswith('win'), reason='reads the real Windows adapter')
def test_real_windows_reading_only():
    """Read-only: the real adapter and its DNS setting (never printed). Changing is impossible here: the elevate
    function fails the test if called."""
    from core.platform.windows import WindowsPlatform

    def refuse(*_args):
        raise AssertionError('a change was attempted')
    fixes = win.WindowsFixes(WindowsPlatform(), elevate=refuse)
    target = fixes.target()
    if isinstance(target, Unavailable):
        pytest.skip(f'no usable adapter: {target.reason}')
    assert target.device.isdigit() and win.GUID.match(target.key)
    assert fixes.find(target).device == target.device
    setting = fixes.read_dns(target)
    assert isinstance(setting, (DnsSetting, Unavailable))
