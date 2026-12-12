"""Speed test: runs a LibreSpeed test (download, upload, ping, jitter, server), says in plain words what the
connection is good for, saves every result and charts the history. The helper program librespeed-cli is installed from
the Install button (here, in Settings or in the setup window).
"""
ID = 'speedtest'
ORDER = 40


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import SpeedPage
    return SpeedPage(ctx)


def settings_section(ctx):
    """The test server (automatic or picked from LibreSpeed's list), shown by the shell inside Settings."""
    from .settings_ui import ServerSection
    return ServerSection(ctx)
