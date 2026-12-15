"""Saved-style smartctl 7.5 ``--json`` answers (shapes as smartctl prints them; models and serials made up)."""
import json


def _report(exit_status=0, messages=(), **body):
    head = {'json_format_version': [1, 0],
            'smartctl': {'version': [7, 5], 'exit_status': exit_status,
                         **({'messages': [{'string': m, 'severity': 'error'} for m in messages]} if messages else {})}}
    return json.dumps({**head, **body})


SCAN = json.dumps({'json_format_version': [1, 0], 'smartctl': {'version': [7, 5], 'exit_status': 0},
                   'devices': [{'name': '/dev/disk0', 'info_name': '/dev/disk0', 'type': 'nvme', 'protocol': 'NVMe'},
                               {'name': '/dev/disk2', 'info_name': '/dev/disk2 [SAT]', 'type': 'sat',
                                'protocol': 'ATA'}]})

HEALTHY_NVME = _report(
    device={'name': '/dev/disk0', 'info_name': '/dev/disk0', 'type': 'nvme', 'protocol': 'NVMe'},
    model_name='Example NVMe 1TB', serial_number='0000111122223333', smart_status={'passed': True},
    nvme_smart_health_information_log={'critical_warning': 0, 'temperature': 41, 'available_spare': 100,
                                       'available_spare_threshold': 10, 'percentage_used': 3, 'power_on_hours': 1200,
                                       'unsafe_shutdowns': 12, 'media_errors': 0},
    temperature={'current': 41}, power_on_time={'hours': 1200})

WORN_NVME = _report(
    device={'name': '/dev/disk0', 'type': 'nvme', 'protocol': 'NVMe'},
    model_name='Example NVMe 512GB', serial_number='WORN0001', smart_status={'passed': True},
    nvme_smart_health_information_log={'critical_warning': 0, 'temperature': 45, 'available_spare': 30,
                                       'available_spare_threshold': 10, 'percentage_used': 93, 'power_on_hours': 31000,
                                       'unsafe_shutdowns': 40, 'media_errors': 0},
    temperature={'current': 45}, power_on_time={'hours': 31000})

SATA_REALLOCATED = _report(
    exit_status=0,
    device={'name': '/dev/disk2', 'info_name': '/dev/disk2 [SAT]', 'type': 'sat', 'protocol': 'ATA'},
    model_name='Sample SATA SSD 500GB', serial_number='SATA0042', rotation_rate=0, smart_status={'passed': True},
    ata_smart_attributes={'revision': 16, 'table': [
        {'id': 5, 'name': 'Reallocated_Sector_Ct', 'value': 99, 'worst': 99, 'thresh': 10, 'when_failed': '',
         'raw': {'value': 14, 'string': '14'}},
        {'id': 9, 'name': 'Power_On_Hours', 'value': 95, 'worst': 95, 'thresh': 0, 'when_failed': '',
         'raw': {'value': 21000, 'string': '21000'}},
        {'id': 197, 'name': 'Current_Pending_Sector', 'value': 100, 'worst': 100, 'thresh': 0, 'when_failed': '',
         'raw': {'value': 0, 'string': '0'}},
        {'id': 198, 'name': 'Offline_Uncorrectable', 'value': 100, 'worst': 100, 'thresh': 0, 'when_failed': '',
         'raw': {'value': 0, 'string': '0'}}]},
    temperature={'current': 34}, power_on_time={'hours': 21000}, endurance_used={'current_percent': 12})

FAILING_HDD = _report(
    exit_status=8 | 16,
    device={'name': '/dev/sdb', 'type': 'sat', 'protocol': 'ATA'},
    model_name='Sample HDD 2TB', serial_number='HDD0007', rotation_rate=7200, smart_status={'passed': False},
    ata_smart_attributes={'table': [
        {'id': 5, 'name': 'Reallocated_Sector_Ct', 'value': 5, 'worst': 5, 'thresh': 36, 'when_failed': 'now',
         'raw': {'value': 3100}},
        {'id': 197, 'name': 'Current_Pending_Sector', 'value': 100, 'thresh': 0, 'when_failed': '', 'raw': {'value': 8}}]},
    temperature={'current': 39})

# Windows without admin rights: smartctl may not open a SATA drive.
REFUSED = _report(exit_status=2, messages=['Read Device Identity failed: Function requires admin rights',
                                           'A mandatory SMART command failed: exiting.'],
                  device={'name': '/dev/sda', 'type': 'ata', 'protocol': 'ATA'})
ASLEEP = _report(exit_status=2, messages=['Device is in STANDBY mode, exit(2)'],
                 device={'name': '/dev/sdb', 'type': 'sat', 'protocol': 'ATA'})
USB_NOTHING = _report(exit_status=1, messages=['/dev/disk5: Unknown USB bridge [0x0000:0x0000]'])
