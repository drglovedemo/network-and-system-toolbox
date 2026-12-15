"""The owner's settings, kept as JSON in the data folder (``core.paths.settings_file``). No Qt.

A damaged file is moved aside as ``settings.broken-<date>.json`` and the standard settings are used, so nothing is
written over it; ``problem`` then says what happened (the window shows it once).
"""
from __future__ import annotations

import copy
import json
import os
import threading
import time
from pathlib import Path

from . import paths

DEFAULTS = {
    'language': None,           # 'en' or 'es-MX'; None until chosen in the setup window (core.language.SETTING)
    'setup_done': False,        # the setup window ran to the end once
    'appearance': 'system',     # 'system' / 'light' / 'dark' (core.appearance; an unknown value counts as 'system')
    'history_days': 365,        # how long core.history keeps records (latency summaries, later speed tests…)
    'latency_router': '',       # the router address to ping; '' = ask the computer which router it uses
    'latency_public': '1.1.1.1',    # the public server to ping (an IPv4 address)
}


def _merge(defaults, saved):
    result = copy.deepcopy(defaults)
    for key, value in saved.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else paths.settings_file()
        self._lock = threading.RLock()
        self._data = copy.deepcopy(DEFAULTS)
        self._hold_saves = False
        self.problem: tuple[str, Path | None, str] | None = None     # ('damaged'|'unreadable', kept copy, detail)
        self.load()

    def load(self):
        with self._lock:
            self.problem = None
            self._hold_saves = False
            try:
                raw = self.path.read_bytes()
            except FileNotFoundError:           # first start
                return
            except OSError as error:            # in use or no permission: leave it alone this run
                self._data = copy.deepcopy(DEFAULTS)
                self._hold_saves = True
                self.problem = ('unreadable', None, str(error))
                return
            try:
                saved = json.loads(raw.decode('utf-8'))
                if not isinstance(saved, dict):
                    raise ValueError('settings.json does not hold a list of settings')
            except ValueError as error:
                self._data = copy.deepcopy(DEFAULTS)
                self.problem = ('damaged', self._move_aside(), str(error))
                return
            self._data = _merge(DEFAULTS, saved)

    def _move_aside(self) -> Path | None:
        stamp = time.strftime('%Y%m%d-%H%M%S')
        for number in range(100):
            suffix = '' if number == 0 else f'-{number + 1}'
            target = self.path.with_name(f'{self.path.stem}.broken-{stamp}{suffix}{self.path.suffix}')
            if target.exists():
                continue
            try:
                os.replace(self.path, target)
                return target
            except OSError:
                break
        self._hold_saves = True                 # no copy could be kept: never write over the damaged file
        return None

    def save(self):
        with self._lock:
            if self._hold_saves:
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_bytes(json.dumps(self._data, indent=2, ensure_ascii=False).encode('utf-8'))
            os.replace(temp, self.path)

    def get(self, key, default=None):
        with self._lock:
            return copy.deepcopy(self._data.get(key, default))

    def set(self, key, value):
        with self._lock:
            self._data[key] = copy.deepcopy(value)
            self.save()


_current: Settings | None = None
_current_lock = threading.Lock()


def current() -> Settings:
    global _current
    with _current_lock:
        if _current is None or _current.path != paths.settings_file():
            _current = Settings()
        return _current


def reset():
    """Forget the cached settings (tests)."""
    global _current
    with _current_lock:
        _current = None
