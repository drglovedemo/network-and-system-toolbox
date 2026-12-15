"""M8 Battery, Mac: the battery's details without administrator rights.

- ``ioreg -r -n AppleSmartBattery -a`` (a plist, keys never translated): ``DesignCapacity`` (mAh), the full-charge
  capacity (``NominalChargeCapacity``, else ``AppleRawMaxCapacity``, else ``MaxCapacity`` on older Intel Macs where it
  is in mAh), ``CycleCount``, ``IsCharging``, ``ExternalConnected``, ``PermanentFailureStatus`` (not 0 = a failure).
- ``system_profiler -json SPPowerDataType``: macOS's own condition ("Normal", "Service Recommended"…) and its
  "Maximum Capacity" %, the number System Settings shows (so the app matches it).

Written from Apple's documented keys and saved-style samples; not yet run on a real Mac. The charge, the charger and the
time left come from psutil (``BasePlatform.battery_charge``).
"""
from __future__ import annotations

import json
import plistlib
from dataclasses import replace
from xml.parsers.expat import ExpatError

from . import (BATTERY_NORMAL, BATTERY_SERVICE, BATTERY_UNKNOWN, BATTERY_WORN, NOT_SUPPORTED, BatteryInfo,
               Unavailable)
from ..errors import ProgramProblem

IOREG = ['-r', '-n', 'AppleSmartBattery', '-a']
SYSTEM_PROFILER = ['-json', 'SPPowerDataType']

# macOS's words for the condition (compared in lower case; anything else = the system does not say).
_CONDITIONS = {'good': BATTERY_NORMAL, 'normal': BATTERY_NORMAL,
               'fair': BATTERY_WORN, 'replace soon': BATTERY_WORN,
               'poor': BATTERY_SERVICE, 'service recommended': BATTERY_SERVICE, 'service battery': BATTERY_SERVICE,
               'check battery': BATTERY_SERVICE, 'replace now': BATTERY_SERVICE}


def _number(value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def parse_ioreg(text: str) -> dict | None:
    """The first AppleSmartBattery entry of ``ioreg -a`` (a plist list of dicts); None without a battery or when
    unreadable."""
    try:
        data = plistlib.loads(text.encode('utf-8'))
    except (plistlib.InvalidFileException, ExpatError, ValueError, TypeError):     # a cut-off answer: ExpatError
        return None
    if isinstance(data, dict):
        data = [data]
    for entry in data if isinstance(data, list) else []:
        if isinstance(entry, dict) and entry.get('BatteryInstalled', True):
            return entry
    return None


def full_capacity(entry: dict) -> int | None:
    """What the battery holds when full, in mAh."""
    for key in ('NominalChargeCapacity', 'AppleRawMaxCapacity'):
        if _number(entry.get(key)):
            return entry[key]
    old = _number(entry.get('MaxCapacity'))         # Apple silicon: a percentage (about 100); older Intel Macs: mAh
    return old if old and old > 100 else None


def parse_power(text: str) -> tuple[str, float | None]:
    """macOS's own condition (BATTERY_*) and "Maximum Capacity" % from ``system_profiler -json SPPowerDataType``."""
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return BATTERY_UNKNOWN, None
    for item in data.get('SPPowerDataType', []) if isinstance(data, dict) else []:
        health = item.get('sppower_battery_health_info') if isinstance(item, dict) else None
        if not isinstance(health, dict):
            continue
        condition = _CONDITIONS.get(str(health.get('sppower_battery_health', '')).strip().lower(), BATTERY_UNKNOWN)
        maximum = str(health.get('sppower_battery_health_maximum_capacity', '')).strip().rstrip('%').strip()
        try:
            percent = float(maximum) if maximum else None
        except ValueError:
            percent = None
        return condition, percent if percent is not None and 0 < percent <= 150 else None
    return BATTERY_UNKNOWN, None


def combine(charge, entry: dict | None, condition: str = BATTERY_UNKNOWN, os_health: float | None = None):
    """psutil's reading + the ioreg entry + macOS's condition → one BatteryInfo, or the Unavailable psutil gave."""
    if entry is None:
        if isinstance(charge, Unavailable):
            return charge
        return replace(charge, condition=condition, os_health=os_health)
    if isinstance(charge, Unavailable):         # psutil saw nothing, ioreg did: take the charge from ioreg
        current, top = _number(entry.get('CurrentCapacity')), _number(entry.get('MaxCapacity'))
        charge = BatteryInfo(percent=min(100.0, 100.0 * current / top) if current and top else None,
                             plugged=entry.get('ExternalConnected') if isinstance(entry.get('ExternalConnected'), bool)
                             else None)
    design, full = _number(entry.get('DesignCapacity')), full_capacity(entry)
    if _number(entry.get('PermanentFailureStatus')):
        condition = BATTERY_SERVICE
    charging = entry.get('IsCharging')
    return BatteryInfo(
        percent=charge.percent, plugged=charge.plugged,
        charging=charging if isinstance(charging, bool) else None,
        seconds_left=charge.seconds_left,
        design_capacity=design if design and full else None,
        full_capacity=full if design and full else None,
        unit='mAh', cycles=entry.get('CycleCount') if isinstance(entry.get('CycleCount'), int) else None,
        condition=condition, os_health=os_health,
        details=None if design and full else Unavailable(NOT_SUPPORTED))


def _run(platform, name: str, args) -> str | None:
    program = platform.find_program(name)
    if program is None:
        return None
    try:
        result = platform.runner([program, *args], timeout=30)
    except ProgramProblem:
        return None
    return result.out if result.code == 0 else None


def battery(platform) -> BatteryInfo | Unavailable:
    """The battery as MacPlatform.battery() gives it."""
    charge = platform.battery_charge()
    text = _run(platform, 'ioreg', IOREG)
    entry = parse_ioreg(text) if text else None
    if entry is None and isinstance(charge, Unavailable):
        return charge                           # no battery (a Mac mini, an iMac…): no need to ask system_profiler
    power = _run(platform, 'system_profiler', SYSTEM_PROFILER)
    condition, os_health = parse_power(power) if power else (BATTERY_UNKNOWN, None)
    return combine(charge, entry, condition, os_health)
