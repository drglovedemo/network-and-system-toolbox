"""A cancel switch shared between the window and a background job. No Qt.

The job checks ``token.check()`` between steps; a running program registers a callback with ``attach`` so that
Cancel stops it at once (``core.platform.process`` does this).
"""
from __future__ import annotations

import threading

from .errors import Cancelled


class CancelToken:
    def __init__(self):
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._callbacks: list = []

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self):
        self._event.set()
        with self._lock:
            callbacks = list(self._callbacks)
        for callback in callbacks:
            try:
                callback()
            except Exception:       # stopping a program that already ended is not a problem
                pass

    def check(self):
        """Raise Cancelled if Cancel was pressed."""
        if self.cancelled:
            raise Cancelled()

    def attach(self, callback):
        with self._lock:
            self._callbacks.append(callback)
        if self.cancelled:
            callback()

    def detach(self, callback):
        with self._lock:
            if callback in self._callbacks:
                self._callbacks.remove(callback)
