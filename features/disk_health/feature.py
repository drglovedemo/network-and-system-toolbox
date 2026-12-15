"""Disk health: asks each drive how healthy it is (the system's own flag, temperature, wear, bad sectors), says per
drive in plain words whether it is fine or worth a worry, and keeps every check in the history. Read-only; never asks
for administrator rights (what cannot be read is said with a "Limited" badge and a plain reason).
"""
ID = 'disk_health'
ORDER = 100


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import DiskHealthPage
    return DiskHealthPage(ctx)
