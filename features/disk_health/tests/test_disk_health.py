"""Disk health: reading smartctl's JSON, joining it with the system's reading, the thresholds, the history and both
languages. Fakes only: saved-style smartctl answers (disk_samples.py) and a made-up platform."""
from __future__ import annotations

from dataclasses import replace

import pytest

from core.history import DiskHealthRow, History
from core.platform import (DRIVE_HDD, DRIVE_NO_DETAILS, DRIVE_NVME, DRIVE_SSD, NEEDS_ADMIN, NEEDS_SMARTCTL,
                           NOT_SUPPORTED, OS_FAILING, OS_HEALTHY, OS_UNKNOWN, OS_WARNING, DriveHealth, Unavailable)
from core.platform.common import BasePlatform
from core.verdict import Status
from features.disk_health import logic, smartctl, texts
from features.disk_health.tests import disk_samples as samples

NOW = 1_797_000_000                 # a fixed "now" (December 2026)
DAY = 86400


# ----- a made-up computer -----

class Computer(BasePlatform):
    """Answers drive_health with ``drives``; smartctl (when ``smart`` is given) answers from saved JSON."""

    def __init__(self, drives, smart=None, **kwargs):
        super().__init__(**kwargs)
        self.drives = drives
        self.smart = smart              # {device name: json text}; None = smartctl not on this computer
        self.ran = []

    def drive_health(self):
        return self.drives

    def program_path(self, name):
        return '/opt/homebrew/bin/smartctl' if name == 'smartctl' and self.smart is not None else None

    def stream_program(self, args, *, on_stdout=None, on_stderr=None, cancel=None):
        self.ran.append([str(a) for a in args])
        text = samples.SCAN if '--scan' in args else self.smart.get(args[-1], '')
        for line in text.splitlines() or ['']:
            on_stdout(line)
        return 0


NVME = DriveHealth('PhysicalDrive0', 'Example NVMe 1TB', '0000_1111_2222_3333.', DRIVE_NVME, volumes=('C:',),
                   os_status=OS_HEALTHY, temperature=53.0, temperature_warning=83.0, temperature_critical=85.0,
                   power_on_hours=7901, percentage_used=9, available_spare=100, spare_threshold=10, critical_warning=0,
                   media_errors=0, unsafe_shutdowns=113)
SATA_FLAG_ONLY = DriveHealth('PhysicalDrive1', 'Sample HDD 4000', 'WD-FAKE1234', DRIVE_HDD, volumes=('D:',),
                             os_status=OS_HEALTHY, missing=Unavailable(NEEDS_ADMIN))
MAC_FLAG_ONLY = DriveHealth('disk0', 'Example NVMe 1TB', '0000111122223333', DRIVE_NVME, os_status=OS_HEALTHY,
                            missing=Unavailable(NEEDS_SMARTCTL))


def history(tmp_path, clock=NOW):
    return History(tmp_path / 'history.db', clock=lambda: clock)


# ----- smartctl's JSON -----

def test_smartctl_scan_lists_device_names_and_types():
    assert smartctl.parse_scan(samples.SCAN) == [('/dev/disk0', 'nvme'), ('/dev/disk2', 'sat')]
    assert smartctl.parse_scan('nonsense') == []


def test_a_healthy_nvme_from_smartctl():
    drive = smartctl.parse_report(samples.HEALTHY_NVME)
    assert drive == DriveHealth('/dev/disk0', 'Example NVMe 1TB', '0000111122223333', DRIVE_NVME, source='smartctl',
                                temperature=41, power_on_hours=1200, percentage_used=3, available_spare=100,
                                spare_threshold=10, critical_warning=0, media_errors=0, unsafe_shutdowns=12,
                                smart_passed=True)
    assert logic.judge(drive) == []


def test_a_sata_ssd_with_reallocated_sectors_from_smartctl():
    drive = smartctl.parse_report(samples.SATA_REALLOCATED)
    assert (drive.kind, drive.reallocated, drive.pending, drive.uncorrectable, drive.percentage_used) == \
        (DRIVE_SSD, 14, 0, 0, 12)
    assert drive.power_on_hours == 21000 and drive.temperature == 34 and drive.failing_attributes == ()


def test_a_failing_hard_drive_from_smartctl():
    drive = smartctl.parse_report(samples.FAILING_HDD)
    assert drive.kind == DRIVE_HDD and drive.smart_passed is False
    assert drive.failing_attributes == ('Reallocated_Sector_Ct',) and drive.pending == 8


@pytest.mark.parametrize('text, reason', [
    (samples.REFUSED, NEEDS_ADMIN), (samples.ASLEEP, smartctl.ASLEEP), (samples.USB_NOTHING, DRIVE_NO_DETAILS),
    ('not json', DRIVE_NO_DETAILS), ('[]', DRIVE_NO_DETAILS)])
def test_a_refused_or_empty_smartctl_read_is_limited_never_a_crash(text, reason):
    assert smartctl.parse_report(text) == Unavailable(reason)


def test_smartctl_reads_each_drive_without_waking_it():
    system = Computer([], smart={'/dev/disk0': samples.HEALTHY_NVME, '/dev/disk2': samples.SATA_REALLOCATED})
    found = smartctl.read_all(system, '/opt/homebrew/bin/smartctl')
    assert [d.model for d in found] == ['Example NVMe 1TB', 'Sample SATA SSD 500GB']
    assert system.ran[0][1:] == ['--scan', '--json']
    assert system.ran[1][1:] == ['--json', '-a', '-n', 'standby', '-d', 'nvme', '/dev/disk0']


# ----- joining the two readings -----

def test_smartctls_numbers_join_the_systems_drive_with_the_same_serial():
    joined = logic.merge([MAC_FLAG_ONLY], [smartctl.parse_report(samples.HEALTHY_NVME)])
    assert len(joined) == 1
    drive = joined[0]
    assert drive.id == 'disk0' and drive.os_status == OS_HEALTHY and drive.source == 'smartctl'
    assert drive.missing is None and drive.percentage_used == 3


def test_windows_serial_punctuation_does_not_stop_the_match():
    windows_style = DriveHealth('PhysicalDrive0', 'Other name', '0000_1111_2222_3333.', DRIVE_NVME,
                                missing=Unavailable(NEEDS_ADMIN))
    joined = logic.merge([windows_style], [smartctl.parse_report(samples.HEALTHY_NVME)])
    assert len(joined) == 1 and joined[0].source == 'smartctl'


def test_refused_smartctl_reads_keep_the_systems_reading():
    assert logic.merge([SATA_FLAG_ONLY], [Unavailable(NEEDS_ADMIN)]) == [SATA_FLAG_ONLY]


def test_a_drive_only_smartctl_sees_is_added():
    joined = logic.merge([NVME], [smartctl.parse_report(samples.SATA_REALLOCATED)])
    assert [d.model for d in joined] == ['Example NVMe 1TB', 'Sample SATA SSD 500GB']


# ----- the thresholds -----

def statuses(drive, previous=None):
    return [v.status for v in logic.judge(drive, previous)]


def test_a_healthy_windows_nvme_is_good():
    assert logic.judge(NVME) == []
    assert logic.verdict_for(NVME, []) == logic.Verdict(Status.GOOD, 'Drive C: looks healthy.')


def test_reallocated_sectors_are_a_warning_with_the_plain_reason():
    drive = DriveHealth('x', 'Sample SATA SSD', 's', DRIVE_SSD, volumes=('C:',), reallocated=14, pending=0)
    found = logic.judge(drive)
    assert [v.text for v in found] == ['Drive C: has 14 reallocated sectors: back it up now.']
    assert found[0].status == Status.WARNING


def test_growing_bad_sectors_since_the_last_check_are_critical():
    before = DiskHealthRow(NOW - 7 * DAY, 'k', DRIVE_SSD, 'warning', OS_HEALTHY, 'smartctl', reallocated=14)
    drive = DriveHealth('x', 'Sample SATA SSD', 's', DRIVE_SSD, volumes=('C:',), reallocated=20)
    found = logic.judge(drive, before)
    assert found[0].status == Status.CRITICAL and 'from 14 to 20' in found[0].text


@pytest.mark.parametrize('values, expected', [
    ({'percentage_used': 89}, []),
    ({'percentage_used': 90}, [Status.WARNING]),
    ({'percentage_used': 100}, [Status.CRITICAL]),
    ({'available_spare': 9, 'spare_threshold': 10}, [Status.CRITICAL]),
    ({'available_spare': 10, 'spare_threshold': 10}, []),
    ({'critical_warning': 1}, [Status.CRITICAL]),          # the drive's own "spare too low" bit
    ({'critical_warning': 4}, [Status.CRITICAL]),          # reliability degraded
    ({'critical_warning': 8}, [Status.CRITICAL]),          # read-only
    ({'critical_warning': 2}, [Status.WARNING]),           # it has been too hot
    ({'critical_warning': 16}, [Status.WARNING]),          # power-loss protection failed
    ({'media_errors': 3}, [Status.WARNING]),
    ({'pending': 1}, [Status.WARNING]),
    ({'uncorrectable': 2}, [Status.WARNING]),
    ({'os_status': OS_WARNING}, [Status.WARNING]),
    ({'os_status': OS_FAILING}, [Status.CRITICAL]),
    ({'smart_passed': False}, [Status.CRITICAL]),
    ({'temperature': 69.0}, []),
    ({'temperature': 70.0}, [Status.WARNING]),             # NVMe without its own limits: 70 / 80 °C
    ({'temperature': 80.0}, [Status.CRITICAL]),
    ({'temperature': 75.0, 'temperature_warning': 83.0, 'temperature_critical': 85.0}, []),   # its own limits win
    ({'temperature': 84.0, 'temperature_warning': 83.0, 'temperature_critical': 85.0}, [Status.WARNING]),
    ({'temperature': 75.0, 'temperature_warning': 0.0, 'temperature_critical': 300.0}, [Status.WARNING]),  # nonsense
    ({'temperature': 75.0, 'critical_warning': 2}, [Status.WARNING]),     # hot now: said once
])
def test_nvme_thresholds(values, expected):
    assert statuses(DriveHealth('x', 'M', 's', DRIVE_NVME, **values)) == expected


@pytest.mark.parametrize('kind, warm, hot', [(DRIVE_SSD, 60, 70), (DRIVE_HDD, 50, 60)])
def test_temperature_limits_per_kind_of_drive(kind, warm, hot):
    assert statuses(DriveHealth('x', 'M', 's', kind, temperature=warm - 1)) == []
    assert statuses(DriveHealth('x', 'M', 's', kind, temperature=warm)) == [Status.WARNING]
    assert statuses(DriveHealth('x', 'M', 's', kind, temperature=hot)) == [Status.CRITICAL]


def test_worn_nvme_from_smartctl_is_a_warning():
    found = logic.judge(smartctl.parse_report(samples.WORN_NVME))
    assert [v.status for v in found] == [Status.WARNING] and '93 %' in found[0].text


def test_only_the_systems_flag_is_limited_with_the_reason():
    verdict = logic.verdict_for(SATA_FLAG_ONLY, [])
    assert verdict.status == Status.LIMITED
    assert verdict.text.startswith('The system says Drive D: is healthy.') and 'administrator' in verdict.text
    unknown = DriveHealth('disk4', 'Portable', '', DRIVE_HDD, os_status=OS_UNKNOWN,
                          missing=Unavailable(DRIVE_NO_DETAILS))
    assert logic.verdict_for(unknown, []).text == 'Portable: ' + texts.REASONS['drive_no_details']


def test_a_failing_flag_is_not_hidden_by_missing_numbers():
    drive = DriveHealth('d', 'M', 's', DRIVE_HDD, os_status=OS_FAILING, missing=Unavailable(NEEDS_ADMIN))
    assert logic.verdict_for(drive, logic.judge(drive)).status == Status.CRITICAL


def test_numbers_line():
    assert logic.numbers(NVME) == ('53 °C · on for 7,901 hours · 9 % of expected lifespan used · 100 % spare left · '
                                   '0 data errors · 113 unsafe shutdowns · read by the system')


def test_the_drive_key_never_holds_the_serial():
    key = logic.drive_key(NVME)
    assert key.startswith('Example NVMe 1TB · ') and len(key.split(' · ')[1]) == 8
    assert '1111' not in key and logic.drive_key(NVME) == key
    assert logic.drive_key(DriveHealth('disk3', '', '', DRIVE_HDD)) == 'Hard drive · disk3'


# ----- the whole check and the history -----

def test_a_check_judges_saves_and_counts(tmp_path):
    saved = history(tmp_path)
    snap = logic.read(Computer([NVME, SATA_FLAG_ONLY]), saved, now=NOW)
    assert snap.verdict.status == Status.GOOD
    assert snap.verdict.text == 'No problem found, but 1 drive could only be checked in part.'
    assert [d.verdict.status for d in snap.drives] == [Status.GOOD, Status.LIMITED]
    rows = saved.disk_health(until=NOW)
    assert [(r.drive, r.status, r.source) for r in rows] == [
        (logic.drive_key(NVME), 'good', 'os'), (logic.drive_key(SATA_FLAG_ONLY), 'limited', 'os')]
    assert rows[0].percentage_used == 9 and rows[0].temperature == 53.0 and rows[1].reallocated is None
    assert snap.drives[0].saved.startswith('1 check saved since ') and not snap.not_saved


def test_growth_is_found_against_the_saved_history(tmp_path):
    saved = history(tmp_path)
    sick = DriveHealth('x', 'Sample SATA SSD', 'SATA0042', DRIVE_SSD, volumes=('C:',), reallocated=14)
    logic.read(Computer([sick]), saved, now=NOW - DAY)
    snap = logic.read(Computer([DriveHealth(**{**sick.__dict__, 'reallocated': 20})]), saved, now=NOW)
    assert snap.verdict.status == Status.CRITICAL and 'went up from 14 to 20' in snap.verdict.text
    assert snap.drives[0].saved.startswith('2 checks saved')


def test_old_checks_are_pruned(tmp_path):
    saved = history(tmp_path)
    logic.read(Computer([NVME]), saved, now=NOW - 400 * DAY)
    logic.read(Computer([NVME]), saved, now=NOW, keep_days=365)
    assert [r.time for r in saved.disk_health(until=NOW)] == [NOW]


def test_the_history_table_is_only_added(tmp_path):
    saved = history(tmp_path)
    saved.add_disk_health([DiskHealthRow(NOW, 'k', DRIVE_HDD, 'good', OS_HEALTHY, 'os', 30.0)])
    assert saved.disk_health(drive='k')[0].temperature == 30.0 and saved.disk_health(drive='other') == []
    assert saved.prune(365) == 0 and saved.speedtests() == []            # the older tables work as before
    assert saved.prune(0) == 0                                           # "now" is not older than now


def test_a_broken_history_never_hides_the_result(tmp_path):
    blocked = tmp_path / 'blocked'
    blocked.mkdir()
    saved = History(blocked, clock=lambda: NOW)                          # a folder, not a file: SQLite refuses it
    snap = logic.read(Computer([NVME]), saved, now=NOW)
    assert snap.verdict.status == Status.GOOD and snap.not_saved.startswith('This check was not saved')


def test_smartctl_joins_the_check_when_it_is_on_this_computer(tmp_path):
    system = Computer([MAC_FLAG_ONLY], smart={'/dev/disk0': samples.HEALTHY_NVME,
                                              '/dev/disk2': samples.SATA_REALLOCATED})
    snap = logic.read(system, history(tmp_path), now=NOW)
    assert [d.verdict.status for d in snap.drives] == [Status.GOOD, Status.WARNING]
    assert snap.verdict.status == Status.WARNING
    assert snap.verdict.text == 'Sample SATA SSD 500GB has 14 reallocated sectors: back it up now.'
    assert 'read by smartctl' in snap.drives[0].numbers


def test_no_drives_is_limited(tmp_path):
    snap = logic.read(Computer(Unavailable(NOT_SUPPORTED)), history(tmp_path), now=NOW)
    assert snap.verdict.status == Status.LIMITED and snap.drives == ()
    assert snap.verdict.text == texts.REASONS['not_supported']


def test_several_problems_name_the_worst_and_count_the_rest(tmp_path):
    bad = DriveHealth('x', 'M', 's', DRIVE_SSD, volumes=('E:',), reallocated=3, pending=2, os_status=OS_FAILING)
    snap = logic.read(Computer([bad]), history(tmp_path), now=NOW)
    assert snap.verdict.status == Status.CRITICAL
    assert snap.verdict.text.startswith('The system says Drive E: is failing') and '2 more things' in snap.verdict.text


# ----- both languages -----

def test_every_finding_reads_in_both_languages(in_language, tmp_path):
    drives = [NVME, SATA_FLAG_ONLY,
              DriveHealth('y', 'Sample SATA SSD', 'q', DRIVE_SSD, volumes=('F:',), reallocated=1, pending=2,
                          uncorrectable=3, media_errors=1234, temperature=71.0, percentage_used=95, critical_warning=31,
                          available_spare=5, spare_threshold=10, smart_passed=False, os_status=OS_FAILING,
                          failing_attributes=('Reallocated_Sector_Ct',), external=True)]
    snap = logic.read(Computer(drives), history(tmp_path), now=NOW)
    texts_seen = [snap.verdict.text] + [f.text for d in snap.drives for f in d.findings] + \
        [d.numbers for d in snap.drives] + [d.description for d in snap.drives]
    assert all(text and '{' not in text for text in texts_seen)
    if in_language == 'es-MX':
        assert snap.drives[0].verdict.text == 'Unidad C: está en buen estado.'
        assert '1,234 errores de datos' in ' '.join(texts_seen)
    else:
        assert 'has had 1,234 data errors' in ' '.join(texts_seen)


def test_a_mac_that_gives_no_health_details_is_limited_and_never_failing(in_language):
    from core.platform import OS_NO_DETAILS, OS_UNKNOWN
    drive = DriveHealth('disk0', 'APPLE SSD EXAMPLE', 'S0', DRIVE_NVME, os_status=OS_UNKNOWN,
                        missing=Unavailable(OS_NO_DETAILS))
    assert logic.judge(drive) == []
    verdict = logic.verdict_for(drive, [])
    assert verdict.status == Status.LIMITED
    assert texts.REASONS[OS_NO_DETAILS] in verdict.text and '{' not in verdict.text


# ----- the report rows (checks) of the page -----

def rows_of(drive, previous=None):
    return {check.key: check for check in logic.checks(drive, logic.tagged_findings(drive, previous))}


def test_a_healthy_nvme_has_a_row_per_reading_with_scales_from_the_thresholds(in_language):
    rows = rows_of(NVME)
    assert list(rows) == ['own', 'temperature', 'used', 'spare', 'errors']
    assert all(check.status == Status.GOOD and not check.reasons for check in rows.values())
    temperature = rows['temperature'].scale
    assert (temperature.low, temperature.high, temperature.band_low, temperature.band_high) == (0, 85.0, 0, 83.0)
    assert temperature.value == 53.0 and temperature.value_text == '53 °C'
    used = rows['used'].scale
    assert (used.high, used.band_high, used.value) == (100, logic.USED_WARNING, 9)
    spare = rows['spare'].scale
    assert (spare.band_low, spare.band_high) == (10, 100)            # higher is better: the band touches the top
    assert rows['sectors' if 'sectors' in rows else 'errors'].scale is None    # a count has no honest scale
    assert rows['own'].result == texts.OWN_RESULTS['good']


def test_each_finding_lands_on_its_own_row():
    drive = replace(NVME, temperature=84.0, percentage_used=95, media_errors=3)
    rows = rows_of(drive)
    assert rows['temperature'].status == Status.WARNING and 'runs hot' in rows['temperature'].reasons[0]
    assert rows['used'].status == Status.WARNING and rows['errors'].status == Status.WARNING
    assert rows['own'].status == Status.GOOD and not rows['own'].reasons
    sata = DriveHealth('PhysicalDrive3', 'Sample SATA SSD', 'S9', DRIVE_SSD, volumes=('E:',), reallocated=14,
                       pending=2)
    sectors = rows_of(sata)['sectors']
    assert sectors.result == '16' and sectors.status == Status.WARNING and len(sectors.reasons) == 2


def test_a_flag_only_drive_is_one_limited_row_with_the_reason_for_the_note(in_language):
    rows = rows_of(SATA_FLAG_ONLY)
    assert list(rows) == ['own'] and rows['own'].status == Status.LIMITED
    assert rows['own'].result == texts.OWN_RESULTS['flag_ok']
    assert logic.limited_reason(SATA_FLAG_ONLY) == texts.REASONS[NEEDS_ADMIN] and logic.limited_reason(NVME) == ''


def test_a_finding_without_its_own_row_goes_on_the_first_row():
    drive = DriveHealth('PhysicalDrive4', 'Example NVMe', 'X1', DRIVE_NVME, critical_warning=logic.CW_SPARE,
                        os_status=OS_FAILING)
    own = rows_of(drive)['own']
    assert own.status == Status.CRITICAL and len(own.reasons) == 2       # failing flag + low spare (no spare number)


def test_the_page_facts_are_the_numbers_that_are_not_judged():
    assert logic.facts(NVME) == 'on for 7,901 hours · 113 unsafe shutdowns · read by the system'


def test_a_flag_only_drive_keeps_the_headline_short_and_the_reason_for_its_note(in_language):
    page, reports = logic.judge_all([MAC_FLAG_ONLY], now=1_800_000_000)
    assert page.status == Status.LIMITED
    assert page.text == texts.LIMITED_HEALTHY_SHORT.format(drive=reports[0].name)
    assert reports[0].limited == texts.REASONS[NEEDS_SMARTCTL]
