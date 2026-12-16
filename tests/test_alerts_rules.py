"""Tray alerts: the settings, the engine (announce once, cooldown, recovered) and the judging of readings."""
from __future__ import annotations

import pytest

from core.alerts import checks, rules
from core.alerts.rules import ALERT, RECOVERED, Condition, Config, Engine
from core.checks.ping import Stats
from core.platform import BatteryInfo, DiskInfo, Unavailable, NO_BATTERY
from tests.alerts_fakes import START, FakeSystem, reading


# ---------- settings ----------

def test_defaults_everything_on_and_tray_mode_off(isolated_data):
    config = Config.read(isolated_data)
    assert config.enabled == frozenset(rules.KINDS)
    assert (config.minutes, config.slow_ms, config.disk_percent, config.battery_percent) == (3, 250, 10, 15)
    assert isolated_data.get(rules.TRAY_KEY, False) is False          # window-only stays the default behaviour


def test_a_switched_off_kind_and_bad_numbers_are_handled(isolated_data):
    isolated_data.set('alert_disk', False)
    isolated_data.set(rules.MINUTES_KEY, 'soon')                      # nonsense → the default
    isolated_data.set(rules.SLOW_KEY, 180)                            # not a choice → the nearest one
    config = Config.read(isolated_data)
    assert not config.wants(rules.DISK) and config.wants(rules.ROUTER)
    assert config.minutes == 3 and config.slow_ms == 150


# ---------- the engine ----------

def bad(**detail):
    return {'internet': Condition(True, detail)}


def fine():
    return {'internet': Condition(False)}


def test_a_problem_is_announced_once_and_recovery_once():
    engine = Engine(cooldown=600)
    first = engine.update(0, bad())
    assert [(e.key, e.event) for e in first] == [('internet', ALERT)]
    assert engine.update(30, bad()) == [] and engine.update(60, bad()) == []     # not again every minute
    assert engine.active() == ['internet']
    ended = engine.update(90, fine())
    assert [(e.key, e.event) for e in ended] == [('internet', RECOVERED)]
    assert engine.update(120, fine()) == [] and engine.active() == []


def test_cannot_tell_changes_nothing():
    engine = Engine()
    engine.update(0, bad())
    assert engine.update(30, {'internet': Condition(None)}) == []
    assert engine.active() == ['internet']


def test_a_problem_that_flickers_within_the_cooldown_stays_quiet():
    engine = Engine(cooldown=600)
    engine.update(0, bad())                                # announced
    engine.update(60, fine())                              # recovered (announced)
    again = engine.update(120, bad())                      # 2 minutes after the alert: inside the cooldown
    assert again == [] and engine.active() == ['internet']
    assert engine.update(180, fine()) == []                # and its end is quiet too: it was never announced
    later = engine.update(700, bad())                      # past the cooldown: announced again
    assert [e.event for e in later] == [ALERT]


def test_a_forgotten_key_returns_as_a_new_problem_without_a_recovery():
    engine = Engine()
    engine.update(0, bad())
    engine.drop(lambda key: False)                         # the switch was turned off
    assert engine.active() == [] and engine.update(30, fine()) == []


def test_alerts_of_different_drives_are_separate():
    engine = Engine()
    events = engine.update(0, {'disk:C:': Condition(True), 'disk:D:': Condition(True)})
    assert {e.key for e in events} == {'disk:C:', 'disk:D:'} and {e.kind for e in events} == {'disk'}


# ---------- judging: the network ----------

def stats(sent=4, lost=0, average=20.0):
    answered = sent - lost
    return Stats(sent=sent, lost=lost, loss=100.0 * lost / sent, average=average if answered else None,
                 latest=average if answered else None, down=False)


def sample(at, router='ok', public='ok', delay=20.0, lost=0):
    r = None if router is None else stats(lost=4 if router == 'lost' else 0, average=3.0)
    p = None if public is None else (stats(lost=4) if public == 'lost' else stats(lost=lost, average=delay))
    return checks.NetSample(START + at, r, p)


def timeline(minutes, **kind):
    return [sample(t, **kind) for t in range(0, int(minutes * 60) + 1, 30)]


def conditions(samples, **settings):
    config = Config(enabled=frozenset(rules.KINDS), **settings)
    return checks.network_conditions(samples, config)


def test_internet_down_only_counts_after_the_whole_window():
    assert rules.INTERNET not in conditions(timeline(2, public='lost'))                    # 2 of 3 minutes: wait
    found = conditions(timeline(3, public='lost'))
    assert found[rules.INTERNET].bad is True and found[rules.INTERNET].detail['router_ok'] is True
    assert found[rules.ROUTER].bad is False                                                # the router answers


def test_router_and_internet_down_is_the_routers_problem_only():
    found = conditions(timeline(3, router='lost', public='lost'))
    assert found[rules.ROUTER].bad is True and rules.INTERNET not in found


def test_a_router_that_ignores_pings_is_fine_while_the_internet_works():
    found = conditions(timeline(5, router='lost', public='ok'))
    assert found[rules.ROUTER].bad is False and found[rules.INTERNET].bad is False


def test_no_router_known_still_reports_the_internet():
    found = conditions(timeline(3, router=None, public='lost'))
    assert found[rules.INTERNET].bad is True and found[rules.INTERNET].detail['router_ok'] is None
    assert rules.ROUTER not in found


def test_one_good_reading_ends_an_internet_outage():
    samples = timeline(3, public='lost') + [sample(210, public='ok')]
    assert conditions(samples)[rules.INTERNET].bad is False


def test_slow_internet_by_delay_and_by_lost_pings():
    assert conditions(timeline(3, delay=300))[rules.SLOW].detail['slow'] is True
    assert conditions(timeline(3, delay=100))[rules.SLOW].bad is False
    found = conditions(timeline(3, lost=1))                    # 1 of 4 pings lost in every reading = 25 %
    assert found[rules.SLOW].bad is True and found[rules.SLOW].detail['lossy'] is True
    assert conditions(timeline(2, delay=300)).get(rules.SLOW) is None      # not long enough yet


def test_the_limit_from_settings_is_used():
    assert conditions(timeline(3, delay=300), slow_ms=400)[rules.SLOW].bad is False


def test_an_outage_that_just_ended_does_not_read_as_slow():
    samples = timeline(2, public='lost') + [sample(t, public='ok') for t in (150, 180)]
    found = conditions(samples)
    assert found[rules.SLOW].bad is False


def test_a_minute_window_is_possible():
    assert conditions(timeline(1, public='lost'), minutes=1)[rules.INTERNET].bad is True


def test_switched_off_kinds_are_not_judged():
    config = Config(enabled=frozenset({rules.SLOW}))
    assert set(checks.network_conditions(timeline(3, public='lost'), config)) <= {rules.SLOW}


# ---------- judging: this computer ----------

def test_drive_space_with_hysteresis():
    config = Config(enabled=frozenset(rules.KINDS), disk_percent=10)
    low = checks.disk_conditions([DiskInfo('C:', 'C:\\', 1000, 90, True)], config)
    assert low['disk:C:\\'].bad is True and low['disk:C:\\'].detail['percent'] == 9
    assert checks.disk_conditions([DiskInfo('C:', 'C:\\', 1000, 110, True)], config) == {}     # in between: unchanged
    assert checks.disk_conditions([DiskInfo('C:', 'C:\\', 1000, 130, True)], config)['disk:C:\\'].bad is False


def test_battery_low_only_off_the_charger_and_worn_by_health():
    config = Config(enabled=frozenset(rules.KINDS), battery_percent=15)
    drained = BatteryInfo(percent=12, plugged=False)
    assert checks.battery_conditions(drained, config)[rules.BATTERY_LOW].bad is True
    assert checks.battery_conditions(BatteryInfo(percent=12, plugged=True), config)[rules.BATTERY_LOW].bad is False
    assert rules.BATTERY_LOW not in checks.battery_conditions(BatteryInfo(percent=12, plugged=None), config)
    worn = BatteryInfo(percent=80, plugged=True, design_capacity=100, full_capacity=55, unit='mWh')
    assert checks.battery_conditions(worn, config)[rules.BATTERY_WORN].bad is True
    healthy = BatteryInfo(percent=80, plugged=True, design_capacity=100, full_capacity=90, unit='mWh')
    assert checks.battery_conditions(healthy, config)[rules.BATTERY_WORN].bad is False
    assert checks.battery_conditions(Unavailable(NO_BATTERY), config) == {}      # a desktop: nothing to say


# ---------- reading ----------

def test_a_failing_check_is_skipped_and_the_others_still_count(isolated_data, caplog):
    system = FakeSystem()
    system.blow_up = {'ping'}
    found = reading(system, isolated_data, START)
    assert found.net is None and found.disks and 'network' in found.errors[0]
    assert 'failed' in caplog.text                                       # logged, not raised
    system.blow_up = {'disks', 'battery'}
    found = reading(system, isolated_data, START)
    assert found.net is not None and found.disks is None and len(found.errors) == 2


def test_only_what_is_switched_on_is_read(isolated_data):
    system = FakeSystem()
    for kind in (rules.ROUTER, rules.INTERNET, rules.SLOW):
        isolated_data.set(f'alert_{kind}', False)
    found = reading(system, isolated_data, START)
    assert found.net is None and system.ping_calls == 0                  # no pings at all
    assert found.disks is not None


def test_drives_and_battery_are_read_on_every_fourth_reading_only(isolated_data):
    system = FakeSystem()
    assert reading(system, isolated_data, START, cycle=1).disks is None
    assert reading(system, isolated_data, START, cycle=4).disks is not None


def test_the_network_reading_uses_the_targets_from_settings(isolated_data):
    system = FakeSystem()
    system.answers = {'192.0.2.7': 5.0, '198.51.100.9': None}
    isolated_data.set('latency_router', '192.0.2.7')
    isolated_data.set('latency_public', '198.51.100.9')
    net = reading(system, isolated_data, START).net
    assert net.router.lost == 0 and net.public.lost == net.public.sent


def test_a_system_that_refuses_pings_gives_no_numbers(isolated_data):
    system = FakeSystem()
    system.ping = lambda host, timeout=1.0: Unavailable('no_ping')
    net = reading(system, isolated_data, START).net
    assert net.router is None and net.public is None
    assert checks.network_conditions([net], Config(enabled=frozenset(rules.KINDS))) == {}
