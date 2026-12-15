"""Reading smartctl (smartmontools) when it is on this computer. No Qt.

smartctl is never installed by the app (see ``core.programs.SMARTCTL``): it is used when the owner already has it
(Mac: Homebrew). It runs through ``platform.stream_program`` (no shell, no window, Cancel stops it) with ``--json``,
so nothing is read from text meant for people. ``--scan`` lists the drives; each one is read with ``-a`` and
``-n standby`` (a sleeping hard drive is not woken up). A drive smartctl may not open (no admin rights) or that
answers nothing usable becomes an ``Unavailable``; the tool then keeps the system's own reading for it.
"""
from __future__ import annotations

import json

from core.platform import (DRIVE_HDD, DRIVE_NO_DETAILS, DRIVE_NVME, DRIVE_OTHER, DRIVE_SSD, NEEDS_ADMIN, DriveHealth,
                           Unavailable)

ASLEEP = 'asleep'                           # a sleeping drive that smartctl did not wake (a reason code of this tool)

# smartctl's exit status bits (man smartctl, "EXIT STATUS")
OPEN_FAILED = 1 << 1                        # the device could not be opened (or is asleep with -n standby)
SMART_FAILED = 1 << 3                       # the drive's own check says DISK FAILING

# SATA attribute numbers
REALLOCATED, PENDING, UNCORRECTABLE = 5, 197, 198
ADMIN_WORDS = ('admin', 'permission denied', 'access is denied', 'operation not permitted', 'requires root')


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def parse_scan(text: str) -> list[tuple[str, str]]:
    """``smartctl --scan --json`` → [(device name, type)]."""
    try:
        found = json.loads(text)
    except ValueError:
        return []
    devices = found.get('devices') if isinstance(found, dict) else None
    return [(d['name'], d.get('type') or '') for d in devices or []
            if isinstance(d, dict) and isinstance(d.get('name'), str)]


def _messages(report: dict) -> str:
    messages = (report.get('smartctl') or {}).get('messages') or []
    return ' '.join(str(m.get('string', '')) for m in messages if isinstance(m, dict)).lower()


def parse_report(text: str, code: int = 0) -> DriveHealth | Unavailable:
    """``smartctl --json -a`` of one drive → its readings, or Unavailable (refused, asleep, nothing usable)."""
    try:
        report = json.loads(text)
    except ValueError:
        return Unavailable(DRIVE_NO_DETAILS)
    if not isinstance(report, dict):
        return Unavailable(DRIVE_NO_DETAILS)
    status = (report.get('smartctl') or {}).get('exit_status', code)
    status = status if isinstance(status, int) else code
    messages = _messages(report)
    if 'standby' in messages or 'sleep' in messages:
        return Unavailable(ASLEEP)
    if status & OPEN_FAILED:
        return Unavailable(NEEDS_ADMIN if any(w in messages for w in ADMIN_WORDS) else DRIVE_NO_DETAILS)
    device = report.get('device') or {}
    protocol = str(device.get('protocol') or '').lower()
    nvme = report.get('nvme_smart_health_information_log') or {}
    attributes = {a.get('id'): a for a in (report.get('ata_smart_attributes') or {}).get('table') or []
                  if isinstance(a, dict)}
    smart = report.get('smart_status') or {}
    if not nvme and not attributes and 'passed' not in smart:
        return Unavailable(NEEDS_ADMIN if any(w in messages for w in ADMIN_WORDS) else DRIVE_NO_DETAILS)

    def raw(number):
        value = (attributes.get(number) or {}).get('raw') or {}
        return _number(value.get('value'))

    rotation = report.get('rotation_rate')
    if protocol == 'nvme' or nvme:
        kind = DRIVE_NVME
    elif rotation == 0:
        kind = DRIVE_SSD
    elif _number(rotation):
        kind = DRIVE_HDD
    else:
        kind = DRIVE_OTHER
    temperature = _number((report.get('temperature') or {}).get('current'))
    hours = _number((report.get('power_on_time') or {}).get('hours'))
    used = _number(nvme.get('percentage_used'))
    if used is None:
        used = _number((report.get('endurance_used') or {}).get('current_percent'))
    failing = tuple(str(a.get('name') or a.get('id')) for a in attributes.values()
                    if str(a.get('when_failed') or '').lower() == 'now')
    passed = smart.get('passed') if isinstance(smart.get('passed'), bool) else None
    if status & SMART_FAILED:
        passed = False
    return DriveHealth(
        str(device.get('name') or ''), str(report.get('model_name') or '').strip(),
        str(report.get('serial_number') or '').strip(), kind, source='smartctl',
        temperature=_number(nvme.get('temperature')) if temperature is None else temperature,
        power_on_hours=_number(nvme.get('power_on_hours')) if hours is None else hours,
        percentage_used=used, available_spare=_number(nvme.get('available_spare')),
        spare_threshold=_number(nvme.get('available_spare_threshold')),
        critical_warning=_number(nvme.get('critical_warning')), media_errors=_number(nvme.get('media_errors')),
        unsafe_shutdowns=_number(nvme.get('unsafe_shutdowns')), reallocated=raw(REALLOCATED), pending=raw(PENDING),
        uncorrectable=raw(UNCORRECTABLE), smart_passed=passed, failing_attributes=failing)


def _run(platform, args, cancel) -> tuple[int, str]:
    lines: list[str] = []
    code = platform.stream_program(args, on_stdout=lines.append, cancel=cancel)
    return code, '\n'.join(lines)


def read_all(platform, program, cancel=None) -> list[DriveHealth | Unavailable]:
    """Every drive smartctl finds, read one after the other (Cancel stops the running smartctl at once)."""
    code, text = _run(platform, [program, '--scan', '--json'], cancel)
    found = []
    for name, kind in parse_scan(text):
        if cancel is not None:
            cancel.check()
        args = [program, '--json', '-a', '-n', 'standby', *(['-d', kind] if kind else []), name]
        code, text = _run(platform, args, cancel)
        found.append(parse_report(text, code))
    return found
