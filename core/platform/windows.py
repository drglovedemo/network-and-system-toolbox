"""Windows: data folder in %APPDATA%, drive letters, the NVIDIA GPU through nvidia-smi (comes with the NVIDIA
driver; usage and temperature need no admin rights), and the network path (router, kind of connection, ping) asked
from Windows itself through its IP Helper library (``iphlpapi``), so nothing depends on the language Windows speaks
and nothing needs admin rights. The Wi-Fi link (signal, link speed) comes from the Native Wi-Fi library (``wlanapi``)
the same way; the network's name is never read.
"""
from __future__ import annotations

import ipaddress
from pathlib import Path

from typing import NamedTuple

from . import (CONNECTION_OTHER, CONNECTION_UNKNOWN, CONNECTION_WIFI, CONNECTION_WIRED, GPU_NO_ANSWER, NO_GATEWAY,
               NO_NVIDIA_SMI, NO_PING, NO_WIFI, NOT_SUPPORTED, PING_TIMEOUT, PING_UNREACHABLE, PROBE_HOP, PROBE_REACHED,
               PROBE_TIMEOUT, PROBE_UNREACHABLE, ROUTE_LOCAL, ROUTE_NORMAL, ROUTE_VPN, WIFI_LOCATION, GpuInfo, HopProbe,
               PingResult, Unavailable, WifiLink, signal_from_rssi)
from . import WifiDetails, WifiNetwork, band_and_channel, band_guess
from dataclasses import replace
from .common import BasePlatform
from ..errors import ProgramProblem
from . import Neighbour                                                  # M7 Home devices
from .common import hardware_text, unicast_hardware                     # M7 Home devices
from . import (NEEDS_ADMIN, START_ANY_SIGN_IN, START_ONCE, START_SIGN_IN, STARTUP_TASKS,       # M9 Startup apps
               StartupItem, StartupList)

NVIDIA_QUERY = ['--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total',
                '--format=csv,noheader,nounits']
MIB = 1024 * 1024


def _number(text: str) -> float | None:
    """'45' → 45.0; '[N/A]', '[Not Supported]' or anything else → None."""
    try:
        return float(text.strip())
    except ValueError:
        return None


def parse_nvidia_smi(text: str) -> list[GpuInfo]:
    """One GpuInfo per line of ``nvidia-smi --query-gpu=name,utilization.gpu,temperature.gpu,memory.used,
    memory.total --format=csv,noheader,nounits`` (the same in every Windows language)."""
    gpus = []
    for line in text.splitlines():
        fields = [field.strip() for field in line.rsplit(',', 4)]     # a name could hold a comma: split from the right
        if len(fields) != 5 or not fields[0]:
            continue
        name, usage, temperature, used, total = fields
        used_mib, total_mib = _number(used), _number(total)
        gpus.append(GpuInfo(name=name, usage=_number(usage), temperature=_number(temperature),
                            memory_used=int(used_mib * MIB) if used_mib is not None else None,
                            memory_total=int(total_mib * MIB) if total_mib is not None else None))
    return gpus


# IP_STATUS values IcmpSendEcho reports (0 = a reply came). Only "timed out" is a plain timeout; the others mean the
# network said there is no way there, or that this computer has no working network.
IP_SUCCESS, IP_REQ_TIMED_OUT = 0, 11010
IP_TTL_EXPIRED_TRANSIT, IP_TTL_EXPIRED_REASSEM = 11013, 11014        # "time exceeded": a router on the way answered
IP_DEST_UNREACHABLE = range(11002, 11006)       # network / host / protocol / port unreachable: a router says no way on
IF_TYPE_ETHERNET, IF_TYPE_WIFI = 6, 71
ECHO_PAYLOAD = b'HealthMultitool'
_PROBE = '1.1.1.1'          # any public address: asks Windows which route it would use to leave the home network


def ping_result(status: int, milliseconds: float) -> PingResult:
    """An IP_STATUS code and the measured time → a PingResult."""
    if status == IP_SUCCESS:
        return PingResult(True, milliseconds)
    return PingResult(False, None, PING_TIMEOUT if status == IP_REQ_TIMED_OUT else PING_UNREACHABLE)


def probe_result(status: int, address: str, milliseconds: float) -> HopProbe:
    """An IP_STATUS code, who answered and the measured time → a HopProbe."""
    if status == IP_SUCCESS:
        return HopProbe(PROBE_REACHED, milliseconds, address)
    if status in (IP_TTL_EXPIRED_TRANSIT, IP_TTL_EXPIRED_REASSEM):
        return HopProbe(PROBE_HOP, milliseconds, address)
    if status == IP_REQ_TIMED_OUT:
        return HopProbe(PROBE_TIMEOUT)
    return HopProbe(PROBE_UNREACHABLE, milliseconds if address else None, address)


IF_TYPE_PPP, IF_TYPE_TUNNEL = 23, 131
TUNNEL_WORDS = ('tap-windows', 'wintun', 'wireguard', 'openvpn', 'vpn', 'tunnel', 'anyconnect', 'nordlynx',
                'globalprotect', 'fortinet', 'pulse secure')       # in the adapter's description (a driver's own name)


def tunnel_adapter(if_type: int | None, description: str) -> bool:
    """A VPN's adapter: a PPP or tunnel interface type, or a description with a VPN program's usual words. (Many VPN
    adapters call themselves plain Ethernet, so the type alone is not enough; "virtual" alone is not a VPN either:
    Hyper-V and WSL adapters are virtual.)"""
    lowered = description.lower()
    return if_type in (IF_TYPE_PPP, IF_TYPE_TUNNEL) or any(word in lowered for word in TUNNEL_WORDS)


def connection_kind(if_type: int | None) -> str:
    if if_type is None:
        return CONNECTION_UNKNOWN
    return {IF_TYPE_ETHERNET: CONNECTION_WIRED, IF_TYPE_WIFI: CONNECTION_WIFI}.get(if_type, CONNECTION_OTHER)


class IpHelper:
    """The three questions put to ``iphlpapi.dll`` through ctypes. Loaded on first use (and only on Windows).
    Tests use a fake with the same three methods."""

    def __init__(self):
        self._dll = None

    def _api(self):
        if self._dll is None:
            import ctypes
            from ctypes import wintypes
            dll = ctypes.WinDLL('iphlpapi', use_last_error=True)
            dll.IcmpCreateFile.restype = wintypes.HANDLE
            dll.IcmpCloseHandle.argtypes = [wintypes.HANDLE]
            dll.IcmpSendEcho.argtypes = [wintypes.HANDLE, ctypes.c_ulong, ctypes.c_char_p, wintypes.WORD,
                                         ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
            dll.IcmpSendEcho.restype = wintypes.DWORD
            self._dll = dll
        return self._dll

    @staticmethod
    def _number(address: str) -> int:
        import ctypes
        import socket
        return ctypes.c_ulong.from_buffer_copy(socket.inet_aton(address)).value

    def echo(self, address: str, timeout_ms: int) -> int:
        """Ping once. Returns the IP_STATUS code (0 = a reply came). Each call has its own handle: safe from threads."""
        import ctypes
        dll = self._api()
        handle = dll.IcmpCreateFile()
        if not handle or handle == ctypes.c_void_p(-1).value:
            return 11050                      # IP_GENERAL_FAILURE
        try:
            reply = ctypes.create_string_buffer(256)        # one ICMP_ECHO_REPLY + payload + room for an error
            count = dll.IcmpSendEcho(handle, self._number(address), ECHO_PAYLOAD, len(ECHO_PAYLOAD), None, reply,
                                     len(reply), timeout_ms)
            if count == 0:
                return ctypes.get_last_error() or 11050
            return int.from_bytes(reply.raw[4:8], 'little')          # ICMP_ECHO_REPLY.Status
        finally:
            dll.IcmpCloseHandle(handle)

    def echo_hop(self, address: str, ttl: int, timeout_ms: int) -> tuple[int, str]:
        """One traceroute probe: a ping that is allowed ``ttl`` hops. Returns (IP_STATUS, who answered as IPv4 text,
        '' when nobody did). A router where the hop limit runs out answers with IP_TTL_EXPIRED_TRANSIT and its own
        address. Each call has its own handle: safe from threads."""
        import ctypes
        import socket

        class Options(ctypes.Structure):                    # IP_OPTION_INFORMATION
            _fields_ = [('Ttl', ctypes.c_ubyte), ('Tos', ctypes.c_ubyte), ('Flags', ctypes.c_ubyte),
                        ('OptionsSize', ctypes.c_ubyte), ('OptionsData', ctypes.c_void_p)]

        dll = self._api()
        handle = dll.IcmpCreateFile()
        if not handle or handle == ctypes.c_void_p(-1).value:
            return 11050, ''                                # IP_GENERAL_FAILURE
        try:
            options = Options(Ttl=max(1, min(255, int(ttl))))
            reply = ctypes.create_string_buffer(256)
            count = dll.IcmpSendEcho(handle, self._number(address), ECHO_PAYLOAD, len(ECHO_PAYLOAD),
                                     ctypes.byref(options), reply, len(reply), timeout_ms)
            if count == 0:
                return ctypes.get_last_error() or 11050, ''
            status = int.from_bytes(reply.raw[4:8], 'little')              # ICMP_ECHO_REPLY.Status
            return status, socket.inet_ntoa(reply.raw[0:4])                # ICMP_ECHO_REPLY.Address
        finally:
            dll.IcmpCloseHandle(handle)

    def best_route(self, destination: str):
        """(next hop address text or None for 'on the same network', interface number), or None without a route."""
        import ctypes
        import socket
        from ctypes import wintypes
        names = ('Dest', 'Mask', 'Policy', 'NextHop', 'IfIndex', 'Type', 'Proto', 'Age', 'NextHopAS',
                 'M1', 'M2', 'M3', 'M4', 'M5')                    # MIB_IPFORWARDROW: fourteen DWORDs

        class Row(ctypes.Structure):
            _fields_ = [(name, wintypes.DWORD) for name in names]

        row = Row()
        if self._api_call('GetBestRoute', self._number(destination), 0, ctypes.byref(row)) != 0:
            return None
        hop = socket.inet_ntoa(row.NextHop.to_bytes(4, 'little')) if row.NextHop else None
        return hop, int(row.IfIndex)

    def _interface_row(self, index: int):
        """The MIB_IFROW of an interface as a 2048-byte buffer (512 bytes of name, then the index, type…), or None."""
        import ctypes
        buffer = ctypes.create_string_buffer(2048)
        buffer[512:516] = int(index).to_bytes(4, 'little')
        return buffer if self._api_call('GetIfEntry', buffer) == 0 else None

    def interface_type(self, index: int) -> int | None:
        """The IANA interface type of an interface (6 Ethernet, 71 Wi-Fi…), or None."""
        buffer = self._interface_row(index)
        return None if buffer is None else int.from_bytes(buffer.raw[516:520], 'little')

    def interface_description(self, index: int) -> str:
        """The adapter's description from its driver ('Intel(R) Ethernet Connection…', 'TAP-Windows Adapter V9'), or ''."""
        buffer = self._interface_row(index)
        if buffer is None:
            return ''
        length = min(int.from_bytes(buffer.raw[600:604], 'little'), 256)          # MIB_IFROW.dwDescrLen, then bDescr
        return buffer.raw[604:604 + length].split(b'\0', 1)[0].decode('latin-1')

    def _api_call(self, name: str, *args) -> int:
        import ctypes
        dll = self._api()
        function = getattr(dll, name)
        function.restype = ctypes.c_ulong
        return function(*args)


# ----- the Native Wi-Fi library (wlanapi.dll) -----
WLAN_CLIENT_VERSION = 2                 # Windows Vista and later
WLAN_CONNECTED = 1                      # wlan_interface_state_connected
OPCODE_CURRENT_CONNECTION = 7           # wlan_intf_opcode_current_connection: signal quality and link speed
OPCODE_RSSI = 0x10000102                # wlan_intf_opcode_rssi: signal strength in dBm
ERROR_ACCESS_DENIED = 5                 # Windows 11 answers this when apps may not use Location (Wi-Fi details)
# The adapter's radio is switched off (Wi-Fi turned off): a scan or a radio list answers one of these.
ERROR_RADIO_OFF = (0x80342002, 5023)    # ERROR_NDIS_DOT11_POWER_STATE_INVALID, ERROR_INVALID_STATE


class WlanReading(NamedTuple):
    status: int                         # 0 = read; otherwise the Windows error code (5 = Location permission)
    quality: int | None = None          # 0-100 %
    rssi: int | None = None             # dBm
    rx_kbps: int | None = None          # the link's receive rate


def _wlan_structures():
    """The ctypes layouts of wlanapi.h (built on first use, only on Windows). The network's name and the router's
    hardware address are in these structures, but the app never reads those fields."""
    import ctypes
    from ctypes import wintypes

    class Guid(ctypes.Structure):
        _fields_ = [('Data1', ctypes.c_ulong), ('Data2', ctypes.c_ushort), ('Data3', ctypes.c_ushort),
                    ('Data4', ctypes.c_ubyte * 8)]

    class InterfaceInfo(ctypes.Structure):              # WLAN_INTERFACE_INFO
        _fields_ = [('InterfaceGuid', Guid), ('strInterfaceDescription', ctypes.c_wchar * 256),
                    ('isState', ctypes.c_uint)]

    class InterfaceList(ctypes.Structure):              # WLAN_INTERFACE_INFO_LIST
        _fields_ = [('dwNumberOfItems', wintypes.DWORD), ('dwIndex', wintypes.DWORD),
                    ('InterfaceInfo', InterfaceInfo * 1)]

    class Association(ctypes.Structure):                # WLAN_ASSOCIATION_ATTRIBUTES
        _fields_ = [('uSSIDLength', ctypes.c_ulong), ('ucSSID', ctypes.c_ubyte * 32), ('dot11BssType', ctypes.c_uint),
                    ('dot11Bssid', ctypes.c_ubyte * 6), ('dot11PhyType', ctypes.c_uint),
                    ('uDot11PhyIndex', ctypes.c_ulong), ('wlanSignalQuality', ctypes.c_ulong),
                    ('ulRxRate', ctypes.c_ulong), ('ulTxRate', ctypes.c_ulong)]

    class Connection(ctypes.Structure):                 # WLAN_CONNECTION_ATTRIBUTES (up to the association part)
        _fields_ = [('isState', ctypes.c_uint), ('wlanConnectionMode', ctypes.c_uint),
                    ('strProfileName', ctypes.c_wchar * 256), ('wlanAssociationAttributes', Association)]

    return InterfaceInfo, InterfaceList, Connection


class WlanApi:
    """The questions put to ``wlanapi.dll`` through ctypes. Loaded on first use (and only on Windows). Tests use a
    fake with the same ``read`` method."""

    def __init__(self):
        self._dll = None

    def _api(self):
        if self._dll is None:
            import ctypes
            from ctypes import wintypes
            dll = ctypes.WinDLL('wlanapi')
            dll.WlanOpenHandle.argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
                                           ctypes.POINTER(wintypes.HANDLE)]
            dll.WlanCloseHandle.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
            dll.WlanEnumInterfaces.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            dll.WlanQueryInterface.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p,
                                               ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(ctypes.c_void_p),
                                               ctypes.c_void_p]
            dll.WlanFreeMemory.argtypes = [ctypes.c_void_p]
            for name in ('WlanOpenHandle', 'WlanCloseHandle', 'WlanEnumInterfaces', 'WlanQueryInterface'):
                getattr(dll, name).restype = wintypes.DWORD
            self._dll = dll
        return self._dll

    def read(self) -> WlanReading | None:
        """The first connected Wi-Fi adapter's link, or None when no Wi-Fi adapter is connected (or there is none)."""
        import ctypes
        from ctypes import wintypes
        dll = self._api()
        info_type, list_type, _ = _wlan_structures()
        negotiated, handle = wintypes.DWORD(), wintypes.HANDLE()
        if dll.WlanOpenHandle(WLAN_CLIENT_VERSION, None, ctypes.byref(negotiated), ctypes.byref(handle)) != 0:
            return None                 # no Wi-Fi service running: a computer without Wi-Fi
        try:
            found = ctypes.c_void_p()
            if dll.WlanEnumInterfaces(handle, None, ctypes.byref(found)) != 0 or not found.value:
                return None
            try:
                listing = ctypes.cast(found, ctypes.POINTER(list_type)).contents
                count = int(listing.dwNumberOfItems)
                if count == 0:
                    return None
                items = ctypes.cast(ctypes.addressof(listing.InterfaceInfo), ctypes.POINTER(info_type * count)).contents
                for item in items:
                    if item.isState == WLAN_CONNECTED:
                        return self._link(dll, handle, item.InterfaceGuid)
                return None
            finally:
                dll.WlanFreeMemory(found)
        finally:
            dll.WlanCloseHandle(handle, None)

    @staticmethod
    def _query(dll, handle, guid, opcode):
        """(status, pointer to the answer). The caller frees the answer with WlanFreeMemory."""
        import ctypes
        from ctypes import wintypes
        size, data = wintypes.DWORD(), ctypes.c_void_p()
        status = dll.WlanQueryInterface(handle, ctypes.byref(guid), opcode, None, ctypes.byref(size),
                                        ctypes.byref(data), None)
        return status, data

    def _rssi(self, dll, handle, guid) -> int | None:
        import ctypes
        status, data = self._query(dll, handle, guid, OPCODE_RSSI)
        if status != 0 or not data.value:
            return None
        try:
            return int(ctypes.c_long.from_address(data.value).value)
        finally:
            dll.WlanFreeMemory(data)

    def _link(self, dll, handle, guid) -> WlanReading:
        import ctypes
        _, _, connection_type = _wlan_structures()
        status, data = self._query(dll, handle, guid, OPCODE_CURRENT_CONNECTION)
        if status != 0 or not data.value:
            rssi = self._rssi(dll, handle, guid)            # sometimes still allowed when the full answer is not
            return WlanReading(0, None, rssi, None) if rssi is not None else WlanReading(status or 1)
        try:
            link = ctypes.cast(data, ctypes.POINTER(connection_type)).contents.wlanAssociationAttributes
            quality, rate = int(link.wlanSignalQuality), int(link.ulRxRate)
        finally:
            dll.WlanFreeMemory(data)
        return WlanReading(0, quality, self._rssi(dll, handle, guid), rate)

    # ----- the Wi-Fi tool: channel and nearby radios (M7) -----

    def _scan_api(self):
        """The library with the two extra functions the Wi-Fi tool uses (WlanScan, WlanGetNetworkBssList)."""
        dll = self._api()
        if not getattr(self, '_scan_ready', False):
            import ctypes
            from ctypes import wintypes
            dll.WlanScan.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                     ctypes.c_void_p]
            dll.WlanGetNetworkBssList.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                                  wintypes.BOOL, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            dll.WlanScan.restype = dll.WlanGetNetworkBssList.restype = wintypes.DWORD
            self._scan_ready = True
        return dll

    def _on_interface(self, ask, *, any_state: bool = False):
        """``ask(dll, handle, guid)`` for the first connected Wi-Fi adapter (with ``any_state``, the first adapter
        when none is connected); None when there is no such adapter."""
        import ctypes
        from ctypes import wintypes
        dll = self._scan_api()
        info_type, list_type, _ = _wlan_structures()
        negotiated, handle = wintypes.DWORD(), wintypes.HANDLE()
        if dll.WlanOpenHandle(WLAN_CLIENT_VERSION, None, ctypes.byref(negotiated), ctypes.byref(handle)) != 0:
            return None
        try:
            found = ctypes.c_void_p()
            if dll.WlanEnumInterfaces(handle, None, ctypes.byref(found)) != 0 or not found.value:
                return None
            try:
                listing = ctypes.cast(found, ctypes.POINTER(list_type)).contents
                count = int(listing.dwNumberOfItems)
                if count == 0:
                    return None
                items = list(ctypes.cast(ctypes.addressof(listing.InterfaceInfo),
                                         ctypes.POINTER(info_type * count)).contents)
                chosen = next((item for item in items if item.isState == WLAN_CONNECTED), None)
                if chosen is None and any_state:
                    chosen = items[0]
                if chosen is None:
                    return None
                guid = type(chosen.InterfaceGuid).from_buffer_copy(chosen.InterfaceGuid)
            finally:
                dll.WlanFreeMemory(found)
            return ask(dll, handle, guid)
        finally:
            dll.WlanCloseHandle(handle, None)

    def _channel(self, dll, handle, guid) -> int | None:
        import ctypes
        status, data = self._query(dll, handle, guid, OPCODE_CHANNEL_NUMBER)
        if status != 0 or not data.value:
            return None
        try:
            return int(ctypes.c_ulong.from_address(data.value).value) or None
        finally:
            dll.WlanFreeMemory(data)

    def read_channel(self) -> int | None:
        """The channel number of the connected Wi-Fi link, or None (not connected, or not told)."""
        return self._on_interface(self._channel)

    def read_details(self):
        """(link reading, channel, the adapter's last list of radios) of the connected Wi-Fi adapter, all on one handle
        (the page asks this every 5 s): (None, None, None) when no Wi-Fi adapter is connected. Nothing is sent."""
        def ask(dll, handle, guid):
            channel = self._channel(dll, handle, guid)
            return self._link(dll, handle, guid), channel, (self._bss_list(dll, handle, guid) if channel else None)
        return self._on_interface(ask) or (None, None, None)

    def _bss_list(self, dll, handle, guid) -> WlanNetworks:
        """The radios the adapter has heard (its last list): only each one's frequency and strength."""
        import ctypes
        entry_type, bss_list_type = _bss_structures()
        found = ctypes.c_void_p()
        status = dll.WlanGetNetworkBssList(handle, ctypes.byref(guid), None, DOT11_BSS_TYPE_ANY, False, None,
                                           ctypes.byref(found))
        if status != 0 or not found.value:
            return WlanNetworks(status or 1)
        try:
            listing = ctypes.cast(found, ctypes.POINTER(bss_list_type)).contents
            count = int(listing.dwNumberOfItems)
            entries = ctypes.cast(ctypes.addressof(listing.wlanBssEntries),
                                  ctypes.POINTER(entry_type * count)).contents if count else []
            heard = tuple((int(entry.ulChCenterFrequency), int(entry.lRssi)) for entry in entries)
        finally:
            dll.WlanFreeMemory(found)
        return WlanNetworks(0, heard)

    def networks(self, scan: bool = False, wait=None) -> WlanNetworks | None:
        """The radios the adapter has heard: its last list (``scan=False``, nothing is sent), or a fresh one (``scan``:
        WlanScan, then ``SCAN_WAIT`` seconds, the time Windows gives drivers to finish). None without a Wi-Fi adapter.
        Only each radio's frequency and strength are read, never its name or hardware address."""
        import ctypes
        import time

        def ask(dll, handle, guid):
            if scan:
                status = dll.WlanScan(handle, ctypes.byref(guid), None, None, None)
                if status != 0:
                    return WlanNetworks(status)
                (wait or time.sleep)(SCAN_WAIT)
            return self._bss_list(dll, handle, guid)
        return self._on_interface(ask, any_state=scan)


# ----- the Wi-Fi tool's extra questions (M7) -----
OPCODE_CHANNEL_NUMBER = 8               # wlan_intf_opcode_channel_number: the connected link's channel
DOT11_BSS_TYPE_ANY = 3                  # dot11_BSS_type_any: every kind of network
SCAN_WAIT = 4.0                         # seconds: Windows gives Wi-Fi drivers 4 s to finish a scan


class WlanNetworks(NamedTuple):
    status: int                         # 0 = read; otherwise the Windows error code (5 = Location permission)
    heard: tuple = ()                   # (centre frequency in kHz, strength in dBm) per radio heard


def _bss_structures():
    """WLAN_BSS_ENTRY and WLAN_BSS_LIST (360 and 8 + 360·n bytes), in fixed-width types. The name (ucSSID) and the
    hardware address (dot11Bssid) are part of the layout, but the app never reads those fields."""
    import ctypes
    u8, u16, u32, i32, u64 = ctypes.c_uint8, ctypes.c_uint16, ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint64

    class BssEntry(ctypes.Structure):
        _fields_ = [('uSSIDLength', u32), ('ucSSID', u8 * 32), ('uPhyId', u32), ('dot11Bssid', u8 * 6),
                    ('dot11BssType', u32), ('dot11BssPhyType', u32), ('lRssi', i32), ('uLinkQuality', u32),
                    ('bInRegDomain', u8), ('usBeaconPeriod', u16), ('ullTimestamp', u64), ('ullHostTimestamp', u64),
                    ('usCapabilityInformation', u16), ('ulChCenterFrequency', u32), ('uRateSetLength', u32),
                    ('usRateSet', u16 * 126), ('ulIeOffset', u32), ('ulIeSize', u32)]

    class BssList(ctypes.Structure):
        _fields_ = [('dwTotalSize', u32), ('dwNumberOfItems', u32), ('wlanBssEntries', BssEntry * 1)]

    return BssEntry, BssList


def networks_from_answer(answer: WlanNetworks | None):
    """A ``WlanApi.networks`` answer → a tuple of WifiNetwork, or Unavailable with the reason."""
    if answer is None or answer.status in ERROR_RADIO_OFF:          # no adapter, or its radio is switched off
        return Unavailable(NO_WIFI)
    if answer.status == ERROR_ACCESS_DENIED:
        return Unavailable(WIFI_LOCATION)
    if answer.status != 0:
        return Unavailable(NOT_SUPPORTED)
    found = []
    for khz, rssi in answer.heard:
        placed = band_and_channel(khz / 1000)
        if placed:
            found.append(WifiNetwork(placed[1], placed[0], rssi))
    return tuple(found)


def _closest(networks, channel: int, rssi: int | None, band: str | None = None):
    """The radio on ``channel`` (and ``band``) whose strength is closest to ``rssi``: most likely the one this
    computer is connected to. None when nothing was heard on that channel."""
    same = [n for n in networks if n.channel == channel and (band is None or n.band == band)]
    if not same:
        return None
    return min(same, key=lambda n: abs((n.rssi if n.rssi is not None else -200) - (rssi if rssi is not None else 0)))


def wifi_scan_marked(networks, details) -> tuple:
    """The scan with the radio this computer is connected to marked ``current`` (same channel and band, the strength
    closest to the link's). Nothing is marked when the link's channel is not known."""
    if not isinstance(details, WifiDetails) or details.channel is None:
        return tuple(networks)
    ours = _closest(networks, details.channel, details.link.rssi, details.band)
    return tuple(replace(n, current=True) if n is ours else n for n in networks)


def wifi_from_reading(reading: WlanReading | None):
    """A WlanApi reading → WifiLink, or Unavailable with the reason."""
    if reading is None or reading.status in ERROR_RADIO_OFF:
        return Unavailable(NO_WIFI)
    if reading.status == ERROR_ACCESS_DENIED:
        return Unavailable(WIFI_LOCATION)
    if reading.status != 0:
        return Unavailable(NOT_SUPPORTED)
    signal = reading.quality if reading.quality is not None else (
        signal_from_rssi(reading.rssi) if reading.rssi is not None else None)
    return WifiLink(signal, reading.rssi, reading.rx_kbps / 1000 if reading.rx_kbps else None)


class WindowsPlatform(BasePlatform):
    name = 'windows'

    def __init__(self, *, iphelper=None, wlan=None, **kwargs):
        super().__init__(**kwargs)
        self.iphelper = iphelper or IpHelper()
        self.wlan = wlan or WlanApi()

    def user_data_root(self) -> Path:
        base = self.env.get('APPDATA')
        return Path(base) if base else self.home / 'AppData' / 'Roaming'

    def keep_disk(self, part) -> bool:
        options = set(part.opts.split(','))
        return bool(part.fstype) and bool(options & {'fixed', 'removable'})

    def disk_name(self, part) -> str:
        return part.mountpoint.rstrip('\\/')          # 'C:\\' → 'C:'

    def is_system_disk(self, part) -> bool:
        system = (self.env.get('SystemDrive') or 'C:').rstrip('\\/').upper()
        return self.disk_name(part).upper() == system

    def exe_name(self, name: str) -> str:
        return name if name.lower().endswith('.exe') else name + '.exe'

    def known_places(self, name: str) -> list[Path]:
        if name != 'nvidia-smi':
            return []
        windows = Path(self.env.get('SystemRoot') or r'C:\Windows')
        programs = Path(self.env.get('ProgramFiles') or r'C:\Program Files')
        return [windows / 'System32' / 'nvidia-smi.exe', programs / 'NVIDIA Corporation' / 'NVSMI' / 'nvidia-smi.exe']

    def gpus(self):
        program = self.find_program('nvidia-smi')
        if program is None:
            return Unavailable(NO_NVIDIA_SMI)
        try:
            result = self.runner([program, *NVIDIA_QUERY], timeout=5)
        except ProgramProblem:
            return Unavailable(GPU_NO_ANSWER)
        found = parse_nvidia_smi(result.out) if result.code == 0 else []
        return found or Unavailable(GPU_NO_ANSWER)

    def set_app_identity(self, app_id: str) -> None:
        """Windows groups a program's windows by its "AppUserModelID"; started from run.pyw that is Python's, so the
        taskbar would show Python's icon. Our own id makes it show the app's icon."""
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except (AttributeError, OSError):
            pass                            # only the icon grouping is lost

    # ----- M8 Battery: see battery_windows.py -----

    battery_api = None                      # tests put a fake BatteryApi here

    def battery(self):
        from . import battery_windows
        if self.battery_api is None:
            self.battery_api = battery_windows.BatteryApi()
        return battery_windows.battery(self, self.battery_api)

    # ----- the network path -----

    def default_gateway(self):
        try:
            found = self.iphelper.best_route(_PROBE)
        except OSError:
            return Unavailable(NO_GATEWAY)
        if not found or not found[0]:
            return Unavailable(NO_GATEWAY)
        return found[0]

    def connection_type(self) -> str:
        try:
            found = self.iphelper.best_route(_PROBE)
            return connection_kind(self.iphelper.interface_type(found[1])) if found else CONNECTION_UNKNOWN
        except OSError:
            return CONNECTION_UNKNOWN

    def ping(self, host: str, timeout: float = 1.0):
        if not self.is_ipv4(host):
            return PingResult(False, None, PING_UNREACHABLE)
        address = str(ipaddress.IPv4Address(host))
        started = self.clock()
        try:
            status = self.iphelper.echo(address, max(1, int(timeout * 1000)))
        except OSError:
            return Unavailable(NO_PING)
        return ping_result(status, (self.clock() - started) * 1000.0)

    def route_to(self, address: str):
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return Unavailable(NOT_SUPPORTED)
        if ip.is_loopback:
            return ROUTE_LOCAL
        if ip.version != 4:
            return Unavailable(NOT_SUPPORTED)                      # GetBestRoute is IPv4 only
        try:
            found = self.iphelper.best_route(str(ip))
            if not found:
                return Unavailable(NO_GATEWAY)
            tunnel = tunnel_adapter(self.iphelper.interface_type(found[1]), self.iphelper.interface_description(found[1]))
        except OSError:
            return Unavailable(NOT_SUPPORTED)
        return ROUTE_VPN if tunnel else ROUTE_NORMAL

    def probe(self, host: str, ttl: int, timeout: float = 1.0):
        if not self.is_ipv4(host):
            return Unavailable(NOT_SUPPORTED)
        address = str(ipaddress.IPv4Address(host))
        started = self.clock()
        try:
            status, answerer = self.iphelper.echo_hop(address, ttl, max(1, int(timeout * 1000)))
        except OSError:
            return Unavailable(NO_PING)
        return probe_result(status, answerer, (self.clock() - started) * 1000.0)

    def wifi_link(self):
        try:
            return wifi_from_reading(self.wlan.read())
        except (OSError, AttributeError):       # no wlanapi.dll (Windows without Wi-Fi support) or no such function
            return Unavailable(NO_WIFI)

    # ----- disk health (M8): see disks_windows.py -----

    storage = None                          # tests put a fake StorageApi here

    def drive_health(self):
        from . import disks_windows
        if self.storage is None:
            self.storage = disks_windows.StorageApi()
        try:
            return disks_windows.drive_health(self, self.storage)
        except (OSError, AttributeError):       # no kernel32 function (very old Windows)
            return Unavailable(NOT_SUPPORTED)

    # ----- M7 Home devices: the neighbour table -----

    neighbour_table = None          # a NeighbourTable, made on first use; tests put a fake with ``read()`` here

    confirms_neighbours = True              # the table's state says which entries were just confirmed

    def neighbours(self, answered: bool = False):
        if self.neighbour_table is None:
            self.neighbour_table = NeighbourTable()
        try:
            rows = self.neighbour_table.read()
        except (OSError, AttributeError):
            return Unavailable(NOT_SUPPORTED)
        return neighbours_from_rows(rows, answered)

    # ----- M7 Wi-Fi: channel, band and nearby radios -----

    def wifi_details(self):
        """The Wi-Fi link with its channel and band (a WifiDetails), or Unavailable like ``wifi_link``. The band comes
        from the adapter's last list of radios heard (no new scan): the radio on our channel closest in strength;
        without one it is guessed from the channel number."""
        try:
            reading, channel, cached = self.wlan.read_details()       # one handle for the whole reading
        except (OSError, AttributeError):       # a library without the channel / list functions: the link alone
            link = self.wifi_link()
            return link if isinstance(link, Unavailable) else WifiDetails(link)
        link = wifi_from_reading(reading)
        if isinstance(link, Unavailable):
            return link
        heard = networks_from_answer(cached) if channel and cached is not None else ()
        ours = _closest(heard, channel, link.rssi) if channel and not isinstance(heard, Unavailable) else None
        return WifiDetails(link, channel or None, ours.band if ours else band_guess(channel))

    def wifi_scan(self):
        """One scan for nearby Wi-Fi radios (only when the owner asks: it takes about 4 s), as a tuple of WifiNetwork
        with ours marked, or Unavailable: NO_WIFI (no adapter), WIFI_LOCATION (Windows 11 without Location
        permission) or NOT_SUPPORTED."""
        try:
            found = networks_from_answer(self.wlan.networks(scan=True))
        except (OSError, AttributeError):
            return Unavailable(NO_WIFI)
        if isinstance(found, Unavailable):
            return found
        return wifi_scan_marked(found, self.wifi_details())

    # ----- M9 Storage: show a file or folder in Explorer -----

    def read_uncached(self, path, block: int = 4 * 2**20, on_block=None):
        """M10 Benchmark: ``FILE_FLAG_NO_BUFFERING`` read (see ``uncached.py``)."""
        from . import uncached
        return self._uncached(uncached.read_windows, path, block, on_block)

    def network_fixes(self):                                    # M11 safe fixes
        from .netconfig_windows import WindowsFixes
        return WindowsFixes(self)

    def reveal_command(self, path: str):
        """``explorer /select,<path>``: opens the folder with the item selected. Explorer's own exit code is not
        meaningful (it is 1 even when it worked), so nothing waits for it."""
        root = self.env.get('SystemRoot') or r'C:\Windows'
        program = Path(root) / 'explorer.exe'
        return [str(program) if program.is_file() else 'explorer', '/select,', str(Path(path))]

    def open_command(self, path: str):
        """``explorer <file>``: opens the file with its default program (the browser, for the Health report)."""
        root = self.env.get('SystemRoot') or r'C:\Windows'
        program = Path(root) / 'explorer.exe'
        return [str(program) if program.is_file() else 'explorer', str(Path(path))]

    # ----- M9 Startup apps -----
    registry = None             # reads the registry (tests give a fake one: read(hive, path, view) → [(name, value)])
    publisher_reader = None     # path → the company named in the program's version information ('' when none)

    def startup_items(self):
        """Run and RunOnce keys (this person's, and all users' in both the 64- and 32-bit views), the two Startup
        folders and the scheduled tasks that start at sign-in or with the computer; on or off as Task Manager records
        it (StartupApproved). Services that start by themselves are only counted. Nothing needs admin rights."""
        from . import startup
        reader = self.registry or Registry()
        hidden, items = [], []

        def read(hive, path, view=0):
            try:
                return reader.read(hive, path, view)
            except FileNotFoundError:
                return []
            except PermissionError:
                hidden.append(Unavailable(NEEDS_ADMIN))
                return []
            except OSError:
                hidden.append(Unavailable(NOT_SUPPORTED))
                return []

        turned_off = {}
        for key in ('Run', 'Run32', 'StartupFolder'):
            off = set()
            for hive in ('HKCU', 'HKLM'):
                for name, data in read(hive, STARTUP_APPROVED + key, 64 if hive == 'HKLM' else 0):
                    if startup.disabled_by_approval(data):
                        off.add(name.lower())
            turned_off[key] = off

        for hive, view, path, approval, kind in (
                ('HKCU', 0, RUN_KEY, 'Run', START_SIGN_IN), ('HKCU', 0, RUN_ONCE_KEY, None, START_ONCE),
                ('HKLM', 64, RUN_KEY, 'Run', START_ANY_SIGN_IN), ('HKLM', 32, RUN_KEY, 'Run32', START_ANY_SIGN_IN),
                ('HKLM', 64, RUN_ONCE_KEY, None, START_ONCE), ('HKLM', 32, RUN_ONCE_KEY, None, START_ONCE)):
            for name, value in read(hive, path, view):
                if not isinstance(value, str) or not value.strip():
                    continue
                program = startup.expand(startup.command_program(value), self.env)
                enabled = name.lower() not in turned_off[approval] if approval else True
                items.append(StartupItem(name, program, kind, enabled, self._publisher(program),
                                         value.strip() if value.strip() != program else ''))

        for folder, kind in ((self.env.get('APPDATA'), START_SIGN_IN), (self.env.get('ProgramData'), START_ANY_SIGN_IN)):
            if not folder:
                continue
            try:
                files = sorted(p for p in (Path(folder) / STARTUP_FOLDER).iterdir()
                               if p.is_file() and p.name.lower() != 'desktop.ini')
            except FileNotFoundError:
                continue
            except PermissionError:
                hidden.append(Unavailable(NEEDS_ADMIN))
                continue
            except OSError:
                hidden.append(Unavailable(NOT_SUPPORTED))
                continue
            for file in files:
                target = ''
                if file.suffix.lower() == '.lnk':
                    try:
                        target = startup.shortcut_target(file.read_bytes())
                    except OSError:
                        pass
                items.append(StartupItem(file.stem, target or str(file), kind,
                                         file.name.lower() not in turned_off['StartupFolder'],
                                         self._publisher(target)))

        tasks = self._scheduled_tasks()
        if tasks is None:
            hidden.append(Unavailable(STARTUP_TASKS))
        else:
            items.extend(replace(task, publisher=self._publisher(task.program)) for task in tasks)
        return StartupList(tuple(items), tuple({h.reason: h for h in hidden}.values()), self._automatic_services())

    def _scheduled_tasks(self):
        """The sign-in and start-up tasks (``schtasks /query /xml``), or None when the list could not be read."""
        from . import startup
        try:
            result = self.runner(['schtasks', '/query', '/xml', 'ONE'], timeout=20)
        except ProgramProblem:
            return None
        if result.code != 0 or not result.out.strip():
            return None
        return startup.tasks_from_xml(result.out)

    def _automatic_services(self):
        """How many Windows services start by themselves (a count only; a few services refuse a normal user and are not
        counted), None when Windows will not list them at all."""
        errors = (AttributeError, OSError, NotImplementedError, getattr(self.ps, 'AccessDenied', OSError),
                  getattr(self.ps, 'NoSuchProcess', OSError))   # a service removed while it is read
        count = 0
        try:
            for service in self.ps.win_service_iter():
                try:
                    count += service.start_type() == 'automatic'
                except errors:
                    continue
        except errors:
            return None
        return count

    def _publisher(self, program: str) -> str:
        if not program:
            return ''
        try:
            return (self.publisher_reader or company_of)(program) or ''
        except (OSError, ValueError):
            return ''


# ----- M7 Home devices: the neighbour table (IP Helper's GetIpNetTable2, numbers only: no text, no language) -----
AF_INET = 2
NL_UNREACHABLE, NL_INCOMPLETE = 0, 1        # NL_NEIGHBOR_STATE values that mean "nobody answered (yet)"
NL_REACHABLE, NL_PERMANENT = 5, 6           # confirmed just now (or fixed). Probe 2 / Delay 3 / Stale 4: an older entry


def _neighbour_row_type():
    """MIB_IPNET_ROW2 (88 bytes on 64-bit Windows). Built on first use."""
    import ctypes

    class Row(ctypes.Structure):
        _fields_ = [('Address', ctypes.c_ubyte * 28),               # SOCKADDR_INET: family (2 bytes), port, IPv4 at 4
                    ('InterfaceIndex', ctypes.c_ulong), ('InterfaceLuid', ctypes.c_uint64),
                    ('PhysicalAddress', ctypes.c_ubyte * 32), ('PhysicalAddressLength', ctypes.c_ulong),
                    ('State', ctypes.c_int), ('Flags', ctypes.c_ubyte), ('ReachabilityTime', ctypes.c_ulong)]
    return Row


class NeighbourTable:
    """Reads the IPv4 neighbour table through ``iphlpapi.dll`` (no admin rights). Tests use a fake with ``read``."""

    def read(self) -> list[tuple[str, bytes, int]]:
        """(IPv4 address text, hardware address bytes, NL_NEIGHBOR_STATE) for every entry. Raises OSError on failure."""
        import ctypes
        import socket
        dll = ctypes.WinDLL('iphlpapi')
        dll.GetIpNetTable2.argtypes = [ctypes.c_ushort, ctypes.POINTER(ctypes.c_void_p)]
        dll.GetIpNetTable2.restype = ctypes.c_ulong
        dll.FreeMibTable.argtypes = [ctypes.c_void_p]
        table = ctypes.c_void_p()
        status = dll.GetIpNetTable2(AF_INET, ctypes.byref(table))
        if status != 0 or not table.value:
            raise OSError(status, 'GetIpNetTable2')
        row_type = _neighbour_row_type()
        try:
            count = ctypes.c_ulong.from_address(table.value).value       # MIB_IPNET_TABLE2.NumEntries, rows at 8
            rows = (row_type * count).from_address(table.value + 8)
            found = []
            for row in rows:
                raw = bytes(row.Address)
                if int.from_bytes(raw[0:2], 'little') != AF_INET:
                    continue
                length = min(int(row.PhysicalAddressLength), 32)
                found.append((socket.inet_ntoa(raw[4:8]), bytes(row.PhysicalAddress[:length]), int(row.State)))
            return found
        finally:
            dll.FreeMibTable(table)


def neighbours_from_rows(rows, answered: bool = False) -> list[Neighbour]:
    """The entries of a device that answered: a state other than unreachable / incomplete and a real hardware
    address (broadcast and multicast entries left out). ``answered``: only entries confirmed just now (reachable or
    permanent), so a device that left and is still being re-checked (stale / delay / probe) is left out."""
    found = []
    for address, raw, state in rows:
        hardware = hardware_text(raw)
        if state in (NL_UNREACHABLE, NL_INCOMPLETE) or not unicast_hardware(hardware):
            continue
        if answered and state not in (NL_REACHABLE, NL_PERMANENT):
            continue
        found.append(Neighbour(address, hardware))
    return found


# ----- M9 Startup apps: the registry and the company named in a program's version information -----
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_ONCE_KEY = r'Software\Microsoft\Windows\CurrentVersion\RunOnce'
STARTUP_APPROVED = 'Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\'    # + Run / Run32 / StartupFolder
STARTUP_FOLDER = r'Microsoft\Windows\Start Menu\Programs\Startup'       # under %APPDATA% and under %ProgramData%


class Registry:
    """Reads the values of one registry key (read access only): ``read('HKCU' | 'HKLM', path, view)`` → [(name, data)];
    view 64 / 32 = the 64- or 32-bit view of the registry, 0 = the program's own. A missing key raises
    FileNotFoundError, a refused one PermissionError."""

    def read(self, hive: str, path: str, view: int = 0):
        import winreg
        root = {'HKCU': winreg.HKEY_CURRENT_USER, 'HKLM': winreg.HKEY_LOCAL_MACHINE}[hive]
        access = winreg.KEY_READ | {0: 0, 64: winreg.KEY_WOW64_64KEY, 32: winreg.KEY_WOW64_32KEY}[view]
        values = []
        with winreg.OpenKey(root, path, 0, access) as key:
            number = 0
            while True:
                try:
                    name, data, _ = winreg.EnumValue(key, number)
                except OSError:                                  # no more values
                    return values
                values.append((name, data))
                number += 1


def company_of(path: str) -> str:
    """The company named in a program's version information (``CompanyName``), '' when the file has none or is not
    there. Read with Windows' own version library; the file is only read."""
    import ctypes
    from ctypes import wintypes
    version = ctypes.WinDLL('version', use_last_error=True)
    version.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    version.GetFileVersionInfoSizeW.restype = wintypes.DWORD
    version.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    version.GetFileVersionInfoW.restype = wintypes.BOOL
    version.VerQueryValueW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
                                       ctypes.POINTER(wintypes.UINT)]
    version.VerQueryValueW.restype = wintypes.BOOL
    if not path or not Path(path).is_file():
        return ''
    size = version.GetFileVersionInfoSizeW(path, None)
    if not size:
        return ''
    data = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(path, 0, size, data):
        return ''
    pointer, length = ctypes.c_void_p(), wintypes.UINT()
    languages = []
    if version.VerQueryValueW(data, '\\VarFileInfo\\Translation', ctypes.byref(pointer), ctypes.byref(length)):
        raw = ctypes.string_at(pointer, length.value)
        languages = [f'{int.from_bytes(raw[i:i + 2], "little"):04x}{int.from_bytes(raw[i + 2:i + 4], "little"):04x}'
                     for i in range(0, len(raw) - 3, 4)]
    for language in languages + ['040904b0', '040904e4']:
        if version.VerQueryValueW(data, f'\\StringFileInfo\\{language}\\CompanyName', ctypes.byref(pointer),
                                  ctypes.byref(length)) and length.value:
            return ctypes.wstring_at(pointer.value, length.value).strip('\x00 ')
    return ''
