"""What every tool page gets from the shell: the settings, the background jobs and the platform layer.
Tools talk to the rest of the app only through this (features never import each other)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Context:
    settings: object        # core.settings.Settings
    jobs: object            # core.jobs.JobManager
    platform: object        # core.platform BasePlatform (Windows, Mac or other)
