"""Health report: one button writes what the app knows about this computer into a single HTML file that prints cleanly
to PDF, with the choice to hide IP addresses and device names. Reads only; sends nothing anywhere."""
ID = 'report'
ORDER = 150
GROUP = 'computer'
ICON = 'copy'


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import ReportPage
    return ReportPage(ctx)
