"""The history database: saving and reading latency summaries and speed tests, keeping a year, and plain errors."""
from __future__ import annotations

import sqlite3

import pytest

from core import paths
from core.errors import HealthError
from core.history import DAY, TABLES, BatteryRow, DiskHealthRow, History, LatencyRow, SpeedRow


class Clock:
    def __init__(self, now=1_800_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def row(minute, target='router', **kwargs):
    values = dict(time=minute, target=target, address='192.168.1.1', connection='wifi', sent=60, lost=1,
                  avg_ms=4.5, max_ms=12.0)
    values.update(kwargs)
    return LatencyRow(**values)


def test_the_history_file_is_where_core_paths_says(isolated_data):
    history = History()
    history.add_latency([row(60)])
    assert paths.history_db().is_file()


def test_rows_come_back_as_they_were_saved_oldest_first(tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock(1000))
    history.add_latency([row(300, 'public'), row(60, 'router', avg_ms=None, max_ms=None), row(60, 'public')])
    found = history.latency(0)
    assert [(r.time, r.target) for r in found] == [(60, 'public'), (60, 'router'), (300, 'public')]
    assert found[1].avg_ms is None and found[1].connection == 'wifi'


def test_reading_a_period_and_one_target(tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock(1000))
    history.add_latency([row(m * 60, t) for m in range(5) for t in ('router', 'public')])
    assert [r.time for r in history.latency(60, 120, 'router')] == [60, 120]
    assert len(history.latency(0)) == 10                  # until = now (1000 s) holds all five minutes


def test_saving_a_minute_twice_keeps_the_newer(tmp_path):
    history = History(tmp_path / 'h.db')
    history.add_latency([row(60, lost=1)])
    history.add_latency([row(60, lost=5)])
    assert [r.lost for r in history.latency(0, 1e12)] == [5]


def test_prune_keeps_the_history_length_and_deletes_older(tmp_path):
    clock = Clock(400 * DAY)
    history = History(tmp_path / 'h.db', clock=clock)
    history.add_latency([row(int(clock.now - days * DAY)) for days in (10, 364, 366, 399)])
    assert history.prune(365) == 2
    assert len(history.latency(0)) == 2


def test_nothing_to_save_creates_no_file(tmp_path):
    History(tmp_path / 'x' / 'h.db').add_latency([])
    assert not (tmp_path / 'x').exists()


def test_a_damaged_database_is_a_plain_error(tmp_path):
    path = tmp_path / 'h.db'
    path.write_bytes(b'this is not a database' * 50)
    with pytest.raises(HealthError) as caught:
        History(path).add_latency([row(60)])
    assert 'history' in str(caught.value).lower() and not isinstance(caught.value, sqlite3.Error)
    with pytest.raises(HealthError):
        History(path).latency(0)
    with pytest.raises(HealthError):
        History(path).prune(365)


# ----- speed tests (M3) -----

def speed(when, **kwargs):
    values = dict(time=when, connection='wired', server='Atlanta, United States (Clouvider)', download=681.25,
                  upload=358.11, ping=34.92, jitter=0.9)
    values.update(kwargs)
    return SpeedRow(**values)


def test_speed_tests_come_back_as_saved_oldest_first(tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock(1000))
    history.add_speedtest(speed(500))
    history.add_speedtest(speed(100, download=50.5, connection='wifi'))
    found = history.speedtests(0)
    assert [r.time for r in found] == [100, 500]
    assert found[0] == speed(100, download=50.5, connection='wifi')
    assert [r.time for r in history.speedtests(200)] == [500]
    assert history.speedtests(0, until=300) == [found[0]]


def test_the_history_file_has_no_place_for_a_network_name_or_address(tmp_path):
    History(tmp_path / 'h.db').add_speedtest(speed(5))
    with sqlite3.connect(tmp_path / 'h.db') as db:
        columns = [c[1] for c in db.execute('PRAGMA table_info(speedtest)')]
    assert columns == ['time', 'connection', 'server', 'download', 'upload', 'ping', 'jitter']


def test_prune_covers_both_tables(tmp_path):
    clock = Clock(400 * DAY)
    history = History(tmp_path / 'h.db', clock=clock)
    history.add_latency([row(int(clock.now - days * DAY)) for days in (10, 366)])
    for days in (10, 20, 366, 399):
        history.add_speedtest(speed(int(clock.now - days * DAY)))
    assert history.prune(365) == 3
    assert len(history.latency(0)) == 1
    assert len(history.speedtests(0)) == 2


def test_an_older_history_file_gets_the_speed_table(tmp_path):
    path = tmp_path / 'h.db'
    History(path).add_latency([row(60)])          # as M2 wrote it
    with sqlite3.connect(path) as db:
        db.execute('DROP TABLE speedtest')
        db.execute('PRAGMA user_version = 1')
    history = History(path)
    assert history.speedtests(0) == []
    history.add_speedtest(speed(7))
    assert len(history.speedtests(0)) == 1 and len(history.latency(0)) == 1


def test_a_damaged_database_is_a_plain_error_for_speed_tests_too(tmp_path):
    path = tmp_path / 'h.db'
    path.write_bytes(b'this is not a database' * 50)
    with pytest.raises(HealthError):
        History(path).add_speedtest(speed(1))
    with pytest.raises(HealthError):
        History(path).speedtests(0)


# ----- M8: disk health and battery share the one prune -----

def test_prune_covers_every_table_with_one_history_length(tmp_path):
    clock = Clock(400 * DAY)
    history = History(tmp_path / 'h.db', clock=clock)
    old, new = int(clock.now - 366 * DAY), int(clock.now - 10 * DAY)
    history.add_latency([row(old), row(new)])
    history.add_speedtest(speed(old))
    history.add_disk_health([DiskHealthRow(when, 'Example · 0a1b2c3d', 'nvme', 'good', 'healthy', 'os') for when in (old, new)])
    history.add_battery_day(BatteryRow(old, 91.0, 120))
    history.add_battery_day(BatteryRow(new, 90.0, 130))
    assert set(TABLES) == {'latency', 'speedtest', 'disk_health', 'battery', 'benchmark'}
    assert history.prune(365) == 4
    assert [r.time for r in history.disk_health()] == [new] and [r.time for r in history.battery()] == [new]


def test_the_battery_keeps_the_first_reading_of_each_day(tmp_path):
    history = History(tmp_path / 'h.db', clock=Clock(10 * DAY))
    noon = 5 * DAY + 12 * 3600
    assert history.add_battery_day(BatteryRow(noon, 92.0, 300)) is True
    assert history.add_battery_day(BatteryRow(noon + 60, 91.0, 301)) is False          # same day: not saved again
    assert history.add_battery_day(BatteryRow(noon + DAY, 91.5, None)) is True           # cycles not reported
    assert history.battery() == [BatteryRow(noon, 92.0, 300), BatteryRow(noon + DAY, 91.5, None)]


def test_an_older_history_file_gets_the_m8_tables(tmp_path):
    path = tmp_path / 'h.db'
    History(path).add_latency([row(60)])
    with sqlite3.connect(path) as db:
        db.execute('DROP TABLE disk_health')
        db.execute('DROP TABLE battery')
        db.execute('PRAGMA user_version = 2')
    history = History(path, clock=Clock(100))
    assert history.prune(365) == 0 and history.battery() == [] and history.disk_health() == []
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone() == (4,)
        assert [c[1] for c in db.execute('PRAGMA table_info(battery)')] == ['day', 'time', 'health', 'cycles']
