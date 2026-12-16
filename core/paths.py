"""Every folder and file the app keeps data in. Nothing is ever stored in the code folder, so the same code works
from this folder now and from the packaged app later (M5).

| What            | Windows                                        | Mac                                                          |
| settings        | %APPDATA%\\Health Multitool\\settings.json      | ~/Library/Application Support/Health Multitool/settings.json |
| history         | same folder, history.db                         | same folder, history.db                                      |
| helper programs | same folder, programs\\                          | same folder, programs/                                       |

Set the HEALTH_MULTITOOL_DATA environment variable to use another folder (the tests do, so they never touch the real
data). The OS-specific part (where the user data root is) comes from ``core.platform``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_NAME

ENV_OVERRIDE = 'HEALTH_MULTITOOL_DATA'


def data_dir() -> Path:
    """The app's own data folder (not created here: whatever writes into it creates it)."""
    override = os.environ.get(ENV_OVERRIDE)
    if override:
        return Path(override)
    from . import platform
    return platform.current().user_data_root() / APP_NAME


def settings_file() -> Path:
    return data_dir() / 'settings.json'


def history_db() -> Path:
    """The SQLite history (speed tests, latency summaries…). Used from M3; the place is fixed now."""
    return data_dir() / 'history.db'


def fixes_journal() -> Path:
    """M11: the undo journal of the safe fixes (what each fix changed and the setting before), so Undo works after a
    restart or a crash."""
    return data_dir() / 'fixes.json'


def alerts_file() -> Path:
    """The short list of the last tray alerts (M12), JSON."""
    return data_dir() / 'alerts.json'


def programs_dir() -> Path:
    """Helper programs the setup window installs for the app (never system-wide)."""
    return data_dir() / 'programs'


def cache_dir() -> Path:
    """Small files the app makes again whenever needed (the drop-down arrow drawn in the current mode's colour)."""
    return data_dir() / 'cache'


def temp_dir() -> Path:
    """Scratch files the app makes and always deletes again (the Benchmark's disk test file). Never the owner's own
    folders: always inside the app's data folder."""
    return data_dir() / 'temp'


def reports_dir() -> Path:
    """Where "Export health report" writes its HTML files: a new timestamped file every time, never overwritten."""
    return data_dir() / 'reports'


def code_dir() -> Path:
    """The folder with the app's code (the project folder now; inside the packaged app later). Read-only: only used
    to find the tests for Settings → Advanced → Run tests."""
    bundled = getattr(sys, '_MEIPASS', None)
    return Path(bundled) if bundled else Path(__file__).resolve().parent.parent


def assets_dir() -> Path:
    """Read-only files that ship with the code: the IBM Plex fonts (``fonts/``) and the Lucide icons (``icons/``), each
    folder with its licence text. Inside the packaged app they sit at the same place under the bundle folder."""
    return code_dir() / 'core' / 'assets'


def packaged() -> bool:
    """True inside a packaged app, which runs its own offline checks."""
    return bool(getattr(sys, 'frozen', False))


def installation(layout) -> Path:
    """Fixed native destination. Test builds patch this function or use isolated platform roots."""
    return layout.install_path()
