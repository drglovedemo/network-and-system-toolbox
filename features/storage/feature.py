"""Storage explorer: what takes up space on a drive or in a folder. Read-only: it never deletes, moves, renames or
writes anything; the only action besides browsing is showing an item in Explorer / Finder.
"""
ID = 'storage'
ORDER = 120


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import StoragePage
    return StoragePage(ctx)
