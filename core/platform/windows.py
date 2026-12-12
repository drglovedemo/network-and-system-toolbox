"""Windows: data folder in %APPDATA%, drive letters, the NVIDIA GPU through nvidia-smi (comes with the NVIDIA
driver; usage and temperature need no admin rights), and the network path (router, kind of connection, ping) asked
from Windows itself through its IP Helper library (``iphlpapi``), so nothing depends on the language Windows speaks
and nothing needs admin rights.
"""
from __future__ import annotations

import ipaddress
from pathlib import Path

from . import (CONNECTION_OTHER, CONNECTION_UNKNOWN, CONNECTION_WIFI, CONNECTION_WIRED, GPU_NO_ANSWER, NO_GATEWAY,
               NO_NVIDIA_SMI, NO_PING, PING_TIMEOUT, PING_UNREACHABLE, GpuInfo, PingResult, Unavailable)
from .common import BasePlatform
from ..errors import ProgramProblem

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
IF_TYPE_ETHERNET, IF_TYPE_WIFI = 6, 71
ECHO_PAYLOAD = b'HealthMultitool'
_PROBE = '1.1.1.1'          # any public address: asks Windows which route it would use to leave the home network


def ping_result(status: int, milliseconds: float) -> PingResult:
    """An IP_STATUS code and the measured time → a PingResult."""
    if status == IP_SUCCESS:
        return PingResult(True, milliseconds)
    return PingResult(False, None, PING_TIMEOUT if status == IP_REQ_TIMED_OUT else PING_UNREACHABLE)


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

    def interface_type(self, index: int) -> int | None:
        """The IANA interface type of an interface (6 Ethernet, 71 Wi-Fi…), or None."""
        import ctypes
        buffer = ctypes.create_string_buffer(2048)                 # MIB_IFROW: 512 bytes of name, then the index, type
        buffer[512:516] = int(index).to_bytes(4, 'little')
        if self._api_call('GetIfEntry', buffer) != 0:
            return None
        return int.from_bytes(buffer.raw[516:520], 'little')

    def _api_call(self, name: str, *args) -> int:
        import ctypes
        dll = self._api()
        function = getattr(dll, name)
        function.restype = ctypes.c_ulong
        return function(*args)


class WindowsPlatform(BasePlatform):
    name = 'windows'

    def __init__(self, *, iphelper=None, **kwargs):
        super().__init__(**kwargs)
        self.iphelper = iphelper or IpHelper()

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
