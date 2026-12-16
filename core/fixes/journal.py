"""The undo journal of the safe fixes: ``fixes.json`` in the app's data folder (``core.paths.fixes_journal``).

Each fix is written down BEFORE it runs (status ``started``) with the network it touches and the setting before and
after, then finished with its outcome. So Undo works after a restart, and a fix the app never finished (a crash, the
computer turned off) is found at the next start as ``interrupted`` and can still be undone. Every write goes to a
temporary file first and then replaces the journal (``os.replace``), so a crash never leaves half a file.

The file is not trusted: every entry is checked when it is read (kinds, statuses, addresses, adapter numbers and
names); an entry that fails is dropped, and a file that can't be read at all is kept aside as
``fixes.broken-<date>.json`` and the journal starts empty. Only the newest ``KEEP`` entries are kept. No Qt.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import uuid
from dataclasses import dataclass, replace
from datetime import datetime

from .. import paths
from ..platform.netconfig import DnsSetting, NetworkTarget

FORMAT = 1
KEEP = 50
KINDS = ('flush_dns', 'set_dns', 'renew_ip')
STARTED, DONE, UNDONE, FAILED = 'started', 'done', 'undone', 'failed'
ROLLED_BACK, NOT_RESTORED, INTERRUPTED, NO_ADDRESS = 'rolled_back', 'not_restored', 'interrupted', 'no_address'
STATUSES = (STARTED, DONE, UNDONE, FAILED, ROLLED_BACK, NOT_RESTORED, INTERRUPTED, NO_ADDRESS)
_ID = re.compile(r'^[0-9a-f]{32}\Z')
_DEVICE = re.compile(r'^([0-9]{1,10}|[a-z]{1,15}[0-9]{1,5})\Z')
_LOCK = threading.RLock()


class Unreadable(OSError):
    """The journal exists but can't be read right now (locked by a backup or virus scan…). Nothing is written then, so
    no undo record is lost, and no fix runs."""


@dataclass(frozen=True)
class Entry:
    id: str
    kind: str
    time: str                           # local time, ISO 8601 (seconds)
    status: str
    target: NetworkTarget | None = None
    before: DnsSetting | None = None
    after: DnsSetting | None = None
    choice: str = ''                    # 'cloudflare', 'custom', 'restore'…
    undo_of: str = ''                   # the entry this one undid ('' for a fix of its own)

    @property
    def when(self) -> datetime | None:
        try:
            return datetime.fromisoformat(self.time)
        except ValueError:
            return None

    def as_dict(self) -> dict:
        return {'id': self.id, 'kind': self.kind, 'time': self.time, 'status': self.status,
                'target': None if self.target is None else {
                    'device': self.target.device, 'name': self.target.name, 'key': self.target.key,
                    'dhcp': self.target.dhcp, 'ipv6': self.target.ipv6},
                'before': None if self.before is None else self.before.as_dict(),
                'after': None if self.after is None else self.after.as_dict(),
                'choice': self.choice, 'undo_of': self.undo_of}


def _text(value, limit: int = 128) -> str:
    if not isinstance(value, str) or len(value) > limit or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError('bad text')
    return value


def entry_from(data) -> Entry:
    """One entry read back from the file; ValueError when anything is off."""
    if not isinstance(data, dict):
        raise ValueError('not an entry')
    if not _ID.match(_text(data.get('id'))) or data.get('kind') not in KINDS or data.get('status') not in STATUSES:
        raise ValueError('bad id, kind or status')
    stamp = _text(data.get('time'), 40)
    datetime.fromisoformat(stamp)
    target = data.get('target')
    if target is not None:
        if not isinstance(target, dict) or not _DEVICE.match(_text(target.get('device'), 20)):
            raise ValueError('bad target')
        if not isinstance(target.get('dhcp'), bool) or not isinstance(target.get('ipv6'), bool):
            raise ValueError('bad target')
        key = _text(target.get('key'))
        if not key or key.startswith(('-', ' ')):
            raise ValueError('bad target')
        target = NetworkTarget(target['device'], _text(target.get('name'), 256), key, target['dhcp'], target['ipv6'])
    before = None if data.get('before') is None else DnsSetting.from_dict(data['before'])
    after = None if data.get('after') is None else DnsSetting.from_dict(data['after'])
    if data['kind'] == 'set_dns' and (target is None or before is None or after is None):
        raise ValueError('a DNS switch without its settings')
    undo_of = _text(data.get('undo_of', ''), 32)
    if undo_of and not _ID.match(undo_of):
        raise ValueError('bad undo link')
    return Entry(data['id'], data['kind'], stamp, data['status'], target, before, after,
                 _text(data.get('choice', ''), 20), undo_of)


class Journal:
    """Reads and writes the journal file on every call (one small file; no copy kept in memory that could go stale
    between the window and a background job). Safe from several threads."""

    def __init__(self, path=None, clock=None):
        self._path = path
        self.clock = clock or (lambda: datetime.now().replace(microsecond=0))
        self.problem = ''               # 'damaged' when the file could not be read and was moved aside

    @property
    def path(self):
        return self._path or paths.fixes_journal()

    # ----- reading -----

    def _load(self) -> list[Entry]:
        path = self.path
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            return []
        except OSError as error:
            raise Unreadable(str(error)) from error
        try:
            data = json.loads(raw.decode('utf-8'))
            if not isinstance(data, dict) or not isinstance(data.get('entries'), list):
                raise ValueError('not a journal')
        except ValueError:
            self._move_aside()
            return []
        entries = []
        for item in data['entries']:
            try:
                entries.append(entry_from(item))
            except (ValueError, TypeError, KeyError):
                continue                                    # one bad entry never hides the others
        return entries

    def _move_aside(self) -> None:
        self.problem = 'damaged'
        stamp = time.strftime('%Y%m%d-%H%M%S')
        path = self.path
        for number in range(100):
            target = path.with_name(f'{path.stem}.broken-{stamp}{"" if number == 0 else f"-{number + 1}"}{path.suffix}')
            if not target.exists():
                try:
                    os.replace(path, target)
                except OSError:
                    pass
                return

    def _save(self, entries: list[Entry]) -> None:
        path = self.path
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {'format': FORMAT, 'entries': [entry.as_dict() for entry in entries[:KEEP]]}
        temp = path.with_name(f'{path.stem}.{os.getpid()}.tmp')
        with open(temp, 'wb') as handle:
            handle.write(json.dumps(body, indent=2, ensure_ascii=False).encode('utf-8'))
            handle.flush()
            os.fsync(handle.fileno())                       # on the disk before it replaces the journal
        os.replace(temp, path)

    def entries(self) -> list[Entry]:
        """Newest first. A fix still marked ``started`` that is not running now was cut off: it reads as
        ``interrupted`` (and is saved so)."""
        with _LOCK:
            try:
                entries = self._load()
            except Unreadable:
                self.problem = 'unreadable'
                return []
            from . import engine                            # which fix runs right now (none after a restart)
            running = engine.running_entry()
            cut = [e for e in entries if e.status == STARTED and e.id != running]
            if cut:
                entries = [replace(e, status=INTERRUPTED) if e in cut else e for e in entries]
                self._save(entries)
            return entries

    def get(self, entry_id: str) -> Entry | None:
        return next((e for e in self.entries() if e.id == entry_id), None)

    # ----- writing -----

    def start(self, kind: str, target=None, before=None, after=None, choice: str = '', undo_of: str = '',
              entry_id: str = '') -> Entry:
        """Write the fix down before it runs (raises Unreadable / OSError when it can't: then nothing may run)."""
        with _LOCK:
            entry = Entry(entry_id or uuid.uuid4().hex, kind, self.clock().isoformat(timespec='seconds'), STARTED, target, before,
                          after, choice, undo_of)
            self._save([entry] + self._load())
            return entry

    def finish(self, entry_id: str, status: str) -> None:
        self._change(entry_id, lambda e: replace(e, status=status))

    def forget(self, entry_id: str) -> None:
        """Nothing ran (the owner said no to the admin prompt): the entry goes."""
        with _LOCK:
            self._save([e for e in self._load() if e.id != entry_id])

    def _change(self, entry_id: str, change) -> None:
        with _LOCK:
            entries = self._load()
            self._save([change(e) if e.id == entry_id else e for e in entries])
