"""Wi-Fi: the current Wi-Fi link (signal, channel, band, link speed) and how crowded its channel is, with a plain
verdict first. Network names and hardware addresses are never read; one scan only when Scan is clicked.
"""
ID = 'wifi'
ORDER = 25


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import WifiPage
    return WifiPage(ctx)
