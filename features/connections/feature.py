"""Connections: which programs on this computer use the network, as far as a normal user can see. Read-only; never asks
for administrator rights (what is hidden is said with a "Limited" badge and a plain reason).
"""
ID = 'connections'
ORDER = 70


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import ConnectionsPage
    return ConnectionsPage(ctx)
