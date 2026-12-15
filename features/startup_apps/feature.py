"""Startup apps: what starts with this computer, and what runs in the background right now. Read-only: it never turns
anything on or off (fixes come later, with a confirmation and an undo) and never asks for administrator rights.
"""
ID = 'startup_apps'
ORDER = 130


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import StartupAppsPage
    return StartupAppsPage(ctx)
