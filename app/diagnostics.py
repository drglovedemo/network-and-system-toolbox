"""Small packaged checks. No window creation, language switch, network or user files."""
from __future__ import annotations

import sqlite3
from contextlib import closing

from core import VERSION_TEXT, history, language
from core.platform.bundle import native
from core.updates import texts
from core.updates.archive import validate

from . import registry
from .selftest import Outcome


def _tools():
    layout = native()
    info = validate(layout.running_folder(), layout, VERSION_TEXT)
    tools = registry.discover()
    return (bool(tools) and all(t.module for t in tools)
            and sorted(t.id for t in tools) == info['tools'])


def _languages():
    # Look at the translation tables directly. Changing the live language would affect other jobs.
    for name in language.registered():
        spanish = language.translation(name)
        if not spanish or not all(hasattr(spanish, key) for key in language.english(name)):
            return False
    return not language.missing


def _charts():
    from PySide6.QtCharts import QLineSeries
    series = QLineSeries()
    series.append(1., 2.)
    return series.count() == 1


def _storage():
    with closing(sqlite3.connect(':memory:')) as db:
        db.execute('create table sample (n integer)')
        db.execute('insert into sample values (?)', (history.SCHEMA_VERSION,))
        return db.execute('select n from sample').fetchone() == (history.SCHEMA_VERSION,)


def checks(job):
    failures = []
    tests = [(texts.TOOLS, _tools), (texts.LANGUAGES, _languages),
             (texts.CHARTS, _charts), (texts.STORAGE, _storage)]
    for index, (name, test) in enumerate(tests):
        job.token.check()
        job.report(100 * index / len(tests), name)
        try:
            if test():
                continue
        except Exception as exc:
            job.log(f'{name} ({type(exc).__name__})')
        failures.append(name)
    message = texts.CHECKS_FAILED.format(checks='\n'.join(failures)) if failures else texts.CHECKS_OK
    return Outcome(not failures, message, failures, message)
