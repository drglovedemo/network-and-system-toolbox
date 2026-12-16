"""The alert history: the last few alerts, kept in the data folder (``paths.alerts_file``) so they are still there
after the app was closed. No Qt. A missing or damaged file simply starts an empty list (nothing important is lost: it
is only a list of notifications that were already shown)."""
from __future__ import annotations

import json
import os
from pathlib import Path

from core import paths

from .rules import HISTORY_LIMIT, Alert


class AlertLog:
    def __init__(self, path: Path | None = None, limit: int = HISTORY_LIMIT):
        self.path = Path(path) if path else paths.alerts_file()
        self.limit = limit
        self.entries: list[Alert] = self._load()        # newest first

    def _load(self) -> list[Alert]:
        try:
            raw = json.loads(self.path.read_text(encoding='utf-8'))
            return [Alert(float(item['time']), str(item['key']), str(item['event']), dict(item.get('detail') or {}))
                    for item in raw][:self.limit]
        except (OSError, ValueError, KeyError, TypeError):
            return []

    def add(self, alert: Alert) -> None:
        self.entries = [alert] + self.entries[:self.limit - 1]
        self._save()

    def clear(self) -> None:
        self.entries = []
        self._save()

    def _save(self) -> None:
        data = [{'time': a.time, 'key': a.key, 'event': a.event, 'detail': a.detail} for a in self.entries]
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.tmp')
            temp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            os.replace(temp, self.path)
        except OSError:                 # a full disk or no permission must not stop the alerts themselves
            pass
