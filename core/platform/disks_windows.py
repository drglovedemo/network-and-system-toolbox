"""Windows: each physical drive's health without administrator rights (Disk health, M8).

Tried on a real Windows 11 PC as a normal user (PROJECT-PLAN risk 5, 14 December 2026): a drive opened with *no*
access rights (``CreateFileW(\\\\.\\PhysicalDriveN, 0, …)``) still answers ``IOCTL_STORAGE_QUERY_PROPERTY``:

- the device description (bus type, model, serial number);
- its temperatures and the drive's own warning / critical limits (``StorageDeviceTemperatureProperty``);
- on an NVMe drive, the whole NVMe health log (log page 2, ``StorageDeviceProtocolSpecificProperty``): critical
  warning bits, temperature, spare, % of life used, power-on hours, media errors, unsafe shutdowns.

Opening the drive for reading is refused (error 5), so a SATA drive's SMART attributes (ATA pass-through) need admin
rights, and so does ``MSFT_StorageReliabilityCounter`` (it answers nothing). Windows' own health flag
(``MSFT_PhysicalDisk.HealthStatus``: Healthy / Warning / Unhealthy) is read through PowerShell's ``Get-CimInstance``
as numbers in JSON, so the language Windows speaks does not matter. Drive letters come from
``IOCTL_STORAGE_GET_DEVICE_NUMBER`` on ``\\\\.\\C:`` (no access rights needed either). Nothing is ever written.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import NamedTuple

from . import (DRIVE_HDD, DRIVE_NO_DETAILS, DRIVE_NVME, DRIVE_OTHER, DRIVE_SSD, NEEDS_ADMIN, NOT_SUPPORTED, OS_FAILING,
               OS_HEALTHY, OS_UNKNOWN, OS_WARNING, DriveHealth, Unavailable)
from ..errors import ProgramProblem

IOCTL_STORAGE_QUERY_PROPERTY = 0x2D1400
IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x2D1080
PROPERTY_DEVICE = 0                         # StorageDeviceProperty → STORAGE_DEVICE_DESCRIPTOR
PROPERTY_PROTOCOL = 50                      # StorageDeviceProtocolSpecificProperty (the NVMe health log)
PROPERTY_TEMPERATURE = 52                   # StorageDeviceTemperatureProperty
PROTOCOL_NVME, NVME_LOG_PAGE, NVME_HEALTH_LOG = 3, 2, 2
NVME_LOG_SIZE = 512
PROTOCOL_DATA_SIZE = 40                     # STORAGE_PROTOCOL_SPECIFIC_DATA
MAX_DRIVES = 32                             # PhysicalDrive0 … 31 are tried (a missing number is cheap: "not found")

# STORAGE_BUS_TYPE values
BUS_ATA, BUS_USB, BUS_SAS, BUS_SATA, BUS_NVME = 3, 7, 10, 11, 17
BUS_1394, BUS_SD, BUS_MMC = 4, 12, 13
VIRTUAL_BUSES = {14, 15, 16}                # virtual disks, mounted disk image files, Storage Spaces: not real drives
EXTERNAL_BUSES = {BUS_USB, BUS_1394, BUS_SD, BUS_MMC}
SATA_BUSES = {BUS_ATA, BUS_SATA}

# MSFT_PhysicalDisk numbers
HEALTH = {0: OS_HEALTHY, 1: OS_WARNING, 2: OS_FAILING}
MEDIA_HDD, MEDIA_SSD = 3, 4
FLAGS_SCRIPT = ('Get-CimInstance -Namespace root/Microsoft/Windows/Storage -ClassName MSFT_PhysicalDisk | '
                'Select-Object DeviceId,HealthStatus,MediaType,BusType | ConvertTo-Json -Compress')


class Flag(NamedTuple):
    health: str                 # OS_*
    media: int | None           # MEDIA_HDD / MEDIA_SSD / other


# ----- reading the answers (pure functions: the tests feed them made-up bytes) -----

def _text(data: bytes, offset: int) -> str:
    if not offset or offset >= len(data):
        return ''
    end = data.find(b'\0', offset)
    return data[offset:end if end >= 0 else len(data)].decode('ascii', 'replace').strip().rstrip('.').strip()


def parse_descriptor(data: bytes) -> tuple[int, str, str, bool]:
    """STORAGE_DEVICE_DESCRIPTOR → (bus type, model, serial, removable)."""
    removable = bool(data[10])
    vendor_at, product_at, _, serial_at, bus = struct.unpack_from('<IIIII', data, 12)
    vendor, product = _text(data, vendor_at), _text(data, product_at)
    model = f'{vendor} {product}' if vendor and not product.startswith(vendor) else product or vendor
    return bus, model.strip(), _text(data, serial_at), removable


def parse_temperature(data: bytes) -> tuple[float | None, float | None, float | None]:
    """STORAGE_TEMPERATURE_DATA_DESCRIPTOR → (°C now: the first sensor, warning limit, critical limit). A limit of 0 or
    less means "not given"."""
    critical, warning, count = struct.unpack_from('<hhH', data, 8)
    now = struct.unpack_from('<h', data, 24 + 2)[0] if count and len(data) >= 24 + 16 else None
    return (float(now) if now is not None and now > -100 else None,
            float(warning) if warning > 0 else None, float(critical) if critical > 0 else None)


def nvme_query() -> bytes:
    """The question for log page 2 (the NVMe health log): STORAGE_PROPERTY_QUERY + STORAGE_PROTOCOL_SPECIFIC_DATA +
    room for the answer."""
    protocol = struct.pack('<10I', PROTOCOL_NVME, NVME_LOG_PAGE, NVME_HEALTH_LOG, 0, PROTOCOL_DATA_SIZE, NVME_LOG_SIZE,
                           0, 0, 0, 0)
    return struct.pack('<II', PROPERTY_PROTOCOL, 0) + protocol + bytes(NVME_LOG_SIZE)


def nvme_log_from_answer(data: bytes) -> bytes | None:
    """STORAGE_PROTOCOL_DATA_DESCRIPTOR → the 512-byte log (its offset is counted from the protocol data, at byte 8)."""
    if len(data) < 8 + PROTOCOL_DATA_SIZE:
        return None
    offset, length = struct.unpack_from('<II', data, 8 + 16)
    log = data[8 + offset: 8 + offset + min(length, NVME_LOG_SIZE)]
    return log if len(log) >= 200 else None


def parse_nvme_health(log: bytes) -> dict:
    """The NVMe health log (NVMe spec, "SMART / Health Information", log page 2) → DriveHealth fields."""
    def counter(offset):                    # 16-byte little-endian counters
        return int.from_bytes(log[offset:offset + 16], 'little')
    kelvin = struct.unpack_from('<H', log, 1)[0]
    return {'critical_warning': log[0], 'temperature': float(kelvin - 273) if kelvin else None,
            'available_spare': log[3], 'spare_threshold': log[4], 'percentage_used': log[5],
            'power_on_hours': counter(128), 'unsafe_shutdowns': counter(144), 'media_errors': counter(160)}


def parse_flags(text: str) -> dict[int, Flag]:
    """``Get-CimInstance MSFT_PhysicalDisk | ConvertTo-Json`` → {drive number: Flag}. One disk is a JSON object, more
    are a list; anything unreadable gives {}."""
    try:
        found = json.loads(text) if text.strip() else []
    except ValueError:
        return {}
    flags = {}
    for disk in found if isinstance(found, list) else [found]:
        try:
            number = int(disk.get('DeviceId'))
        except (TypeError, ValueError, AttributeError):
            continue
        media = disk.get('MediaType')
        flags[number] = Flag(HEALTH.get(disk.get('HealthStatus'), OS_UNKNOWN), media if isinstance(media, int) else None)
    return flags


def kind_of(bus: int, flag: Flag | None) -> str:
    if bus == BUS_NVME:
        return DRIVE_NVME
    media = flag.media if flag else None
    return DRIVE_SSD if media == MEDIA_SSD else DRIVE_HDD if media == MEDIA_HDD else DRIVE_OTHER


def build(number: int, description: bytes, temperature: bytes | None, nvme_log: bytes | None, flag: Flag | None,
          letters=()) -> DriveHealth | None:
    """One drive's DriveHealth from what Windows answered (None for a virtual disk)."""
    bus, model, serial, removable = parse_descriptor(description)
    if bus in VIRTUAL_BUSES:
        return None
    values: dict = {}
    if temperature:
        now, warning, critical = parse_temperature(temperature)
        values.update(temperature=now, temperature_warning=warning, temperature_critical=critical)
    if nvme_log:
        health = parse_nvme_health(nvme_log)
        if health['temperature'] is None:
            health.pop('temperature')
        values.update(health)
    if nvme_log:
        missing = None
    elif bus in SATA_BUSES or bus == BUS_SAS:
        missing = Unavailable(NEEDS_ADMIN)              # SMART attributes need a drive opened for reading: admin
    else:
        missing = Unavailable(DRIVE_NO_DETAILS)         # USB cases and card readers pass no health numbers on
    return DriveHealth(f'PhysicalDrive{number}', model, serial, kind_of(bus, flag),
                       external=bus in EXTERNAL_BUSES or (removable and bus != BUS_NVME), volumes=tuple(letters),
                       os_status=flag.health if flag else OS_UNKNOWN, missing=missing, **values)


# ----- asking Windows -----

class StorageApi:
    """The few kernel32 calls, through ctypes. Tests give a fake with the same methods."""

    def __init__(self):
        self._kernel = None

    def _api(self):
        if self._kernel is None:
            import ctypes
            from ctypes import wintypes as wt
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.CreateFileW.restype = wt.HANDLE
            kernel.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD,
                                           wt.HANDLE]
            kernel.DeviceIoControl.restype = wt.BOOL
            kernel.DeviceIoControl.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, wt.DWORD, ctypes.c_void_p,
                                               wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
            kernel.CloseHandle.argtypes = [wt.HANDLE]
            self._kernel = kernel
        return self._kernel

    def _ask(self, path: str, code: int, question: bytes, room: int = 4096) -> bytes | None:
        """Open ``path`` with no access rights (reading is refused without admin; these questions are not) and ask."""
        import ctypes
        from ctypes import wintypes as wt
        kernel = self._api()
        handle = kernel.CreateFileW(path, 0, 3, None, 3, 0, None)        # share read + write, open existing
        if handle is None or handle == wt.HANDLE(-1).value:
            return None
        try:
            answer = ctypes.create_string_buffer(room)
            given = wt.DWORD()
            source = ctypes.create_string_buffer(question, len(question))
            ok = kernel.DeviceIoControl(handle, code, source, len(question), answer, room, ctypes.byref(given), None)
            return answer.raw[:given.value] if ok else None
        finally:
            kernel.CloseHandle(handle)

    def description(self, number: int) -> bytes | None:
        return self._ask(rf'\\.\PhysicalDrive{number}', IOCTL_STORAGE_QUERY_PROPERTY,
                         struct.pack('<II4x', PROPERTY_DEVICE, 0))

    def temperature(self, number: int) -> bytes | None:
        return self._ask(rf'\\.\PhysicalDrive{number}', IOCTL_STORAGE_QUERY_PROPERTY,
                         struct.pack('<II4x', PROPERTY_TEMPERATURE, 0))

    def nvme_log(self, number: int) -> bytes | None:
        answer = self._ask(rf'\\.\PhysicalDrive{number}', IOCTL_STORAGE_QUERY_PROPERTY, nvme_query())
        return nvme_log_from_answer(answer) if answer else None

    def drive_of(self, letter: str) -> int | None:
        """The drive number a drive letter ('C:') is on (None for a volume spread over several drives)."""
        answer = self._ask(rf'\\.\{letter}', IOCTL_STORAGE_GET_DEVICE_NUMBER, b'', 64)
        return struct.unpack_from('<III', answer)[1] if answer and len(answer) >= 12 else None


def read_flags(system) -> dict[int, Flag]:
    """Windows' own health flag per drive number; {} when PowerShell is missing, slow or says nothing usable."""
    program = system.find_program('powershell')
    if program is None:
        fallback = Path(system.env.get('SystemRoot') or r'C:\Windows') / 'System32' / 'WindowsPowerShell' / 'v1.0' / \
            'powershell.exe'
        program = fallback if fallback.is_file() else None
    if program is None:
        return {}
    try:
        result = system.runner([program, '-NoProfile', '-NonInteractive', '-Command', FLAGS_SCRIPT], timeout=30)
    except ProgramProblem:
        return {}
    return parse_flags(result.out) if result.code == 0 else {}


def letters_by_drive(system, api) -> dict[int, list[str]]:
    found: dict[int, list[str]] = {}
    try:
        parts = system.ps.disk_partitions(all=False)
    except OSError:
        return found
    for part in parts:
        if not system.keep_disk(part):
            continue
        letter = system.disk_name(part)
        try:
            number = api.drive_of(letter)
        except OSError:
            number = None
        if number is not None:
            found.setdefault(number, []).append(letter)
    return {number: sorted(letters) for number, letters in found.items()}


def drive_health(system, api) -> list[DriveHealth] | Unavailable:
    """Every physical drive Windows shows a normal user, with its flag, temperature and (NVMe) health log."""
    drives = []
    flags = None
    letters = None
    for number in range(MAX_DRIVES):
        try:
            description = api.description(number)
        except OSError:
            description = None
        if not description:
            continue
        if flags is None:                       # asked only once there is a drive (PowerShell takes about a second)
            flags = read_flags(system)
            letters = letters_by_drive(system, api)
        try:
            temperature = api.temperature(number)
            log = api.nvme_log(number) if parse_descriptor(description)[0] == BUS_NVME else None
        except OSError:
            temperature, log = None, None
        drive = build(number, description, temperature, log, flags.get(number), letters.get(number, ()))
        if drive is not None:
            drives.append(drive)
    return drives or Unavailable(NOT_SUPPORTED)
