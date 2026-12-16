"""M11 safe fixes on Windows (docs/FIXES.md has the exact commands and why each was chosen).

- **Which adapter:** the one Windows' own routing table uses for the internet (``GetBestRoute``, as the rest of the
  app), its GUID (``ConvertInterfaceLuidToGuid``) so it is found again after a restart, its name for display only.
- **Reading DNS (no admin):** the registry, per adapter GUID: ``Tcpip\\Parameters\\Interfaces\\{GUID}`` values
  ``NameServer`` (set by hand; empty = automatic), ``DhcpNameServer`` (what the router gives) and ``EnableDHCP``;
  ``Tcpip6\\...\\{GUID}`` ``NameServer`` for IPv6. Language-independent, unlike ``netsh`` / ``ipconfig`` text.
- **Flush DNS (no admin):** ``%SystemRoot%\\System32\\ipconfig.exe /flushdns``; only its exit code is read.
- **Switch DNS / Renew IP (admin):** ONE ``powershell.exe`` started through the UAC prompt (``ShellExecuteExW``,
  verb ``runas``) with a fixed script whose only variable parts are the interface NUMBER (digits) and addresses in
  standard form (``netconfig.checked_servers``, re-checked here). The adapter's name never reaches a command. Nothing
  else runs elevated, and the app itself never does.
"""
from __future__ import annotations

import ntpath
import re
import socket
import sys

from ..errors import ProgramProblem
from . import NO_GATEWAY, NOT_SUPPORTED, Unavailable
from .netconfig import (ADMIN_DECLINED, ADMIN_NONE, ADMIN_UAC, COMMAND_FAILED, DNS_UNREADABLE, TARGET_GONE, TIMED_OUT,
                        VPN_ACTIVE,
                        DnsSetting, NetworkFixes, NetworkTarget, checked_servers, parse_server)

GUID = re.compile(r'^\{[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}\}\Z')
TCPIP = r'SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\{guid}'
TCPIP6 = r'SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters\Interfaces\{guid}'
_PROBE = '1.1.1.1'                  # any internet address: GetBestRoute only looks it up in the routing table
ELEVATED_TIMEOUT = 90.0             # s the elevated command may take after the owner said yes
ERROR_CANCELLED = 1223              # the owner said no to the UAC prompt (or closed it)
FAMILIES = (('ipv4', 'IPv4', 4), ('ipv6', 'IPv6', 6))


class Declined(Exception):
    """The owner said no to the UAC prompt."""


class TimedOut(OSError):
    """The elevated command is still running after the wait: what it changed is not known yet."""


# ---------------------------------------------------------------- the commands (pure: tests check every character)

# Every script starts like this: stop at the first error, and load modules ONLY from Windows' own folder ($PSHOME).
# The usual module path starts with the person's Documents folder, where any program could plant a fake DnsClient
# module that would then run with the admin rights the owner granted.
PREAMBLE = "$ErrorActionPreference = 'Stop'; $env:PSModulePath = Join-Path $PSHOME 'Modules'; "


def interface_number(device) -> int:
    """The interface number as an int, from the system's own digits; ValueError for anything else."""
    text = str(device)
    if not text.isascii() or not text.isdigit() or not 0 < int(text) < 2 ** 31:
        raise ValueError('not an interface number')
    return int(text)


def _quoted(servers) -> str:
    return ','.join(f"'{item}'" for item in servers)


def dns_script(device, before: DnsSetting, after: DnsSetting) -> str:
    """The PowerShell script that changes ``device``'s DNS from ``before`` to ``after``: one statement per family that
    changes; ``-ResetServerAddresses`` = automatic (the router's). ValueError if a value is not safe."""
    index = interface_number(device)
    statements = []
    for attribute, family, version in FAMILIES:
        old, new = getattr(before, attribute), getattr(after, attribute)
        if old == new:
            continue
        pick = f'Get-DnsClientServerAddress -InterfaceIndex {index} -AddressFamily {family}'
        if new is None:
            statements.append(f'{pick} | Set-DnsClientServerAddress -ResetServerAddresses')
        else:
            servers = checked_servers(new, version)
            if not servers:
                raise ValueError('an empty list is written as automatic (None)')
            statements.append(f'{pick} | Set-DnsClientServerAddress -ServerAddresses {_quoted(servers)}')
    if not statements:
        raise ValueError('nothing to change')
    return PREAMBLE + '; '.join(statements)


def renew_script(device) -> str:
    """Renew the DHCP lease of ``device`` only (no release first: the address is usually kept)."""
    index = interface_number(device)
    return (PREAMBLE +
            f"$a = Get-CimInstance -ClassName Win32_NetworkAdapterConfiguration -Filter 'InterfaceIndex = {index}'; "
            "if (-not $a) { exit 3 }; "
            "$r = Invoke-CimMethod -InputObject $a -MethodName RenewDHCPLease; "
            "if ($r.ReturnValue -le 1) { exit 0 } else { exit 4 }")       # 1 = done, takes full effect after a restart


_SAFE_SCRIPT = re.compile(r"[A-Za-z0-9_ $=';:,.|{}\[\]()\-]+")


def powershell_parameters(script: str) -> str:
    """The command line after powershell.exe. The script may only hold the characters the templates above use (no
    double quote, backslash, backtick, '&', '<', '>', '%' or line break), so it can't leave its quotes."""
    if not _SAFE_SCRIPT.fullmatch(script):
        raise ValueError('unexpected character in the script')
    return f'-NoProfile -NonInteractive -WindowStyle Hidden -Command "{script}"'


def split_servers(text, version: int) -> tuple[str, ...]:
    """A registry list ('1.1.1.1,1.0.0.1' or with spaces) → addresses in standard form; ValueError when any item is
    not a plain address of that family (the app would not be able to put it back exactly)."""
    if not isinstance(text, str):
        raise ValueError('not text')
    servers = tuple(parse_server(item) for item in re.split(r'[,\s]+', text.strip()) if item)
    checked_servers(servers, version)
    return servers


# ---------------------------------------------------------------- talking to Windows (ctypes; not in the tests)

def system_dir() -> str:
    """C:\\Windows\\System32 as Windows itself says (never from PATH or an environment variable)."""
    import ctypes
    buffer = ctypes.create_unicode_buffer(260)
    if not ctypes.windll.kernel32.GetSystemDirectoryW(buffer, 260):
        raise OSError('GetSystemDirectoryW failed')
    return buffer.value


def _refuse_in_tests():
    if 'pytest' in sys.modules:
        raise RuntimeError('A real system change must never run during the tests.')


def run_elevated(program: str, parameters: str, directory: str, timeout: float = ELEVATED_TIMEOUT) -> int:
    """Start ``program`` with administrator rights through Windows' own UAC prompt (ShellExecuteExW, verb 'runas'),
    hidden, wait for it and return its exit code. Raises Declined when the owner says no, OSError otherwise."""
    _refuse_in_tests()
    import ctypes
    from ctypes import wintypes

    class ShellExecuteInfo(ctypes.Structure):              # SHELLEXECUTEINFOW
        _fields_ = [('cbSize', wintypes.DWORD), ('fMask', ctypes.c_ulong), ('hwnd', wintypes.HWND),
                    ('lpVerb', wintypes.LPCWSTR), ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR),
                    ('lpDirectory', wintypes.LPCWSTR), ('nShow', ctypes.c_int), ('hInstApp', wintypes.HINSTANCE),
                    ('lpIDList', ctypes.c_void_p), ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY),
                    ('dwHotKey', wintypes.DWORD), ('hIconOrMonitor', wintypes.HANDLE), ('hProcess', wintypes.HANDLE)]

    shell32 = ctypes.WinDLL('shell32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    ole32 = ctypes.WinDLL('ole32')
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(ShellExecuteInfo)]
    shell32.ShellExecuteExW.restype = wintypes.BOOL
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    com = ole32.CoInitializeEx(None, 0x2 | 0x4)             # apartment-threaded, no OLE1 DDE (as ShellExecute asks)
    try:
        info = ShellExecuteInfo(cbSize=ctypes.sizeof(ShellExecuteInfo),
                                fMask=0x40 | 0x100,          # SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC
                                lpVerb='runas', lpFile=program, lpParameters=parameters, lpDirectory=directory,
                                nShow=0)                     # SW_HIDE: no console window appears
        if not shell32.ShellExecuteExW(ctypes.byref(info)):
            error = ctypes.get_last_error()
            if error == ERROR_CANCELLED:
                raise Declined()
            raise OSError(error, 'ShellExecuteExW failed')
        if not info.hProcess:
            raise OSError('no process handle')
        try:
            if kernel32.WaitForSingleObject(info.hProcess, int(timeout * 1000)) != 0:
                raise TimedOut('the command did not finish in time')
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code)):
                raise OSError('no exit code')
            return int(code.value)
        finally:
            kernel32.CloseHandle(info.hProcess)
    finally:
        if com in (0, 1):                                   # S_OK / S_FALSE: this call initialised COM
            ole32.CoUninitialize()


class Adapters:
    """Interface number ↔ GUID ↔ name through iphlpapi (no admin). Tests use a fake with the same three methods."""

    def __init__(self):
        self._dll = None

    def _api(self):
        if self._dll is None:
            import ctypes
            self._dll = ctypes.WinDLL('iphlpapi')
        return self._dll

    def _luid(self, index: int):
        import ctypes
        luid = ctypes.c_uint64()
        return luid if self._api().ConvertInterfaceIndexToLuid(int(index), ctypes.byref(luid)) == 0 else None

    def guid_of(self, index: int) -> str | None:
        import ctypes
        import uuid
        luid = self._luid(index)
        raw = (ctypes.c_ubyte * 16)()
        if luid is None or self._api().ConvertInterfaceLuidToGuid(ctypes.byref(luid), ctypes.byref(raw)) != 0:
            return None
        return '{' + str(uuid.UUID(bytes_le=bytes(raw))).upper() + '}'

    def index_of(self, guid: str) -> int | None:
        import ctypes
        import uuid
        raw = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le)
        luid = ctypes.c_uint64()
        index = ctypes.c_ulong()
        dll = self._api()
        if dll.ConvertInterfaceGuidToLuid(ctypes.byref(raw), ctypes.byref(luid)) != 0:
            return None
        if dll.ConvertInterfaceLuidToIndex(ctypes.byref(luid), ctypes.byref(index)) != 0:
            return None
        return int(index.value) or None

    def alias_of(self, index: int) -> str:
        import ctypes
        luid = self._luid(index)
        buffer = ctypes.create_unicode_buffer(257)
        if luid is None or self._api().ConvertInterfaceLuidToAlias(ctypes.byref(luid), buffer, 257) != 0:
            return ''
        return buffer.value


# ---------------------------------------------------------------- the backend

class WindowsFixes(NetworkFixes):
    system = 'windows'
    admin = {'flush_dns': ADMIN_NONE, 'set_dns': ADMIN_UAC, 'renew_ip': ADMIN_UAC}
    combined_families = False

    def __init__(self, platform, *, adapters=None, registry=None, elevate=None, system_folder=None):
        from .windows import Registry
        self.platform = platform                      # the WindowsPlatform: iphelper (routes), ps (psutil), runner
        self.adapters = adapters or Adapters()
        self.registry = registry or Registry()
        self.elevate = elevate or run_elevated        # (program, parameters, directory) → exit code; raises Declined
        self._system_folder = system_folder

    def system_folder(self) -> str:
        if self._system_folder is None:
            self._system_folder = system_dir()
        return self._system_folder

    # ----- reading -----

    def _values(self, path: str) -> dict:
        try:
            return dict(self.registry.read('HKLM', path))
        except (FileNotFoundError, PermissionError, OSError):
            return {}

    def _describe(self, index: int, guid: str) -> NetworkTarget:
        name = self.adapters.alias_of(index)
        dhcp = self._values(TCPIP.format(guid=guid)).get('EnableDHCP') == 1
        try:
            addresses = self.platform.ps.net_if_addrs().get(name, []) if name else []
        except Exception:
            addresses = []
        ipv6 = any(getattr(item, 'family', None) == socket.AF_INET6 for item in addresses)
        return NetworkTarget(str(index), name, guid, dhcp, ipv6)

    def target(self):
        from .windows import tunnel_adapter
        try:
            found = self.platform.iphelper.best_route(_PROBE)
            if not found or not found[0]:
                return Unavailable(NO_GATEWAY)
            index = found[1]
            if tunnel_adapter(self.platform.iphelper.interface_type(index),
                              self.platform.iphelper.interface_description(index)):
                return Unavailable(VPN_ACTIVE)
            guid = self.adapters.guid_of(index)
        except OSError:
            return Unavailable(NOT_SUPPORTED)
        if not guid or not GUID.match(guid):
            return Unavailable(NOT_SUPPORTED)
        return self._describe(index, guid)

    def find(self, saved: NetworkTarget):
        if not isinstance(saved.key, str) or not GUID.match(saved.key):
            return Unavailable(TARGET_GONE)
        try:
            index = self.adapters.index_of(saved.key)
        except (OSError, ValueError):
            index = None
        if not index:
            return Unavailable(TARGET_GONE)
        return self._describe(index, saved.key)

    def read_dns(self, target: NetworkTarget):
        if not GUID.match(target.key):
            return Unavailable(DNS_UNREADABLE)
        four = self._values(TCPIP.format(guid=target.key))
        six = self._values(TCPIP6.format(guid=target.key))
        try:
            ipv4 = split_servers(four.get('NameServer', ''), 4)
            ipv6 = split_servers(six.get('NameServer', ''), 6)
        except ValueError:
            return Unavailable(DNS_UNREADABLE)
        try:
            router = split_servers(four.get('DhcpNameServer', ''), 4)
        except ValueError:
            router = ()                                # only shown, never put back
        return DnsSetting(ipv4 or None, ipv6 or None, router)

    def connected(self, target: NetworkTarget) -> bool:
        try:
            found = self.platform.iphelper.best_route(_PROBE)
        except OSError:
            return False
        return bool(found and found[0] and str(found[1]) == target.device)

    # ----- changing (only core.fixes.engine.apply calls these) -----

    def flush_dns(self):
        program = ntpath.join(self.system_folder(), 'ipconfig.exe')
        try:
            result = self.platform.runner([program, '/flushdns'], timeout=20)
        except ProgramProblem:
            return Unavailable(COMMAND_FAILED)
        return None if result.code == 0 else Unavailable(COMMAND_FAILED)

    def _elevated(self, script: str):
        folder = self.system_folder()
        program = ntpath.join(folder, 'WindowsPowerShell', 'v1.0', 'powershell.exe')
        parameters = powershell_parameters(script)
        try:
            code = self.elevate(program, parameters, folder)
        except Declined:
            return Unavailable(ADMIN_DECLINED)
        except TimedOut:
            return Unavailable(TIMED_OUT)
        except OSError:
            return Unavailable(COMMAND_FAILED)
        return None if code == 0 else Unavailable(COMMAND_FAILED)

    def set_dns(self, target: NetworkTarget, setting: DnsSetting):
        before = self.read_dns(target)
        if isinstance(before, Unavailable):
            return before
        if before == setting:
            return None
        try:
            script = dns_script(target.device, before, setting)
        except ValueError:                             # a value that is not safe (a damaged journal): nothing runs
            return Unavailable(COMMAND_FAILED)
        return self._elevated(script)

    def renew(self, target: NetworkTarget):
        try:
            script = renew_script(target.device)
        except ValueError:
            return Unavailable(COMMAND_FAILED)
        return self._elevated(script)
