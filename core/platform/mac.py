"""macOS: data folder in ~/Library/Application Support, volumes under /Volumes, and the GPU's use read from the
system registry with ``ioreg`` (no admin rights). Macs that don't report it there say "not available on this Mac".
The Wi-Fi link (signal, link speed) comes from ``system_profiler -json SPAirPortDataType`` (no admin; its JSON keys are
not translated); the network's name is never read.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import ipaddress

from . import (CONNECTION_OTHER, CONNECTION_UNKNOWN, CONNECTION_WIFI, CONNECTION_WIRED, MAC_GPU, NO_GATEWAY, NO_PING,
               NO_WIFI, NOT_SUPPORTED, ROUTE_LOCAL, ROUTE_NORMAL, ROUTE_VPN, WIFI_LOCATION, GpuInfo, Unavailable,
               WifiLink, icmp, signal_from_rssi)
from . import BAND_2_4, BAND_5, BAND_6, WifiDetails, WifiNetwork, band_guess
from .common import BasePlatform
from ..errors import ProgramProblem
import errno                                                            # M7 Home devices
from . import LOCAL_NETWORK, Neighbour                                  # M7 Home devices
from .common import hardware_text, unicast_hardware                     # M7 Home devices
import os                                                               # M9 Startup apps
from . import (NEEDS_ADMIN, START_ANY_SIGN_IN, START_BOOT, START_SIGN_IN, STARTUP_FILE_DAMAGED, STARTUP_LOGIN_ITEMS,
               StartupList)

IOREG = ['-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator']
_MODEL = re.compile(r'"model"\s*=\s*(?:"([^"]+)"|<"?([^">]+)"?>)')
_USAGE = re.compile(r'"Device Utilization %"\s*=\s*(\d+)')


_GATEWAY = re.compile(r'^\s*gateway:\s*(\d+\.\d+\.\d+\.\d+)\s*$', re.M)
_INTERFACE = re.compile(r'^\s*interface:\s*(\S+)\s*$', re.M)
_PORT = re.compile(r'Hardware Port:\s*(.+?)\s*\n\s*Device:\s*(\S+)')


def parse_route_get(text: str) -> tuple[str | None, str | None]:
    """(router address, interface name) from ``route -n get default``; each None when the line is missing."""
    gateway, interface = _GATEWAY.search(text), _INTERFACE.search(text)
    return (gateway.group(1) if gateway else None, interface.group(1) if interface else None)


def parse_hardware_ports(text: str) -> dict[str, str]:
    """Interface name → port name from ``networksetup -listallhardwareports`` ('en0' → 'Wi-Fi')."""
    return {device: port for port, device in _PORT.findall(text)}


TUNNEL_INTERFACES = ('utun', 'ipsec', 'ppp', 'tun', 'tap', 'wg')        # the names VPN programs' adapters get


def route_kind(interface: str) -> str:
    """ROUTE_LOCAL / ROUTE_VPN / ROUTE_NORMAL for the interface a route uses ('lo0', 'utun4', 'en0')."""
    lowered = interface.lower()
    if lowered.startswith('lo'):
        return ROUTE_LOCAL
    return ROUTE_VPN if lowered.startswith(TUNNEL_INTERFACES) else ROUTE_NORMAL


def connection_kind(port: str | None) -> str:
    if not port:
        return CONNECTION_UNKNOWN
    lowered = port.lower()
    if 'wi-fi' in lowered or 'airport' in lowered:
        return CONNECTION_WIFI
    if 'ethernet' in lowered or 'lan' in lowered:
        return CONNECTION_WIRED
    return CONNECTION_OTHER


_DBM = re.compile(r'-?\d+')


def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_airport(text: str):
    """The connected Wi-Fi link from ``system_profiler -json SPAirPortDataType``, or Unavailable: NO_WIFI when no Wi-Fi
    interface is connected, WIFI_LOCATION when one is connected but its details are hidden (no Location permission).
    Only the signal ("-56 dBm / -92 dBm": strength / noise) and the link rate are read, never the network's name."""
    try:
        data = json.loads(text)
    except ValueError:
        return Unavailable(NOT_SUPPORTED)
    entries = data.get('SPAirPortDataType') if isinstance(data, dict) else None
    connected = False
    for entry in entries if isinstance(entries, list) else []:
        interfaces = entry.get('spairport_airport_interfaces') if isinstance(entry, dict) else None
        for interface in interfaces if isinstance(interfaces, list) else []:
            if not isinstance(interface, dict):
                continue
            current = interface.get('spairport_current_network_information')
            if not isinstance(current, dict):
                connected |= interface.get('spairport_status_information') == 'spairport_status_connected'
                continue
            strength = _DBM.search(str(current.get('spairport_signal_noise') or ''))
            rssi = int(strength.group()) if strength else None
            rate = _number(current.get('spairport_network_rate'))
            if rssi is None and not rate:
                connected = True
                continue
            return WifiLink(signal_from_rssi(rssi) if rssi is not None else None, rssi, rate or None)
    return Unavailable(WIFI_LOCATION if connected else NO_WIFI)


# ----- the Wi-Fi tool: channel and nearby radios (M7) -----
_CHANNEL = re.compile(r'^\s*(\d+)(?:\s*\(\s*(\d+(?:\.\d+)?)\s*GHz)?', re.I)
_MAC_BANDS = {'2': BAND_2_4, '2.4': BAND_2_4, '5': BAND_5, '6': BAND_6}


def parse_channel(value) -> tuple[int, str | None] | None:
    """(channel, band) from system_profiler's channel text ('149 (5GHz, 80MHz)' → (149, '5'), '6 (2GHz, 20MHz)' →
    (6, '2.4')); a bare number gets the band guessed from it. None when there is no number."""
    found = _CHANNEL.match(str(value if value is not None else ''))
    if not found:
        return None
    channel = int(found.group(1))
    band = _MAC_BANDS.get(found.group(2)) if found.group(2) else None
    return channel, band or band_guess(channel)


def _airport_interfaces(text: str):
    """The Wi-Fi interface entries of ``system_profiler -json SPAirPortDataType`` (dicts), or None if unreadable."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    entries = data.get('SPAirPortDataType') if isinstance(data, dict) else None
    found = []
    for entry in entries if isinstance(entries, list) else []:
        interfaces = entry.get('spairport_airport_interfaces') if isinstance(entry, dict) else None
        found += [i for i in (interfaces if isinstance(interfaces, list) else []) if isinstance(i, dict)]
    return found


def _strength(info: dict) -> int | None:
    found = _DBM.search(str(info.get('spairport_signal_noise') or ''))
    return int(found.group()) if found else None


def parse_airport_details(text: str):
    """The connected Wi-Fi link with its channel and band (WifiDetails), or Unavailable like ``parse_airport``. Never
    the network's name."""
    link = parse_airport(text)
    if isinstance(link, Unavailable):
        return link
    for interface in _airport_interfaces(text) or []:
        current = interface.get('spairport_current_network_information')
        placed = parse_channel(current.get('spairport_network_channel')) if isinstance(current, dict) else None
        if placed:
            return WifiDetails(link, placed[0], placed[1])
    return WifiDetails(link)


def parse_airport_scan(text: str):
    """The radios this Mac has heard, from the same answer: the connected one (marked ``current``) and the "other
    local wireless networks", each as channel + band + strength (never name or hardware address). Unavailable like
    ``parse_airport`` when nothing at all is listed."""
    interfaces = _airport_interfaces(text)
    if interfaces is None:
        return Unavailable(NOT_SUPPORTED)
    found = []
    for interface in interfaces:
        current = interface.get('spairport_current_network_information')
        if isinstance(current, dict):
            placed = parse_channel(current.get('spairport_network_channel'))
            if placed and placed[1]:
                found.append(WifiNetwork(placed[0], placed[1], _strength(current), current=True))
        others = interface.get('spairport_airport_other_local_wireless_networks')
        for other in others if isinstance(others, list) else []:
            placed = parse_channel(other.get('spairport_network_channel')) if isinstance(other, dict) else None
            if placed and placed[1]:
                found.append(WifiNetwork(placed[0], placed[1], _strength(other)))
    if found:
        return tuple(found)
    link = parse_airport(text)
    return link if isinstance(link, Unavailable) else ()


def parse_ioreg(text: str) -> list[GpuInfo]:
    """One GpuInfo per GPU entry of ``ioreg -r -d 1 -w 0 -c IOAccelerator`` that reports its use."""
    gpus = []
    for block in text.split('+-o ')[1:]:
        usage = _USAGE.search(block)
        if not usage:
            continue
        model = _MODEL.search(block)
        name = (model.group(1) or model.group(2)).strip() if model else 'GPU'
        gpus.append(GpuInfo(name=name, usage=float(usage.group(1))))
    return gpus


class MacPlatform(BasePlatform):
    name = 'mac'
    size_base = 1000          # Finder counts drive sizes in 1000s
    menu_bar_tray = True      # M12: the tray icon is a menu bar icon
    objc_runtime = None       # tests put a fake Objective-C runtime here

    def dock_icon(self, visible: bool) -> bool:
        from . import tray_mac
        return tray_mac.set_dock_icon(visible, self.objc_runtime)

    def user_data_root(self) -> Path:
        return self.home / 'Library' / 'Application Support'

    def keep_disk(self, part) -> bool:
        """The startup drive ('/') and drives under /Volumes. The system's own helper volumes under /System/Volumes
        share the startup drive's space, and read-only disk images (installers) are always "full": both left out."""
        if part.mountpoint == '/':
            return True
        return part.mountpoint.startswith('/Volumes/') and 'ro' not in part.opts.split(',')

    def disk_name(self, part) -> str:
        return 'Macintosh HD' if part.mountpoint == '/' else part.mountpoint.rsplit('/', 1)[-1]

    def known_places(self, name: str) -> list[Path]:
        return [Path('/sbin') / name, Path('/usr/sbin') / name, Path('/opt/homebrew/bin') / name,
                Path('/usr/local/bin') / name]

    # ----- the network path -----

    def _default_route(self):
        program = self.find_program('route')
        if program is None:
            return None, None
        try:
            result = self.runner([program, '-n', 'get', 'default'], timeout=5)
        except ProgramProblem:
            return None, None
        return parse_route_get(result.out) if result.code == 0 else (None, None)

    def default_gateway(self):
        gateway, _ = self._default_route()
        return gateway or Unavailable(NO_GATEWAY)

    def connection_type(self) -> str:
        _, interface = self._default_route()
        program = self.find_program('networksetup')
        if interface is None or program is None:
            return CONNECTION_UNKNOWN
        try:
            result = self.runner([program, '-listallhardwareports'], timeout=5)
        except ProgramProblem:
            return CONNECTION_UNKNOWN
        return connection_kind(parse_hardware_ports(result.out).get(interface))

    def route_to(self, address: str):
        """The interface ``route -n get <address>`` names (nothing is sent; its ``interface:`` line is not translated)."""
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return Unavailable(NOT_SUPPORTED)
        if ip.is_loopback:
            return ROUTE_LOCAL
        program = self.find_program('route')
        if program is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            result = self.runner([program, '-n', 'get', *(['-inet6'] if ip.version == 6 else []), address], timeout=5)
        except ProgramProblem:
            return Unavailable(NOT_SUPPORTED)
        _, interface = parse_route_get(result.out) if result.code == 0 else (None, None)
        return route_kind(interface) if interface else Unavailable(NO_GATEWAY)

    def ping(self, host: str, timeout: float = 1.0):
        """An unprivileged ICMP socket; if the system refuses it, the ``ping`` program (its ``time=`` is not
        translated)."""
        if not self.is_ipv4(host):
            return super().ping(host, timeout)
        try:
            return icmp.socket_ping(host, timeout, sock_factory=self.sockets, clock=self.clock)
        except icmp.PingNotAllowed:
            pass
        program = self.find_program('ping')
        if program is None:
            return Unavailable(NO_PING)
        try:
            result = self.runner([program, '-n', '-c', '1', '-W', str(int(timeout * 1000)), host], timeout=timeout + 2)
        except ProgramProblem:
            return Unavailable(NO_PING)
        return icmp.parse_ping_output(result.code, result.out + result.err)

    def probe(self, host: str, ttl: int, timeout: float = 1.0):
        """An unprivileged ICMP socket with a hop limit: the routers' "time exceeded" answers reach it (checked on a
        real Mac). No program fallback: ``traceroute`` prints text and needs elevated rights on some Macs."""
        if not self.is_ipv4(host):
            return Unavailable(NOT_SUPPORTED)
        try:
            return icmp.socket_probe(host, ttl, timeout, sock_factory=self.sockets, clock=self.clock,
                                     sequence=self.next_sequence())
        except icmp.PingNotAllowed:
            return Unavailable(NO_PING)

    def wifi_link(self):
        program = self.find_program('system_profiler')
        if program is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            result = self.runner([program, '-json', 'SPAirPortDataType'], timeout=30)
        except ProgramProblem:
            return Unavailable(NOT_SUPPORTED)
        return parse_airport(result.out) if result.code == 0 else Unavailable(NOT_SUPPORTED)

    def _airport_text(self):
        """The text of ``system_profiler -json SPAirPortDataType``, or Unavailable(NOT_SUPPORTED)."""
        program = self.find_program('system_profiler')
        if program is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            result = self.runner([program, '-json', 'SPAirPortDataType'], timeout=30)
        except ProgramProblem:
            return Unavailable(NOT_SUPPORTED)
        return result.out if result.code == 0 else Unavailable(NOT_SUPPORTED)

    def wifi_details(self):
        """The Wi-Fi link with its channel and band (WifiDetails), or Unavailable (NO_WIFI, WIFI_LOCATION,
        NOT_SUPPORTED)."""
        text = self._airport_text()
        return text if isinstance(text, Unavailable) else parse_airport_details(text)

    def wifi_scan(self):
        """The radios this Mac lists nearby (its own last look; nothing extra is sent), ours marked ``current``."""
        text = self._airport_text()
        return text if isinstance(text, Unavailable) else parse_airport_scan(text)

    # ----- M8 Battery: see battery_mac.py -----

    def battery(self):
        from . import battery_mac
        return battery_mac.battery(self)

    def gpus(self):
        program = self.find_program('ioreg')
        if program is None:
            return Unavailable(MAC_GPU)
        try:
            result = self.runner([program, *IOREG], timeout=5)
        except ProgramProblem:
            return Unavailable(MAC_GPU)
        found = parse_ioreg(result.out) if result.code == 0 else []
        return found or Unavailable(MAC_GPU)

    # ----- disk health (M8): see disks_mac.py -----

    def drive_health(self):
        from . import disks_mac
        return disks_mac.drive_health(self)

    # ----- M7 Home devices: Local Network permission and the neighbour table -----

    def touch_refused(self, error: OSError):
        """macOS 15+ blocks an app without Local Network permission (refused, or the question not answered yet) from
        sending to the home network: the send fails at once with "no route to host" (or "not permitted")."""
        if error.errno in (errno.EHOSTUNREACH, errno.EPERM, errno.EACCES):
            return Unavailable(LOCAL_NETWORK)
        return False

    def neighbours(self, answered: bool = False):
        """``arp -an``: numbers only (-n: no names looked up), the same in every language. ``arp`` does not say
        whether an entry was confirmed (``confirms_neighbours`` is False): entries stay up to about 20 minutes."""
        program = self.find_program('arp')
        if program is None:
            return Unavailable(NOT_SUPPORTED)
        try:
            result = self.runner([program, '-an'], timeout=10)
        except ProgramProblem:
            return Unavailable(NOT_SUPPORTED)
        return parse_arp(result.out) if result.code == 0 else Unavailable(NOT_SUPPORTED)

    # ----- M9 Storage: show a file or folder in Finder -----

    def read_uncached(self, path, block: int = 4 * 2**20, on_block=None):
        """M10 Benchmark: ``F_NOCACHE`` read (see ``uncached.py``)."""
        from . import uncached
        return self._uncached(uncached.read_mac, path, block, on_block)

    def network_fixes(self):                                    # M11 safe fixes
        from .netconfig_mac import MacFixes
        return MacFixes(self)

    def reveal_command(self, path: str):
        """``open -R <path>``: Finder opens the folder with the item selected."""
        program = self.find_program('open') or Path('/usr/bin/open')
        return [str(program), '-R', path]

    def open_command(self, path: str):
        """``open <file>``: opens the file with its default program (the browser, for the Health report)."""
        program = self.find_program('open') or Path('/usr/bin/open')
        return [str(program), path]

    # macOS 11+ splits the startup drive in two volumes: the sealed system volume at ``/`` and the Data volume
    # (``/System/Volumes/Data``) that holds Users, Applications, Library… and is joined into ``/`` by "firmlinks". The
    # two have different device numbers, and the Data volume is also visible under its own name: so a scan of ``/``
    # accepts the Data volume's device and does not enter ``/System/Volumes/Data`` itself (it would count it twice).
    DATA_VOLUME = '/System/Volumes/Data'

    def same_drive_devices(self, path: str, stat=None) -> frozenset:
        if str(path).rstrip('/') != '':                  # only the startup volume's root has this split
            return frozenset()
        try:
            return frozenset({(stat or (lambda p: Path(p).stat()))(self.DATA_VOLUME).st_dev})
        except OSError:                                  # an older Mac: one volume, nothing to add
            return frozenset()

    def duplicate_paths(self, path: str) -> frozenset:
        return frozenset({self.DATA_VOLUME}) if str(path).rstrip('/') == '' else frozenset()


    # ----- M9 Startup apps -----
    launchd_folders = None      # (folder, kind) pairs to read (tests give their own); None = the three real ones

    def startup_items(self):
        """The launchd jobs that start by themselves (``RunAtLoad`` or ``KeepAlive``) in the person's LaunchAgents
        (when they sign in), /Library/LaunchAgents (when anyone signs in) and /Library/LaunchDaemons (with the
        computer): their property lists are read with ``plistlib``; on or off as the system records it
        (``launchctl print-disabled``, else the list's own ``Disabled``). Apple's own jobs (/System) are not listed.
        The login items added in System Settings are listed only to administrators (``sfltool``): that is said as
        hidden, never read through System Events (it would ask for permission)."""
        from . import startup
        folders = self.launchd_folders or [
            (self.home / 'Library' / 'LaunchAgents', START_SIGN_IN),
            (Path('/Library/LaunchAgents'), START_ANY_SIGN_IN), (Path('/Library/LaunchDaemons'), START_BOOT)]
        overrides = self._disabled_jobs()
        hidden, items = [Unavailable(STARTUP_LOGIN_ITEMS)], []
        for folder, kind in folders:
            try:
                files = sorted(p for p in Path(folder).iterdir() if p.suffix == '.plist')
            except FileNotFoundError:
                continue
            except OSError:
                hidden.append(Unavailable(NEEDS_ADMIN))
                continue
            for file in files:
                try:
                    item = startup.plist_item(file, kind, overrides)
                except ValueError:
                    hidden.append(Unavailable(STARTUP_FILE_DAMAGED))
                    continue
                except OSError:
                    hidden.append(Unavailable(NEEDS_ADMIN))
                    continue
                if item:
                    items.append(item)
        return StartupList(tuple(items), tuple({h.reason: h for h in hidden}.values()))

    def _disabled_jobs(self) -> dict:
        """label → True (turned off) / False (turned on), what the person turned off in System Settings; {} when
        ``launchctl`` will not say."""
        from . import startup
        program = self.find_program('launchctl')
        if program is None:
            return {}
        found = {}
        for domain in ('system', f'gui/{getattr(os, "getuid", lambda: 0)()}'):               # the person's own answer wins
            try:
                result = self.runner([program, 'print-disabled', domain], timeout=5)
            except ProgramProblem:
                continue
            if result.code == 0:
                found.update(startup.disabled_labels(result.out))
        return found


# ----- M7 Home devices: reading ``arp -an`` -----
_ARP = re.compile(r'\((\d+\.\d+\.\d+\.\d+)\) at ([0-9A-Fa-f]{1,2}(?::[0-9A-Fa-f]{1,2}){5})\b')


def parse_arp(text: str) -> list[Neighbour]:
    """The complete entries of ``arp -an`` ("? (10.0.0.1) at 0:0:5e:0:53:1 on en0 ifscope [ethernet]"); lines with
    "(incomplete)", broadcast and multicast entries are left out."""
    found = []
    for address, raw in _ARP.findall(text):
        hardware = hardware_text(raw)
        if unicast_hardware(hardware):
            found.append(Neighbour(address, hardware))
    return found
