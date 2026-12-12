"""DNS tools: look up a name (which addresses, and how long it took) and compare your computer's DNS with a few public
ones (speed, and whether the answers match). Read-only: flushing the DNS cache is a fix and waits for M11.
"""
ID = 'dns'
ORDER = 30


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import DnsPage
    return DnsPage(ctx)
