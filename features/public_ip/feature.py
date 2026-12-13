"""Public IP and leak check: the address the internet sees, whether a VPN looks on, and whether your DNS questions go
through it. It contacts one outside service (Cloudflare), only when its button is clicked, and saves nothing.
"""
ID = 'public_ip'
ORDER = 60


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import PublicIpPage
    return PublicIpPage(ctx)
