"""Battery: how much of its original capacity the battery still holds, its charge cycles, the charge now, the charger
and the time left. Read-only; never asks for administrator rights. A computer without a battery says so plainly.
"""
ID = 'battery'
ORDER = 110


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import BatteryPage
    return BatteryPage(ctx)
