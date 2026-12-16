"""M11 safe fixes on a Mac (docs/FIXES.md has the exact commands and why each was chosen).

- **Which network service:** the interface of the default route (``route -n get default``, as the rest of the app),
  matched to its service in ``networksetup -listnetworkserviceorder`` ('en0' → 'Wi-Fi').
- **Reading (no admin):** ``networksetup -getdnsservers <service>`` (one list for IPv4 and IPv6; "There aren't any
  DNS Servers set" = automatic) and ``networksetup -getinfo <service>`` (first line "DHCP Configuration" = the
  address comes from the router; "Manually Using DHCP Router Configuration" and the rest are not renewed).
- **Changing (admin):** ``osascript`` with a FIXED AppleScript that runs one command ``with administrator
  privileges`` (macOS's own password prompt). The service name, addresses and interface are passed as the script's
  arguments (never written into the script) and quoted for the inner shell by AppleScript's own ``quoted form of``.
  Programs by full path only. Commands: ``/usr/bin/dscacheutil -flushcache; /usr/bin/killall -HUP mDNSResponder``,
  ``/usr/sbin/networksetup -setdnsservers <service> <addresses…> | Empty``, ``/usr/sbin/ipconfig set <if> DHCP``.
"""
from __future__ import annotations

import re
import sys

from ..errors import ProgramProblem
from . import NO_GATEWAY, NOT_SUPPORTED, ROUTE_VPN, Unavailable
from .netconfig import (ADMIN_DECLINED, ADMIN_MAC, COMMAND_FAILED, DNS_UNREADABLE, TARGET_GONE, TIMED_OUT, VPN_ACTIVE,
                        DnsSetting, NetworkFixes, NetworkTarget, checked_servers, parse_server)

NETWORKSETUP = '/usr/sbin/networksetup'
IPCONFIG = '/usr/sbin/ipconfig'
OSASCRIPT = '/usr/bin/osascript'
ADMIN_TIMEOUT = 300.0               # s: the password prompt waits for the owner
USER_CANCELED = re.compile(r'\(-128\)\s*\Z')   # AppleScript's error number when the owner cancels the prompt
DHCP_INFO = 'DHCP Configuration'    # first line of ``networksetup -getinfo`` for a service fully on DHCP
NO_SERVERS = "aren't any DNS Servers set"       # networksetup's (untranslated) answer for "automatic"
DEFAULT_PROMPT = 'Health Multitool needs your permission for this one change.'

INTERFACE = re.compile(r'^[a-z]{1,15}[0-9]{1,5}\Z')
_SERVICE = re.compile(r'^\((\d+|\*)\)\s*(.+?)\s*$\n^\(Hardware Port:.*?, Device:\s*([^)]*?)\s*\)\s*$', re.M)

# The fixed AppleScripts. ``item 1 of argv`` is always the prompt text; the rest are checked values.
FLUSH_SCRIPT = (
    'on run argv',
    'do shell script "/usr/bin/dscacheutil -flushcache; /usr/bin/killall -HUP mDNSResponder" '
    'with prompt (item 1 of argv) with administrator privileges',
    'end run')
DNS_SCRIPT = (
    'on run argv',
    'set theCommand to "/usr/sbin/networksetup -setdnsservers"',
    'repeat with i from 2 to count of argv',
    'set theCommand to theCommand & " " & quoted form of (item i of argv)',
    'end repeat',
    'do shell script theCommand with prompt (item 1 of argv) with administrator privileges',
    'end run')
RENEW_SCRIPT = (
    'on run argv',
    'do shell script "/usr/sbin/ipconfig set " & quoted form of (item 2 of argv) & " DHCP" '
    'with prompt (item 1 of argv) with administrator privileges',
    'end run')


def valid_service(name) -> bool:
    """A network service name as macOS lists it, safe to pass as an argument: 1-128 characters, no control characters,
    not starting with '-' (it would read as an option) or a space."""
    return (isinstance(name, str) and 0 < len(name) <= 128 and not name.startswith(('-', ' '))
            and not any(ord(ch) < 32 or ord(ch) == 127 for ch in name))


def valid_prompt(text) -> bool:
    return (isinstance(text, str) and 0 < len(text) <= 300 and not text.startswith(('-', ' '))
            and not any(ord(ch) < 32 or ord(ch) == 127 for ch in text))


def parse_service_order(text: str) -> list[tuple[str, str, bool]]:
    """(service, interface, enabled) from ``networksetup -listnetworkserviceorder``; '(*)' marks a disabled one."""
    return [(name, device, number != '*') for number, name, device in _SERVICE.findall(text or '')]


def parse_dns_servers(text: str) -> DnsSetting:
    """``networksetup -getdnsservers`` → DnsSetting (one list, split by family; IPv4 first when set again). ValueError
    for anything else (an error message, a strange address): the app then changes nothing."""
    lines = [line.strip() for line in (text or '').splitlines() if line.strip()]
    if len(lines) == 1 and NO_SERVERS in lines[0]:
        return DnsSetting()
    if not lines:
        raise ValueError('no answer')
    servers = [parse_server(line) for line in lines]            # raises ValueError for any other line
    ipv4 = tuple(item for item in servers if ':' not in item)
    ipv6 = tuple(item for item in servers if ':' in item)
    return DnsSetting(ipv4, ipv6)


def admin_command(script, prompt: str, *arguments) -> list[str]:
    """``osascript -e <line>… <prompt> <arguments…>``: the script is fixed, the values travel as its arguments."""
    if not valid_prompt(prompt):
        raise ValueError('bad prompt')
    command = [OSASCRIPT]
    for line in script:
        command += ['-e', line]
    return command + [prompt, *arguments]


def dns_command(service: str, setting: DnsSetting, prompt: str) -> list[str]:
    if not valid_service(service):
        raise ValueError('bad service name')
    if setting.automatic:
        values = ['Empty']                                      # networksetup's word for "use the router's"
    else:
        values = list(checked_servers(setting.ipv4 or (), 4) + checked_servers(setting.ipv6 or (), 6))
        if not values:
            raise ValueError('nothing to set')
    return admin_command(DNS_SCRIPT, prompt, service, *values)


def renew_command(interface: str, prompt: str) -> list[str]:
    if not isinstance(interface, str) or not INTERFACE.match(interface):
        raise ValueError('bad interface name')
    return admin_command(RENEW_SCRIPT, prompt, interface)


def flush_command(prompt: str) -> list[str]:
    return admin_command(FLUSH_SCRIPT, prompt)


def run_admin(command, timeout: float = ADMIN_TIMEOUT):
    """Run osascript (no shell; it shows macOS's password prompt). Never during the tests."""
    if 'pytest' in sys.modules:
        raise RuntimeError('A real system change must never run during the tests.')
    from . import process
    return process.run(command, timeout=timeout)


class MacFixes(NetworkFixes):
    system = 'mac'
    admin = {'flush_dns': ADMIN_MAC, 'set_dns': ADMIN_MAC, 'renew_ip': ADMIN_MAC}
    combined_families = True

    def __init__(self, platform, *, admin_runner=None):
        self.platform = platform                    # the MacPlatform: _default_route(), runner (read-only commands)
        self.admin_runner = admin_runner or run_admin
        self.prompt = DEFAULT_PROMPT                # set by core.fixes.engine in the app's language

    # ----- reading -----

    def _read(self, *arguments) -> str | None:
        try:
            result = self.platform.runner([*arguments], timeout=10)
        except ProgramProblem:
            return None
        return result.out if result.code == 0 else None

    def _services(self) -> list[tuple[str, str, bool]]:
        return [item for item in parse_service_order(self._read(NETWORKSETUP, '-listnetworkserviceorder') or '')
                if valid_service(item[0])]

    def _dhcp(self, service: str) -> bool:
        lines = (self._read(NETWORKSETUP, '-getinfo', service) or '').strip().splitlines()
        return bool(lines) and lines[0].strip() == DHCP_INFO

    def _describe(self, service: str, interface: str) -> NetworkTarget:
        return NetworkTarget(interface, service, service, self._dhcp(service), True)

    def target(self):
        from .mac import route_kind
        gateway, interface = self.platform._default_route()
        if not gateway or not interface:
            return Unavailable(NO_GATEWAY)
        if route_kind(interface) == ROUTE_VPN:
            return Unavailable(VPN_ACTIVE)
        if not INTERFACE.match(interface):
            return Unavailable(NOT_SUPPORTED)
        for service, device, enabled in self._services():
            if enabled and device == interface:
                return self._describe(service, interface)
        return Unavailable(NOT_SUPPORTED)

    def find(self, saved: NetworkTarget):
        for service, device, enabled in self._services():
            if service == saved.key and enabled and INTERFACE.match(device):
                return self._describe(service, device)
        return Unavailable(TARGET_GONE)

    def read_dns(self, target: NetworkTarget):
        if not valid_service(target.name):
            return Unavailable(DNS_UNREADABLE)
        text = self._read(NETWORKSETUP, '-getdnsservers', target.name)
        try:
            return parse_dns_servers(text)
        except ValueError:
            return Unavailable(DNS_UNREADABLE)

    def connected(self, target: NetworkTarget) -> bool:
        gateway, interface = self.platform._default_route()
        return bool(gateway) and interface == target.device

    # ----- changing (only core.fixes.engine.apply calls these) -----

    def _admin(self, command):
        try:
            result = self.admin_runner(command)
        except ProgramProblem:                          # too slow (or never started): the outcome is unknown
            return Unavailable(TIMED_OUT)
        if result.code == 0:
            return None
        if USER_CANCELED.search((result.err or '').strip()):
            return Unavailable(ADMIN_DECLINED)
        return Unavailable(COMMAND_FAILED)

    def flush_dns(self):
        return self._admin(flush_command(self.prompt))

    def set_dns(self, target: NetworkTarget, setting: DnsSetting):
        try:
            command = dns_command(target.name, setting, self.prompt)
        except ValueError:                             # a value that is not safe (a damaged journal): nothing runs
            return Unavailable(COMMAND_FAILED)
        return self._admin(command)

    def renew(self, target: NetworkTarget):
        try:
            command = renew_command(target.device, self.prompt)
        except ValueError:
            return Unavailable(COMMAND_FAILED)
        return self._admin(command)
