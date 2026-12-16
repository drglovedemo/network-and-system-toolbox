"""What every tool page gets from the shell: the settings, the background jobs, the platform layer and
the appearance (light / dark).
Tools talk to the rest of the app only through this (features never import each other)."""
from __future__ import annotations

from dataclasses import dataclass, field


def _theme():
    from .appearance import manager
    return manager()


@dataclass
class Context:
    settings: object        # core.settings.Settings
    jobs: object            # core.jobs.JobManager
    platform: object        # core.platform BasePlatform (Windows, Mac or other)
    theme: object = field(default_factory=_theme)   # core.appearance.ThemeManager: ``theme_changed`` after a switch
    tray: object = None     # core.alerts.tray.TrayController (M12): tray mode, the alert watch; None in a bare context
