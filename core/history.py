"""The history: records kept over time in one SQLite file (``core.paths.history_db()``), standard library only. No Qt.

Four tables. **latency** (M2): one row per minute per target (not every ping): the minute, which target, the
kind of connection, how many pings were sent and lost, and the average and highest delay. **speedtest** (M3): one row
per test: when, the kind of connection (never the Wi-Fi network's name: the owner's decision), which server, download
and upload in Mbps, ping and jitter in ms. **disk_health** (M8): one row per drive per check (never a serial number).
**battery** (M8): at most one row per day (time, health %, charge cycles). Later milestones add their own tables here.
The slow-internet wizard (M4) reads them back. ``prune`` deletes old rows from every table (``TABLES``), so the
history length (``history_days``) applies in one place.

Every call opens its own short connection, so it is safe from any thread. Any database problem becomes a
``HealthError`` with a plain message; the tool shows it and keeps working.
"""
from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from . import paths, texts
from .errors import HealthError

SCHEMA_VERSION = 3
DAY = 86400
TABLES = ('latency', 'speedtest', 'disk_health', 'battery')       # every table ``prune`` covers


@dataclass(frozen=True)
class LatencyRow:
    time: int               # start of the minute (seconds since 1970, UTC)
    target: str             # 'router' or 'public'
    address: str
    connection: str         # 'wifi', 'wired', 'other' or 'unknown' (core.platform)
    sent: int
    lost: int
    avg_ms: float | None    # average delay of the pings that got an answer; None when none did
    max_ms: float | None


@dataclass(frozen=True)
class SpeedRow:
    time: int               # when the test finished (seconds since 1970, UTC)
    connection: str         # 'wifi', 'wired', 'other' or 'unknown' (core.platform); never the network's name
    server: str             # the test server's name, as the program reports it
    download: float         # Mbps
    upload: float           # Mbps
    ping: float             # ms
    jitter: float           # ms


class History:
    def __init__(self, path: Path | None = None, clock=time.time):
        self.path = Path(path) if path else paths.history_db()
        self.clock = clock

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        db.execute('CREATE TABLE IF NOT EXISTS latency ('
                   'time INTEGER NOT NULL, target TEXT NOT NULL, address TEXT NOT NULL, connection TEXT NOT NULL, '
                   'sent INTEGER NOT NULL, lost INTEGER NOT NULL, avg_ms REAL, max_ms REAL, '
                   'PRIMARY KEY (time, target))')
        db.execute('CREATE TABLE IF NOT EXISTS speedtest ('
                   'time INTEGER PRIMARY KEY, connection TEXT NOT NULL, server TEXT NOT NULL, '
                   'download REAL NOT NULL, upload REAL NOT NULL, ping REAL NOT NULL, jitter REAL NOT NULL)')
        _disk_table(db)
        db.execute('CREATE TABLE IF NOT EXISTS battery ('
                   'day TEXT PRIMARY KEY, time INTEGER NOT NULL, health REAL, cycles INTEGER)')
        db.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')
        return db

    @staticmethod
    def _problem(error: Exception) -> HealthError:
        return HealthError(texts.HISTORY_UNUSABLE.format(detail=error))

    def add_latency(self, rows) -> None:
        """Save latency summaries. A minute saved twice for the same target is replaced by the newer one."""
        rows = list(rows)
        if not rows:
            return
        try:
            with closing(self._connect()) as db, db:
                db.executemany('INSERT OR REPLACE INTO latency VALUES (?,?,?,?,?,?,?,?)',
                               [(r.time, r.target, r.address, r.connection, r.sent, r.lost, r.avg_ms, r.max_ms)
                                for r in rows])
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    def latency(self, since: float, until: float | None = None, target: str | None = None) -> list[LatencyRow]:
        """Summaries from ``since`` up to ``until`` (default: now), oldest first; one target or both."""
        until = self.clock() if until is None else until
        query = 'SELECT time, target, address, connection, sent, lost, avg_ms, max_ms FROM latency ' \
                'WHERE time >= ? AND time <= ?'
        args: list = [int(since), int(until)]
        if target:
            query += ' AND target = ?'
            args.append(target)
        try:
            with closing(self._connect()) as db:
                return [LatencyRow(*row) for row in db.execute(query + ' ORDER BY time, target', args)]
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    def add_speedtest(self, row: SpeedRow) -> None:
        """Save one finished speed test (a test saved twice in the same second is replaced)."""
        try:
            with closing(self._connect()) as db, db:
                db.execute('INSERT OR REPLACE INTO speedtest VALUES (?,?,?,?,?,?,?)',
                           (row.time, row.connection, row.server, row.download, row.upload, row.ping, row.jitter))
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    def speedtests(self, since: float = 0, until: float | None = None) -> list[SpeedRow]:
        """Speed tests from ``since`` up to ``until`` (default: now), oldest first."""
        until = self.clock() if until is None else until
        try:
            with closing(self._connect()) as db:
                return [SpeedRow(*row) for row in db.execute(
                    'SELECT time, connection, server, download, upload, ping, jitter FROM speedtest '
                    'WHERE time >= ? AND time <= ? ORDER BY time', (int(since), int(until)))]
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    def prune(self, keep_days: float) -> int:
        """Delete records older than ``keep_days`` days from every table. Returns how many rows went."""
        limit = int(self.clock() - keep_days * DAY)
        try:
            with closing(self._connect()) as db, db:
                return sum(db.execute(f'DELETE FROM {table} WHERE time < ?', (limit,)).rowcount
                           for table in TABLES)
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    # ----- disk health (M8): one row per drive per check (see DiskHealthRow below) -----

    def add_disk_health(self, rows) -> None:
        """Save one check's drives (a drive saved twice in the same second is replaced)."""
        rows = list(rows)
        if not rows:
            return
        try:
            with closing(self._connect()) as db, db:
                db.executemany(f'INSERT OR REPLACE INTO disk_health VALUES ({",".join("?" * len(_DISK_COLUMNS))})',
                               [tuple(getattr(r, name) for name in _DISK_COLUMNS) for r in rows])
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    def disk_health(self, since: float = 0, until: float | None = None, drive: str | None = None) -> list:
        """Saved drive checks (``DiskHealthRow``) from ``since`` up to ``until`` (default: now), oldest first; one
        drive or all."""
        until = self.clock() if until is None else until
        query = f'SELECT {",".join(_DISK_COLUMNS)} FROM disk_health WHERE time >= ? AND time <= ?'
        args: list = [int(since), int(until)]
        if drive:
            query += ' AND drive = ?'
            args.append(drive)
        try:
            with closing(self._connect()) as db:
                return [DiskHealthRow(*row) for row in db.execute(query + ' ORDER BY time, drive', args)]
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    # ----- battery (M8): at most one row per day -----

    def add_battery_day(self, row: 'BatteryRow') -> bool:
        """Save the battery's health unless a row for the same day (this computer's local date) is already saved: the
        first reading of the day stays. Returns True when it was saved."""
        day = time.strftime('%Y-%m-%d', time.localtime(row.time))
        try:
            with closing(self._connect()) as db, db:
                return db.execute('INSERT OR IGNORE INTO battery VALUES (?,?,?,?)',
                                  (day, row.time, row.health, row.cycles)).rowcount == 1
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error

    def battery(self, since: float = 0, until: float | None = None) -> list:
        """Saved battery days (``BatteryRow``) from ``since`` up to ``until`` (default: now), oldest first."""
        until = self.clock() if until is None else until
        try:
            with closing(self._connect()) as db:
                return [BatteryRow(*row) for row in db.execute(
                    'SELECT time, health, cycles FROM battery WHERE time >= ? AND time <= ? ORDER BY time',
                    (int(since), int(until)))]
        except (sqlite3.Error, OSError) as error:
            raise self._problem(error) from error


@dataclass(frozen=True)
class BatteryRow:
    time: int                       # when it was read (seconds since 1970, UTC); one row per local day
    health: float | None            # % of the original capacity (the system's own figure when it gives one)
    cycles: int | None              # charge cycles; None when the battery does not report them


# ===== Disk health (M8): one row per drive per check =====

@dataclass(frozen=True)
class DiskHealthRow:
    time: int                       # when the check ran (seconds since 1970, UTC)
    drive: str                      # model + a short hash of the serial ("Model · 1a2b3c4d"); never the serial itself
    kind: str                       # 'nvme', 'ssd', 'hdd' or 'other' (core.platform)
    status: str                     # 'good', 'warning', 'critical' or 'limited' (core.verdict)
    os_status: str                  # the system's own flag: 'healthy', 'warning', 'failing' or 'unknown'
    source: str                     # 'os' or 'smartctl'
    temperature: float | None = None
    power_on_hours: int | None = None
    percentage_used: int | None = None
    available_spare: int | None = None
    media_errors: int | None = None
    reallocated: int | None = None
    pending: int | None = None
    uncorrectable: int | None = None


_DISK_COLUMNS = ('time', 'drive', 'kind', 'status', 'os_status', 'source', 'temperature', 'power_on_hours',
                 'percentage_used', 'available_spare', 'media_errors', 'reallocated', 'pending', 'uncorrectable')


def _disk_table(db: sqlite3.Connection) -> None:
    db.execute('CREATE TABLE IF NOT EXISTS disk_health ('
               'time INTEGER NOT NULL, drive TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, '
               'os_status TEXT NOT NULL, source TEXT NOT NULL, temperature REAL, power_on_hours INTEGER, '
               'percentage_used INTEGER, available_spare INTEGER, media_errors INTEGER, reallocated INTEGER, '
               'pending INTEGER, uncorrectable INTEGER, PRIMARY KEY (time, drive))')

