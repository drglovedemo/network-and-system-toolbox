"""M8 Battery, Windows: the battery's details from its own driver, the way Microsoft's "enumerating battery devices"
sample does it: SetupAPI lists the battery devices, ``DeviceIoControl`` asks each one (IOCTL_BATTERY_QUERY_TAG,
IOCTL_BATTERY_QUERY_INFORMATION, IOCTL_BATTERY_QUERY_STATUS). It gives the designed and the full-charge capacity
(mWh), the charge cycles and whether it is charging. No administrator rights, no program is run and no text is read,
so the language Windows speaks does not matter. A UPS (a battery box for a desktop) also shows up as a battery: it is
skipped, because it is not the computer's own battery.

The charge, the charger and the time left come from psutil (``BasePlatform.battery_charge``).
"""
from __future__ import annotations

import ctypes
from dataclasses import replace
from typing import NamedTuple

from . import NEEDS_ADMIN, NOT_SUPPORTED, BatteryInfo, Unavailable

# BATTERY_INFORMATION.Capabilities
SYSTEM_BATTERY = 0x80000000                 # the computer's own battery (a UPS does not have this)
CAPACITY_RELATIVE = 0x40000000              # capacities are relative numbers, not mWh
UNKNOWN = 0xFFFFFFFF                        # BATTERY_UNKNOWN_CAPACITY
# BATTERY_STATUS.PowerState
POWER_ON_LINE, DISCHARGING, CHARGING = 0x1, 0x2, 0x4

_IOCTL_QUERY_TAG = 0x294040                 # CTL_CODE(FILE_DEVICE_BATTERY, 0x10, METHOD_BUFFERED, FILE_READ_ACCESS)
_IOCTL_QUERY_INFORMATION = 0x294044         # … 0x11 …
_IOCTL_QUERY_STATUS = 0x29404C              # … 0x13 …
_MAX_DEVICES = 8
_ERROR_ACCESS_DENIED = 5


class Refused(Exception):
    """Windows listed a battery but refused to open it (access denied)."""


class BatteryReading(NamedTuple):
    """One battery as its driver describes it (raw numbers)."""
    capabilities: int
    designed: int
    full: int
    cycles: int
    power_state: int | None = None          # None when the status could not be read


def _structures():
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD), ('Data3', wintypes.WORD),
                    ('Data4', ctypes.c_ubyte * 8)]

    class InterfaceData(ctypes.Structure):                       # SP_DEVICE_INTERFACE_DATA
        _fields_ = [('cbSize', wintypes.DWORD), ('InterfaceClassGuid', GUID), ('Flags', wintypes.DWORD),
                    ('Reserved', ctypes.c_size_t)]

    class QueryInformation(ctypes.Structure):                    # BATTERY_QUERY_INFORMATION
        _fields_ = [('BatteryTag', wintypes.ULONG), ('InformationLevel', ctypes.c_int), ('AtRate', ctypes.c_long)]

    class Information(ctypes.Structure):                         # BATTERY_INFORMATION
        _fields_ = [('Capabilities', wintypes.ULONG), ('Technology', ctypes.c_ubyte), ('Reserved', ctypes.c_ubyte * 3),
                    ('Chemistry', ctypes.c_ubyte * 4), ('DesignedCapacity', wintypes.ULONG),
                    ('FullChargedCapacity', wintypes.ULONG), ('DefaultAlert1', wintypes.ULONG),
                    ('DefaultAlert2', wintypes.ULONG), ('CriticalBias', wintypes.ULONG), ('CycleCount', wintypes.ULONG)]

    class WaitStatus(ctypes.Structure):                          # BATTERY_WAIT_STATUS
        _fields_ = [('BatteryTag', wintypes.ULONG), ('Timeout', wintypes.ULONG), ('PowerState', wintypes.ULONG),
                    ('LowCapacity', wintypes.ULONG), ('HighCapacity', wintypes.ULONG)]

    class Status(ctypes.Structure):                              # BATTERY_STATUS
        _fields_ = [('PowerState', wintypes.ULONG), ('Capacity', wintypes.ULONG), ('Voltage', wintypes.ULONG),
                    ('Rate', ctypes.c_long)]

    tail = (ctypes.c_ubyte * 8)(0xBC, 0xF7, 0x00, 0xAA, 0x00, 0xB7, 0xB3, 0x2A)
    battery_class = GUID(0x72631E54, 0x78A4, 0x11D0, tail)            # GUID_DEVCLASS_BATTERY
    return GUID, InterfaceData, QueryInformation, Information, WaitStatus, Status, battery_class


class BatteryApi:
    """Reads every battery device through ctypes. ``read()`` → a list of BatteryReading (empty without a battery);
    Refused when Windows refused every battery it listed. Tests use a fake with the same ``read()``."""

    def read(self) -> list[BatteryReading]:
        from ctypes import wintypes
        GUID, InterfaceData, QueryInformation, Information, WaitStatus, Status, battery_class = _structures()
        setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
        kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
        setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
        setupapi.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID),
                                                         wintypes.DWORD, ctypes.POINTER(InterfaceData)]
        setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
        setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.POINTER(InterfaceData),
                                                              ctypes.c_void_p, wintypes.DWORD,
                                                              ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
        setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
        kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                         wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel32.CreateFileW.restype = ctypes.c_void_p
        kernel32.DeviceIoControl.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                             ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                             ctypes.c_void_p]
        kernel32.DeviceIoControl.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

        invalid = ctypes.c_void_p(-1).value
        # DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
        devices = setupapi.SetupDiGetClassDevsW(ctypes.byref(battery_class), None, None, 0x2 | 0x10)
        if devices in (None, invalid):
            raise OSError(ctypes.get_last_error(), 'SetupDiGetClassDevs')
        readings, denied = [], 0
        try:
            for index in range(_MAX_DEVICES):
                data = InterfaceData()
                data.cbSize = ctypes.sizeof(InterfaceData)
                if not setupapi.SetupDiEnumDeviceInterfaces(devices, None, ctypes.byref(battery_class), index,
                                                            ctypes.byref(data)):
                    break                                       # ERROR_NO_MORE_ITEMS: no more batteries
                needed = wintypes.DWORD(0)
                setupapi.SetupDiGetDeviceInterfaceDetailW(devices, ctypes.byref(data), None, 0, ctypes.byref(needed),
                                                          None)
                if needed.value < 8:
                    continue
                detail = ctypes.create_string_buffer(needed.value)
                # SP_DEVICE_INTERFACE_DETAIL_DATA_W.cbSize: the fixed part's size (8 on 64-bit Windows, 6 on 32-bit).
                ctypes.c_uint32.from_buffer(detail).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
                if not setupapi.SetupDiGetDeviceInterfaceDetailW(devices, ctypes.byref(data), detail, needed, None,
                                                                 None):
                    continue
                path = ctypes.wstring_at(ctypes.addressof(detail) + 4)
                # GENERIC_READ, shared read/write, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL
                handle = kernel32.CreateFileW(path, 0x80000000, 0x1 | 0x2, None, 3, 0x80, None)
                if handle in (None, invalid):
                    denied += ctypes.get_last_error() == _ERROR_ACCESS_DENIED
                    continue
                try:
                    reading = self._ask(kernel32, handle, QueryInformation, Information, WaitStatus, Status)
                finally:
                    kernel32.CloseHandle(handle)
                if reading is not None:
                    readings.append(reading)
        finally:
            setupapi.SetupDiDestroyDeviceInfoList(devices)
        if not readings and denied:
            raise Refused('access denied')
        return readings

    @staticmethod
    def _ask(kernel32, handle, QueryInformation, Information, WaitStatus, Status) -> BatteryReading | None:
        from ctypes import wintypes
        returned = wintypes.DWORD(0)
        wait, tag = wintypes.ULONG(0), wintypes.ULONG(0)
        if not kernel32.DeviceIoControl(handle, _IOCTL_QUERY_TAG, ctypes.byref(wait), ctypes.sizeof(wait),
                                        ctypes.byref(tag), ctypes.sizeof(tag), ctypes.byref(returned), None) \
                or not tag.value:
            return None                                         # an empty battery bay
        query = QueryInformation(tag.value, 0, 0)               # level 0 = BatteryInformation
        info = Information()
        if not kernel32.DeviceIoControl(handle, _IOCTL_QUERY_INFORMATION, ctypes.byref(query), ctypes.sizeof(query),
                                        ctypes.byref(info), ctypes.sizeof(info), ctypes.byref(returned), None):
            return None
        status_query, status = WaitStatus(tag.value, 0, 0, 0, 0), Status()
        power_state = None
        if kernel32.DeviceIoControl(handle, _IOCTL_QUERY_STATUS, ctypes.byref(status_query),
                                    ctypes.sizeof(status_query), ctypes.byref(status), ctypes.sizeof(status),
                                    ctypes.byref(returned), None):
            power_state = status.PowerState
        return BatteryReading(info.Capabilities, info.DesignedCapacity, info.FullChargedCapacity, info.CycleCount,
                              power_state)


def _known(value: int) -> bool:
    return 0 < value < UNKNOWN


def combine(charge, readings: list[BatteryReading], refused: bool = False):
    """psutil's reading (a BatteryInfo or Unavailable) + the drivers' readings → one BatteryInfo, or
    Unavailable(NO_BATTERY). Several batteries are added together; a UPS is left out."""
    own = [r for r in readings if r.capabilities & SYSTEM_BATTERY]
    if isinstance(charge, Unavailable):
        if not own:
            return charge
        charge = BatteryInfo()                                  # psutil saw nothing, the driver did: no charge numbers
    if not own:
        return replace(charge, details=Unavailable(NEEDS_ADMIN if refused else NOT_SUPPORTED))
    capacities = all(_known(r.designed) and _known(r.full) for r in own)
    # Many laptops' firmware always says 0 cycles: 0 is "not reported" here, never "brand new".
    cycles = [r.cycles for r in own if _known(r.cycles)]
    states = [r.power_state for r in own if r.power_state is not None]
    plugged = charge.plugged
    if plugged is None and states:
        plugged = any(s & POWER_ON_LINE for s in states)
    return BatteryInfo(
        percent=charge.percent, plugged=plugged,
        charging=any(s & CHARGING for s in states) if states else None,
        seconds_left=charge.seconds_left,
        design_capacity=sum(r.designed for r in own) if capacities else None,
        full_capacity=sum(r.full for r in own) if capacities else None,
        unit='' if any(r.capabilities & CAPACITY_RELATIVE for r in own) else 'mWh',
        cycles=max(cycles) if cycles else None,
        details=None if capacities else Unavailable(NOT_SUPPORTED))


def battery(platform, api) -> BatteryInfo | Unavailable:
    """The battery as WindowsPlatform.battery() gives it."""
    charge = platform.battery_charge()
    try:
        return combine(charge, api.read())
    except Refused:
        return combine(charge, [], refused=True)
    except (OSError, AttributeError):       # no setupapi function (very old Windows) or the driver failed
        return combine(charge, [])

