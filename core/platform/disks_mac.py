"""macOS: each physical drive's health without admin rights (Disk health, M8).

``diskutil list -plist physical`` names the physical drives (disk images and APFS containers are left out);
``diskutil info -plist diskN`` gives each one's model, bus, solid-state or not, internal or not, and the system's own
SMART flag (``SMARTStatus``: Verified / Failing / Not Supported). ``system_profiler -json SPNVMeDataType
SPSerialATADataType`` adds the serial number (only to tell drives apart; it is hashed by the tool, never shown or
saved). The keys are not translated. macOS gives no health numbers itself: more detail needs smartmontools
(``smartctl``), which the Disk health tool runs when it is on this Mac (Homebrew puts it in /opt/homebrew/bin).
Not yet tried on a real Mac: written from Apple's documented keys.
"""
from __future__ import annotations

import json
import plistlib
from xml.parsers.expat import ExpatError

from . import (DRIVE_HDD, DRIVE_NVME, DRIVE_OTHER, DRIVE_SSD, NEEDS_SMARTCTL, NOT_SUPPORTED,
               OS_FAILING, OS_NO_DETAILS, OS_HEALTHY, OS_UNKNOWN, DriveHealth, Unavailable)
from ..errors import ProgramProblem

SMART_FLAGS = {'verified': OS_HEALTHY, 'failing': OS_FAILING}
NVME_BUSES = {'apple fabric', 'pci-express', 'pci', 'nvme', 'nvm express'}
EXTERNAL_BUSES = {'usb', 'thunderbolt', 'firewire', 'secure digital'}
PROFILER_TYPES = ['SPNVMeDataType', 'SPSerialATADataType']


def _plist(text: str):
    try:
        return plistlib.loads(text.encode('utf-8'))
    except (plistlib.InvalidFileException, ExpatError, ValueError, TypeError):     # a cut-off answer: ExpatError
        return None


def parse_whole_disks(text: str) -> list[str]:
    found = _plist(text)
    disks = found.get('WholeDisks') if isinstance(found, dict) else None
    return [d for d in disks if isinstance(d, str)] if isinstance(disks, list) else []


def parse_disk_info(text: str) -> dict:
    found = _plist(text)
    return found if isinstance(found, dict) else {}


def parse_serials(text: str) -> dict[str, str]:
    """system_profiler's JSON → {'disk0': serial}: every entry with a ``bsd_name`` and a ``device_serial``, however
    deeply the controllers nest them."""
    try:
        found = json.loads(text)
    except ValueError:
        return {}
    serials: dict[str, str] = {}

    def walk(value):
        if isinstance(value, dict):
            name, serial = value.get('bsd_name'), value.get('device_serial')
            if isinstance(name, str) and isinstance(serial, str) and serial.strip():
                serials[name] = serial.strip()
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)
    walk(found)
    return serials


def build(info: dict, serial: str = '') -> DriveHealth | None:
    """One drive from ``diskutil info -plist`` (None when it is not a physical drive)."""
    name = info.get('DeviceIdentifier')
    if not isinstance(name, str) or info.get('VirtualOrPhysical') == 'Virtual':
        return None
    bus = str(info.get('BusProtocol') or '').strip().lower()
    solid = info.get('SolidState')
    if solid is True and bus in NVME_BUSES:
        kind = DRIVE_NVME
    elif solid is True:
        kind = DRIVE_SSD
    elif solid is False:
        kind = DRIVE_HDD
    else:
        kind = DRIVE_OTHER
    flag = SMART_FLAGS.get(str(info.get('SMARTStatus') or '').strip().lower(), OS_UNKNOWN)
    external = bus in EXTERNAL_BUSES or info.get('Internal') is False
    missing = Unavailable(NEEDS_SMARTCTL if flag != OS_UNKNOWN else OS_NO_DETAILS)
    return DriveHealth(name, str(info.get('MediaName') or '').strip(), serial, kind, external=external,
                       os_status=flag, missing=missing)


def _run(system, args, timeout=15):
    try:
        result = system.runner(args, timeout=timeout)
    except ProgramProblem:
        return None
    return result.out if result.code == 0 else None


def drive_health(system) -> list[DriveHealth] | Unavailable:
    diskutil = system.find_program('diskutil')
    if diskutil is None:
        return Unavailable(NOT_SUPPORTED)
    listing = _run(system, [diskutil, 'list', '-plist', 'physical'])
    names = parse_whole_disks(listing) if listing else []
    if not names:
        return Unavailable(NOT_SUPPORTED)
    profiler = system.find_program('system_profiler')
    answer = _run(system, [profiler, '-json', *PROFILER_TYPES], timeout=30) if profiler else None
    serials = parse_serials(answer) if answer else {}
    drives = []
    for name in names:
        text = _run(system, [diskutil, 'info', '-plist', name])
        drive = build(parse_disk_info(text), serials.get(name, '')) if text else None
        if drive is not None:
            drives.append(drive)
    return drives or Unavailable(NOT_SUPPORTED)
