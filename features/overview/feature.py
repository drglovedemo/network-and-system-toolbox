"""Overview tool: live CPU, memory, GPU, drives and network with one plain verdict at the top.

Every tool folder has a ``feature.py`` like this one, which the shell's registry (``app/registry.py``) reads:
``ID``, ``ORDER`` (place in the sidebar), ``title()`` and ``build(ctx)`` (the page). Heavy imports wait for ``build``.
"""
ID = 'overview'
ORDER = 10


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import OverviewPage
    return OverviewPage(ctx)
