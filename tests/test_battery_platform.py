"""M8 Battery, the platform layer: psutil's charge (a fake psutil, including "no battery"), the Windows battery driver
(a fake BatteryApi with made-up numbers; one test asks the real driver, skipped elsewhere) and the Mac's ``ioreg`` plist
and ``system_profiler`` JSON (saved-style samples with made-up numbers, no serial numbers)."""
from __future__ import annotations

import json
import plistlib
import sys
import types
from pathlib import Path

import pytest

from core.platform import (BATTERY_NORMAL, BATTERY_SERVICE, BATTERY_UNKNOWN, BATTERY_WORN, NEEDS_ADMIN, NO_BATTERY,
                           NOT_SUPPORTED, BatteryInfo, Unavailable, battery_mac, battery_windows, process)
from core.platform.battery_windows import CAPACITY_RELATIVE, CHARGING, POWER_ON_LINE, SYSTEM_BATTERY, BatteryReading
from core.platform.common import BasePlatform
from core.platform.mac import MacPlatform
from core.platform.windows import WindowsPlatform


def on_battery(fake_ps, percent=76, secsleft=8100, plugged=False):
    fake_ps.sensors_battery = lambda: types.SimpleNamespace(percent=percent, secsleft=secsleft, power_plugged=plugged)
    return fake_ps


def no_battery(fake_ps):
    fake_ps.sensors_battery = lambda: None
    return fake_ps


# ----- psutil (every system) -----

def test_psutil_without_a_battery_says_no_battery(fake_ps):
    assert BasePlatform(ps=no_battery(fake_ps)).battery() == Unavailable(NO_BATTERY)


def test_psutil_battery_gives_charge_charger_and_time_left(fake_ps):
    info = BasePlatform(ps=on_battery(fake_ps)).battery()
    assert (info.percent, info.plugged, info.seconds_left) == (76.0, False, 8100)
    assert info.design_capacity is None and info.details == Unavailable(NOT_SUPPORTED)


@pytest.mark.parametrize('secsleft', [-1, -2, 0, 10**9])       # psutil's "unknown" and "unlimited", nonsense
def test_psutil_time_left_without_an_estimate_is_none(fake_ps, secsleft):
    assert BasePlatform(ps=on_battery(fake_ps, secsleft=secsleft, plugged=True)).battery().seconds_left is None


def test_psutil_that_cannot_read_batteries_is_not_supported(fake_ps):
    assert BasePlatform(ps=fake_ps).battery() == Unavailable(NOT_SUPPORTED)          # no sensors_battery at all

    def broken():
        raise OSError('no power information')
    fake_ps.sensors_battery = broken
    assert BasePlatform(ps=fake_ps).battery() == Unavailable(NOT_SUPPORTED)


# ----- Windows: the battery driver -----

class FakeBatteryApi:
    def __init__(self, readings=(), error=None):
        self.readings, self.error = list(readings), error

    def read(self):
        if self.error:
            raise self.error
        return self.readings


HEALTHY = BatteryReading(SYSTEM_BATTERY, 50000, 46000, 312, POWER_ON_LINE | CHARGING)
WORN = BatteryReading(SYSTEM_BATTERY, 50000, 34000, 801, 0)
UPS = BatteryReading(0, 90000, 90000, 0, POWER_ON_LINE)


def windows(fake_ps, api):
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={})
    system.battery_api = api
    return system


def test_windows_healthy_battery(fake_ps):
    info = windows(on_battery(fake_ps, plugged=True, secsleft=-2), FakeBatteryApi([HEALTHY])).battery()
    assert (info.design_capacity, info.full_capacity, info.unit, info.cycles) == (50000, 46000, 'mWh', 312)
    assert info.plugged and info.charging and info.percent == 76.0 and info.details is None


def test_windows_without_a_battery(fake_ps):
    assert windows(no_battery(fake_ps), FakeBatteryApi([])).battery() == Unavailable(NO_BATTERY)


def test_windows_skips_a_ups_it_is_not_the_computers_battery(fake_ps):
    assert windows(no_battery(fake_ps), FakeBatteryApi([UPS])).battery() == Unavailable(NO_BATTERY)
    info = windows(on_battery(fake_ps), FakeBatteryApi([UPS, WORN])).battery()
    assert (info.design_capacity, info.full_capacity, info.cycles, info.charging) == (50000, 34000, 801, False)


def test_windows_two_batteries_are_added_together(fake_ps):
    info = windows(on_battery(fake_ps), FakeBatteryApi([HEALTHY, WORN])).battery()
    assert (info.design_capacity, info.full_capacity, info.cycles) == (100000, 80000, 801)


def test_windows_zero_cycles_means_not_reported(fake_ps):
    reading = BatteryReading(SYSTEM_BATTERY, 50000, 49000, 0, None)
    info = windows(on_battery(fake_ps), FakeBatteryApi([reading])).battery()
    assert info.cycles is None and info.charging is None and info.full_capacity == 49000


def test_windows_unknown_capacity_says_why(fake_ps):
    reading = BatteryReading(SYSTEM_BATTERY, 0xFFFFFFFF, 40000, 10, 0)
    info = windows(on_battery(fake_ps), FakeBatteryApi([reading])).battery()
    assert info.design_capacity is None and info.full_capacity is None and info.details == Unavailable(NOT_SUPPORTED)


def test_windows_relative_capacities_have_no_unit(fake_ps):
    reading = BatteryReading(SYSTEM_BATTERY | CAPACITY_RELATIVE, 100, 87, 5, 0)
    info = windows(on_battery(fake_ps), FakeBatteryApi([reading])).battery()
    assert (info.design_capacity, info.full_capacity, info.unit) == (100, 87, '')


@pytest.mark.parametrize('error, reason', [(battery_windows.Refused('denied'), NEEDS_ADMIN),
                                           (OSError(22, 'driver'), NOT_SUPPORTED),
                                           (PermissionError(13, 'other'), NOT_SUPPORTED)])
def test_windows_refused_driver_keeps_the_charge_and_says_why(fake_ps, error, reason):
    info = windows(on_battery(fake_ps), FakeBatteryApi(error=error)).battery()
    assert info.percent == 76.0 and info.design_capacity is None and info.details == Unavailable(reason)


def test_windows_driver_sees_a_battery_psutil_missed(fake_ps):
    info = windows(no_battery(fake_ps), FakeBatteryApi([HEALTHY])).battery()
    assert info.percent is None and info.plugged is True and info.full_capacity == 46000


@pytest.mark.skipif(not sys.platform.startswith('win'), reason='asks the real Windows battery driver')
def test_real_windows_battery_driver_answers_without_admin():
    readings = battery_windows.BatteryApi().read()
    assert all(isinstance(r, BatteryReading) for r in readings)
    assert isinstance(WindowsPlatform().battery(), (BatteryInfo, Unavailable))


# ----- Mac: ioreg + system_profiler -----

IOREG_HEALTHY = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<array>
	<dict>
		<key>AppleRawCurrentCapacity</key>
		<integer>3311</integer>
		<key>AppleRawMaxCapacity</key>
		<integer>4290</integer>
		<key>BatteryInstalled</key>
		<true/>
		<key>CurrentCapacity</key>
		<integer>77</integer>
		<key>CycleCount</key>
		<integer>212</integer>
		<key>DesignCapacity</key>
		<integer>4563</integer>
		<key>ExternalConnected</key>
		<true/>
		<key>IsCharging</key>
		<false/>
		<key>MaxCapacity</key>
		<integer>100</integer>
		<key>NominalChargeCapacity</key>
		<integer>4335</integer>
		<key>PermanentFailureStatus</key>
		<integer>0</integer>
	</dict>
</array>
</plist>
"""


def ioreg(**changes) -> str:
    entry = plistlib.loads(IOREG_HEALTHY.encode())[0]
    entry.update(changes)
    return plistlib.dumps([{k: v for k, v in entry.items() if v is not None}]).decode()


def power(health='Good', maximum='95%') -> str:
    info = {'sppower_battery_cycle_count': 212, 'sppower_battery_health': health}
    if maximum is not None:
        info['sppower_battery_health_maximum_capacity'] = maximum
    return json.dumps({'SPPowerDataType': [
        {'_name': 'spbattery_information',
         'sppower_battery_charge_info': {'sppower_battery_state_of_charge': 77, 'sppower_battery_is_charging': 'FALSE'},
         'sppower_battery_health_info': info},
        {'_name': 'sppower_ac_charger_information', 'sppower_battery_charger_connected': 'TRUE'}]})


def mac(fake_ps, ioreg_text, power_text=None):
    asked = []

    def run(args, timeout=10.0):
        name = Path(args[0]).name
        asked.append(name)
        return process.Result(0, ioreg_text if name == 'ioreg' else power_text or '', '')
    system = MacPlatform(ps=fake_ps, runner=run, which=lambda name: f'/usr/sbin/{name}', env={}, home='/nowhere')
    return system, asked


def test_mac_healthy_battery(fake_ps):
    system, _ = mac(on_battery(fake_ps, percent=77, plugged=True, secsleft=-2), IOREG_HEALTHY, power())
    info = system.battery()
    assert (info.design_capacity, info.full_capacity, info.unit, info.cycles) == (4563, 4335, 'mAh', 212)
    assert (info.condition, info.os_health, info.plugged, info.charging) == (BATTERY_NORMAL, 95.0, True, False)
    assert info.details is None


def test_mac_without_a_battery_does_not_ask_system_profiler(fake_ps):
    system, asked = mac(no_battery(fake_ps), plistlib.dumps([]).decode(), power())
    assert system.battery() == Unavailable(NO_BATTERY)
    assert asked == ['ioreg']


@pytest.mark.parametrize('health, condition', [('Fair', BATTERY_WORN), ('Service Recommended', BATTERY_SERVICE),
                                               ('Check Battery', BATTERY_SERVICE), ('Normal', BATTERY_NORMAL),
                                               ('Something new', BATTERY_UNKNOWN)])
def test_mac_condition_words(health, condition):
    assert battery_mac.parse_power(power(health))[0] == condition


def test_mac_worn_battery_service_recommended(fake_ps):
    system, _ = mac(on_battery(fake_ps), ioreg(NominalChargeCapacity=3100, AppleRawMaxCapacity=3050, CycleCount=1104),
                    power('Service Recommended', '68%'))
    info = system.battery()
    assert (info.full_capacity, info.cycles, info.condition, info.os_health) == (3100, 1104, BATTERY_SERVICE, 68.0)


def test_mac_permanent_failure_means_service(fake_ps):
    system, _ = mac(on_battery(fake_ps), ioreg(PermanentFailureStatus=4), power('Good', None))
    info = system.battery()
    assert info.condition == BATTERY_SERVICE and info.os_health is None


def test_mac_full_capacity_fallbacks():
    entry = plistlib.loads(ioreg(NominalChargeCapacity=None).encode())[0]
    assert battery_mac.full_capacity(entry) == 4290                     # AppleRawMaxCapacity
    entry = plistlib.loads(ioreg(NominalChargeCapacity=None, AppleRawMaxCapacity=None, MaxCapacity=5100).encode())[0]
    assert battery_mac.full_capacity(entry) == 5100                     # an older Intel Mac: MaxCapacity in mAh
    entry = plistlib.loads(ioreg(NominalChargeCapacity=None, AppleRawMaxCapacity=None).encode())[0]
    assert battery_mac.full_capacity(entry) is None                     # MaxCapacity 100 is a percentage


def test_mac_unreadable_answers_keep_the_charge(fake_ps):
    system, _ = mac(on_battery(fake_ps), 'not a plist', '{broken')
    info = system.battery()
    assert info.percent == 76.0 and info.design_capacity is None and info.condition == BATTERY_UNKNOWN
    assert info.details == Unavailable(NOT_SUPPORTED)


def test_mac_charge_from_ioreg_when_psutil_sees_nothing(fake_ps):
    system, _ = mac(no_battery(fake_ps), IOREG_HEALTHY, power())
    info = system.battery()
    assert info.percent == 77.0 and info.plugged is True and info.full_capacity == 4335



@pytest.mark.parametrize('text', [IOREG_HEALTHY[:90], '<?xml version="1.0"?><plist><array><dict><key>', ''])
def test_mac_cut_off_ioreg_keeps_the_charge_and_does_not_crash(fake_ps, text):
    system, _ = mac(on_battery(fake_ps), text, power())
    info = system.battery()
    assert info.percent == 76.0 and info.design_capacity is None and info.condition == BATTERY_NORMAL
    assert info.details == Unavailable(NOT_SUPPORTED)
