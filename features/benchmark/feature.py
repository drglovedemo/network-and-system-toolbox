"""Benchmark: a quick test of the processor, the memory and the drive (about 15 seconds), saved so a later run can be
compared with the earlier ones. Read-only apart from one scratch file in the app's own temp folder, which is always
deleted again. Never asks for administrator rights."""
ID = 'benchmark'
ORDER = 140
GROUP = 'computer'
ICON = 'hard-drive-download'


def title() -> str:
    from . import texts
    return texts.TITLE


def build(ctx):
    from .ui import BenchmarkPage
    return BenchmarkPage(ctx)
