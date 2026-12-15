"""Disk health's platform readers (M8) with made-up OS answers: Windows' drive questions (built bytes like the real
answers, a fake StorageApi, a saved-style MSFT_PhysicalDisk JSON) and the Mac's diskutil / system_profiler answers.
Models and serial numbers are made up."""
from __future__ import annotations

import json
import plistlib
import struct

import pytest

from core import paths, programs
from core.platform import (DRIVE_HDD, DRIVE_NO_DETAILS, DRIVE_NVME, DRIVE_SSD, NEEDS_ADMIN, NEEDS_SMARTCTL,
                           NOT_SUPPORTED, OS_FAILING, OS_HEALTHY, OS_NO_DETAILS, OS_UNKNOWN, OS_WARNING, DriveHealth, Unavailable,
                           disks_mac, disks_windows as win)
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform
from core.platform.process import Result
from core.platform.windows import WindowsPlatform

from conftest import part


# ----- Windows: building answers the way Windows gives them -----

def descriptor(bus: int, product: str, serial: str, vendor: str = '', removable: bool = False) -> bytes:
    strings = b''
    offsets = []
    for text in (vendor, product, '1.0', serial):
        if text:
            offsets.append(36 + len(strings))
            strings += text.encode('ascii') + b'\0'
        else:
            offsets.append(0)
    head = struct.pack('<IIBBBBIIIIII', 1, 36 + len(strings), 0, 0, int(removable), 1, *offsets, bus, 0)
    return head + strings


def temperature_answer(now: int, warning: int = 83, critical: int = 85) -> bytes:
    head = struct.pack('<IIhhH2x8x', 1, 40, critical, warning, 1)
    return head + struct.pack('<HhhhBBBBI', 0, now, 0, 0, 0, 0, 0, 0, 0)


def nvme_log(warning_bits=0, kelvin=326, spare=100, threshold=10, used=9, hours=7901, unsafe=113, media=0) -> bytes:
    log = bytearray(512)
    log[0] = warning_bits
    struct.pack_into('<H', log, 1, kelvin)
    log[3], log[4], log[5] = spare, threshold, used
    for offset, value in ((128, hours), (144, unsafe), (160, media)):
        log[offset:offset + 16] = value.to_bytes(16, 'little')
    return bytes(log)


def nvme_answer(log: bytes) -> bytes:
    protocol = struct.pack('<10I', 3, 2, 2, 0, 40, len(log), 0, 0, 0, 0)
    return struct.pack('<II', 1, 8 + 40 + len(log)) + protocol + log


class FakeStorage:
    """PhysicalDrive numbers → answers; drive letters → drive numbers."""

    def __init__(self, drives, letters=None):
        self.drives = drives
        self.letters = letters or {}
        self.asked_nvme = []

    def description(self, number):
        return self.drives.get(number, {}).get('description')

    def temperature(self, number):
        return self.drives.get(number, {}).get('temperature')

    def nvme_log(self, number):
        self.asked_nvme.append(number)
        answer = self.drives.get(number, {}).get('nvme')
        return win.nvme_log_from_answer(answer) if answer else None

    def drive_of(self, letter):
        return self.letters.get(letter)


FLAGS = json.dumps([{'DeviceId': '0', 'HealthStatus': 0, 'MediaType': 4, 'BusType': 17},
                    {'DeviceId': '1', 'HealthStatus': 1, 'MediaType': 3, 'BusType': 11},
                    {'DeviceId': '2', 'HealthStatus': 0, 'MediaType': 4, 'BusType': 7}])


def windows(fake_ps, storage, flags=FLAGS, code=0, which=None):
    calls = []

    def run(args, timeout=10):
        calls.append(args)
        return Result(code, flags, '')
    fake_ps.parts = [part('C:\\'), part('D:\\'), part('E:\\', opts='rw,removable')]
    system = WindowsPlatform(ps=fake_ps, runner=run, env={}, which=which or (
        lambda name: r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe' if name == 'powershell' else None))
    system.storage = storage
    return system, calls


THREE = {0: {'description': descriptor(17, 'Example NVMe 1TB', '0000_1111_2222_3333.'),
             'temperature': temperature_answer(53), 'nvme': nvme_answer(nvme_log())},
         1: {'description': descriptor(11, 'HDD 4000', 'WD-FAKE1234', vendor='Sample'),
             'temperature': temperature_answer(38, 0, 0)},
         2: {'description': descriptor(7, 'USB Stick', 'U123', removable=True)},
         3: {'description': descriptor(15, 'Virtual Disk', 'V1')}}


def test_the_device_description_gives_bus_model_and_serial():
    assert win.parse_descriptor(descriptor(17, 'Example NVMe 1TB', '0000_1111.')) == \
        (17, 'Example NVMe 1TB', '0000_1111', False)
    assert win.parse_descriptor(descriptor(11, 'HDD 4000', 'S1', vendor='Sample'))[1] == 'Sample HDD 4000'
    assert win.parse_descriptor(descriptor(7, 'Stick', 'U', removable=True))[3] is True


def test_temperature_answers_read_the_first_sensor_and_the_drives_own_limits():
    assert win.parse_temperature(temperature_answer(53)) == (53.0, 83.0, 85.0)
    assert win.parse_temperature(temperature_answer(38, 0, 0)) == (38.0, None, None)


def test_the_nvme_health_log_is_read_from_its_answer():
    log = win.nvme_log_from_answer(nvme_answer(nvme_log(warning_bits=4, used=93, media=2)))
    health = win.parse_nvme_health(log)
    assert health == {'critical_warning': 4, 'temperature': 53.0, 'available_spare': 100, 'spare_threshold': 10,
                      'percentage_used': 93, 'power_on_hours': 7901, 'unsafe_shutdowns': 113, 'media_errors': 2}
    assert win.nvme_log_from_answer(b'short') is None


def test_the_nvme_question_asks_for_log_page_2():
    question = win.nvme_query()
    assert struct.unpack_from('<II', question) == (50, 0)
    assert struct.unpack_from('<6I', question, 8) == (3, 2, 2, 0, 40, 512)
    assert len(question) == 8 + 40 + 512


@pytest.mark.parametrize('text, expected', [
    (FLAGS, {0: win.Flag(OS_HEALTHY, 4), 1: win.Flag(OS_WARNING, 3), 2: win.Flag(OS_HEALTHY, 4)}),
    ('{"DeviceId":"0","HealthStatus":2,"MediaType":4,"BusType":17}', {0: win.Flag(OS_FAILING, 4)}),
    ('{"DeviceId":"0","HealthStatus":5,"MediaType":0}', {0: win.Flag(OS_UNKNOWN, 0)}),
    ('', {}), ('not json', {}), ('[{"HealthStatus":0}]', {})])
def test_windows_health_flags(text, expected):
    assert win.parse_flags(text) == expected


def test_windows_reads_every_real_drive_without_admin(fake_ps):
    storage = FakeStorage(THREE, {'C:': 0, 'D:': 1})
    system, calls = windows(fake_ps, storage)
    drives = system.drive_health()
    assert [d.id for d in drives] == ['PhysicalDrive0', 'PhysicalDrive1', 'PhysicalDrive2']     # the virtual disk: no
    nvme, hdd, usb = drives
    assert nvme == DriveHealth('PhysicalDrive0', 'Example NVMe 1TB', '0000_1111_2222_3333', DRIVE_NVME,
                               volumes=('C:',), os_status=OS_HEALTHY, temperature=53.0, temperature_warning=83.0,
                               temperature_critical=85.0, power_on_hours=7901, percentage_used=9, available_spare=100,
                               spare_threshold=10, critical_warning=0, media_errors=0, unsafe_shutdowns=113)
    assert hdd.kind == DRIVE_HDD and hdd.os_status == OS_WARNING and hdd.volumes == ('D:',)
    assert hdd.missing == Unavailable(NEEDS_ADMIN) and hdd.temperature == 38.0 and hdd.temperature_warning is None
    assert usb.external and usb.missing == Unavailable(DRIVE_NO_DETAILS) and usb.kind == DRIVE_SSD
    assert storage.asked_nvme == [0]                    # only NVMe drives are asked for the NVMe log
    assert len(calls) == 1 and calls[0][1:4] == ['-NoProfile', '-NonInteractive', '-Command']


def test_windows_without_powershell_still_reads_the_drives(fake_ps):
    system, _ = windows(fake_ps, FakeStorage(THREE), which=lambda name: None)
    system.env = {'SystemRoot': r'Z:\nowhere'}
    drives = system.drive_health()
    assert drives[0].os_status == OS_UNKNOWN and drives[0].percentage_used == 9


def test_windows_with_no_drive_answering_is_not_supported(fake_ps):
    system, calls = windows(fake_ps, FakeStorage({}))
    assert system.drive_health() == Unavailable(NOT_SUPPORTED) and calls == []      # PowerShell not even started


def test_windows_survives_a_storage_api_that_breaks(fake_ps):
    class Broken(FakeStorage):
        def description(self, number):
            raise OSError('gone')
    system, _ = windows(fake_ps, Broken({}))
    assert system.drive_health() == Unavailable(NOT_SUPPORTED)


# ----- Mac -----

def plist(value) -> str:
    return plistlib.dumps(value).decode('utf-8')


MAC_LIST = plist({'WholeDisks': ['disk0', 'disk4'], 'AllDisks': ['disk0', 'disk0s1', 'disk4']})
MAC_INFO = {
    'disk0': plist({'DeviceIdentifier': 'disk0', 'MediaName': 'APPLE SSD EXAMPLE', 'SMARTStatus': 'Verified',
                    'SolidState': True, 'Internal': True, 'BusProtocol': 'Apple Fabric',
                    'VirtualOrPhysical': 'Physical'}),
    'disk4': plist({'DeviceIdentifier': 'disk4', 'MediaName': 'Portable Drive', 'SMARTStatus': 'Not Supported',
                    'SolidState': False, 'Internal': False, 'BusProtocol': 'USB', 'VirtualOrPhysical': 'Physical'}),
}
MAC_PROFILER = json.dumps({
    'SPNVMeDataType': [{'_name': 'Apple SSD Controller', '_items': [
        {'_name': 'APPLE SSD EXAMPLE', 'bsd_name': 'disk0', 'device_serial': 'FAKESERIAL0', 'smart_status': 'Verified'}
    ]}],
    'SPSerialATADataType': []})


def mac(fake_ps, info=MAC_INFO, listing=MAC_LIST, code=0):
    calls = []

    def run(args, timeout=10):
        calls.append([str(a) for a in args])
        if 'list' in args:
            return Result(code, listing, '')
        if 'info' in args:
            return Result(code, info.get(args[-1], ''), '')
        return Result(code, MAC_PROFILER, '')
    system = MacPlatform(ps=fake_ps, runner=run, which=lambda name: f'/usr/sbin/{name}')
    return system, calls


def test_mac_reads_the_systems_smart_flag_per_physical_drive(fake_ps):
    system, calls = mac(fake_ps)
    internal, usb = system.drive_health()
    assert internal == DriveHealth('disk0', 'APPLE SSD EXAMPLE', 'FAKESERIAL0', DRIVE_NVME, os_status=OS_HEALTHY,
                                   missing=Unavailable(NEEDS_SMARTCTL))
    assert usb.kind == DRIVE_HDD and usb.external and usb.os_status == OS_UNKNOWN
    assert usb.missing == Unavailable(OS_NO_DETAILS)
    assert calls[0][1:] == ['list', '-plist', 'physical']
    assert ['-json', 'SPNVMeDataType', 'SPSerialATADataType'] == calls[1][1:]


def test_a_failing_mac_drive(fake_ps):
    failing = dict(MAC_INFO, disk0=MAC_INFO['disk0'].replace('Verified', 'Failing'))
    system, _ = mac(fake_ps, info=failing)
    assert system.drive_health()[0].os_status == OS_FAILING


@pytest.mark.parametrize('listing, code', [('', 0), ('garbage', 0), (MAC_LIST, 1)])
def test_mac_without_an_answer_is_not_supported(fake_ps, listing, code):
    system, _ = mac(fake_ps, listing=listing, code=code)
    assert system.drive_health() == Unavailable(NOT_SUPPORTED)


def test_mac_serials_are_found_however_deep_they_are():
    nested = json.dumps({'SPSerialATADataType': [{'_items': [{'_items': [
        {'bsd_name': 'disk2', 'device_serial': ' S2 '}]}]}]})
    assert disks_mac.parse_serials(nested) == {'disk2': 'S2'}
    assert disks_mac.parse_serials('nope') == {}


def test_other_systems_do_not_read_drive_health(fake_ps):
    assert BasePlatform(ps=fake_ps).drive_health() == Unavailable(NOT_SUPPORTED)


# ----- smartctl as a helper program -----

def test_smartctl_is_listed_on_the_mac_only_and_never_installed(fake_ps):
    mac_states = programs.check(MacPlatform(ps=fake_ps, which=lambda name: None))
    smart = [s for s in mac_states if s.program.id == 'smartctl']
    assert len(smart) == 1 and not smart[0].found and not smart[0].installable_here
    assert smart[0].purpose and 'brew install smartmontools' in smart[0].where_from
    assert 'smartctl' not in [s.program.id for s in programs.to_install(MacPlatform(ps=fake_ps, which=lambda n: None))]
    assert 'smartctl' not in [p.id for p in programs.for_this_computer(WindowsPlatform(ps=fake_ps, env={}))]


def test_homebrews_smartctl_is_found_on_a_mac(fake_ps, monkeypatch):
    from pathlib import Path
    found = Path('/opt/homebrew/bin/smartctl')
    monkeypatch.setattr(Path, 'is_file', lambda self: self == found)
    system = MacPlatform(ps=fake_ps, which=lambda name: None)
    assert system.program_path('smartctl') == found
    assert paths.programs_dir()                         # the app's own folder is looked at first (empty here)


# ----- Mac: a cut-off or odd answer never crashes; "Not Supported" is neutral, never "failing" -----

CUT_OFF = plist({'DeviceIdentifier': 'disk0', 'MediaName': 'APPLE SSD EXAMPLE'})[:70]         # ends mid-tag


@pytest.mark.parametrize('text', [CUT_OFF, '<?xml version="1.0"?><plist><dict><key>', '', 'x' * 10, '\x00\x01'])
def test_a_cut_off_diskutil_answer_is_unreadable_not_a_crash(text):
    assert disks_mac.parse_whole_disks(text) == [] and disks_mac.parse_disk_info(text) == {}


def test_a_mac_whose_disk_list_is_cut_off_is_not_supported(fake_ps):
    system, _ = mac(fake_ps, listing=CUT_OFF)
    assert system.drive_health() == Unavailable(NOT_SUPPORTED)


def test_a_mac_drive_whose_info_is_cut_off_is_left_out(fake_ps):
    info = dict(MAC_INFO, disk0=CUT_OFF)
    system, _ = mac(fake_ps, info=info)
    assert [d.id for d in system.drive_health()] == ['disk4']


@pytest.mark.parametrize('flag', ['Not Supported', 'Not supported', 'not supported', '', None])
def test_apple_silicon_without_a_smart_flag_gives_no_details_and_is_not_failing(fake_ps, flag):
    value = {'DeviceIdentifier': 'disk0', 'MediaName': 'APPLE SSD EXAMPLE', 'SolidState': True, 'Internal': True,
             'BusProtocol': 'Apple Fabric', 'VirtualOrPhysical': 'Physical'}
    if flag is not None:
        value['SMARTStatus'] = flag
    system, _ = mac(fake_ps, info={'disk0': plist(value)}, listing=plist({'WholeDisks': ['disk0']}))
    drive = system.drive_health()[0]
    assert drive.os_status == OS_UNKNOWN and drive.missing == Unavailable(OS_NO_DETAILS)
