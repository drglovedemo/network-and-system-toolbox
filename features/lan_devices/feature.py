"""Home devices: which devices are on the home network right now (address, name, hardware address), found only when
the owner clicks Scan. Read-only: it says hello to each address of the home network and changes nothing.
"""
ID = 'lan_devices'
ORDER = 80


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import LanDevicesPage
    return LanDevicesPage(ctx)
