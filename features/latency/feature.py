"""Latency monitor: pings your router and one public server every second, draws the delay and lost pings as a live
timeline, and says in plain words whether the problem is in your home network or beyond it (your internet provider).
"""
ID = 'latency'
ORDER = 20


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import LatencyPage
    return LatencyPage(ctx)


def settings_section(ctx):
    """The targets to ping, shown by the shell inside Settings (ARCHITECTURE.md: tools own their own settings)."""
    from .settings_ui import TargetsSection
    return TargetsSection(ctx)
