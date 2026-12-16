"""DNS tools: look up a name (which addresses, and how long it took) and compare your computer's DNS with a few public
ones (speed, and whether the answers match). The fixes (clear the DNS cache, switch the DNS server, renew the
address) come from core.fixes (M11): explained, confirmed and undoable.
"""
ID = 'dns'
ORDER = 30


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import DnsPage
    return DnsPage(ctx)
