"""Alerts (M12): whether the app watches in the tray, what it found lately, and the settings for it. The tray icon and
the background watch themselves are ``core.alerts``; this tool only shows and changes them (through ``ctx.tray``).
"""
ID = 'alerts'
ORDER = 17
GROUP = 'top'
ICON = 'bell'


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import AlertsPage
    return AlertsPage(ctx)


def settings_section(ctx):
    """Tray mode and the alerts, shown by the shell inside Settings (tools own their own settings)."""
    from .settings_ui import TraySection
    return TraySection(ctx)
