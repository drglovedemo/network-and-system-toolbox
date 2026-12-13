"""Traceroute: the path to a site, one hop at a time, and where it slows down. Read-only: it sends ordinary test packets
(like ping) and changes nothing.
"""
ID = 'traceroute'
ORDER = 50


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import TraceroutePage
    return TraceroutePage(ctx)
