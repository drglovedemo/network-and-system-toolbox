"""Exception types shared by the whole app. Their messages are written for the owner to read, never for programmers."""
from __future__ import annotations

import errno

from . import texts


class HealthError(Exception):
    """Base class: anything the app can explain in plain language."""


class Cancelled(HealthError):
    """The owner pressed Cancel."""

    def __init__(self, message=None):
        super().__init__(texts.CANCELLED if message is None else message)


class ProgramProblem(HealthError):
    """A helper program (nvidia-smi, pytest…) could not be started, was too slow, or failed."""


# Windows error codes first (Windows also sets a less exact errno), then errno values for macOS.
_WINDOWS = {112: 'DISK_FULL', 39: 'DISK_FULL', 5: 'ACCESS', 32: 'IN_USE', 33: 'IN_USE'}
_ERRNO = {code: name for attr, name in (('ENOSPC', 'DISK_FULL'), ('EACCES', 'ACCESS'), ('EPERM', 'ACCESS'),
                                        ('EBUSY', 'IN_USE'))
          if (code := getattr(errno, attr, None)) is not None}


def explain(error: BaseException) -> str:
    """A plain sentence for any error: its own message for a HealthError, a known file problem's text, otherwise a
    general sentence with the technical detail at the end (so it can still be reported)."""
    if isinstance(error, HealthError):
        return str(error)
    if isinstance(error, OSError):
        kind = _WINDOWS.get(getattr(error, 'winerror', None)) or _ERRNO.get(error.errno)
        if kind:
            return getattr(texts, kind)
    return texts.UNEXPECTED.format(detail=f'{type(error).__name__}: {error}')
