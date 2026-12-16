"""Health report, the part without Qt: gather what the other tools know (``sources``), judge the whole in one sentence,
mask what the owner wants hidden (``mask``), write one self-contained HTML file (``render``) into a new timestamped file
in the app's reports folder (``core.paths``), never overwriting one.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from core import VERSION_TEXT, paths
from core.verdict import RANK, Status, Verdict

from . import mask, sources, texts
from .sources import Item, Section


@dataclass(frozen=True)
class Report:
    when: float
    hide: bool
    computer: tuple                     # the facts about this computer (Items)
    verdict: Verdict
    summary: str
    sections: tuple

    @property
    def measured(self) -> int:
        return sum(1 for s in self.sections if s.measured)


def computer_facts(system) -> tuple:
    """What the report says about the computer itself: system, processors, memory, name (the name is private)."""
    items = [Item(texts.APP_VERSION, VERSION_TEXT),
             Item(texts.SYSTEM, texts.OS_NAMES.get(getattr(system, 'name', ''), texts.OS_NAMES['other']))]
    try:
        items.append(Item(texts.PROCESSORS, str(system.cpu_count())))
    except Exception:
        pass
    try:
        total = system.memory().total
        items.append(Item(texts.MEMORY_TOTAL, f'{total / 2**30:.0f} GB' if total >= 2**30 else f'{total / 2**20:.0f} MB'))
    except Exception:
        pass
    try:
        name = system.computer_name()
    except Exception:
        name = ''
    items.append(Item(texts.COMPUTER_NAME, name or texts.NOT_FOUND_NOW, None, '', private=bool(name)))
    return tuple(items)


def judge(sections) -> tuple[Verdict, str]:
    """One sentence for the whole report, and a line saying how much of it was measured."""
    sections = list(sections)
    problems = [s for s in sections if s.status in (Status.WARNING, Status.CRITICAL)]
    measured = [s for s in sections if s.measured]
    missing = [s.title for s in sections if not s.measured]
    summary = texts.MEASURED_OF.format(measured=len(measured), total=len(sections))
    if missing:
        summary += ' ' + texts.NOT_MEASURED_LIST.format(names=', '.join(missing))
    if problems:
        status = max((s.status for s in problems), key=RANK.__getitem__)
        return Verdict(status, texts.NEED_A_LOOK.format(count=len(problems), names=', '.join(s.title for s in problems))), summary
    if not measured:
        return Verdict(Status.LIMITED, texts.NOTHING_MEASURED), summary
    return Verdict(Status.GOOD, texts.ALL_FINE), summary


def gather(system, history, settings=None, hide: bool = True, now: float | None = None, job=None) -> Report:
    """Run every reader (each guarded: a failing one is "Not measured"), in order, reporting progress and honouring
    Cancel through ``job``. Nothing is written and nothing is sent."""
    now = time.time() if now is None else now
    sections = []
    total = len(sources.READERS)
    for index, (key, reader) in enumerate(sources.READERS):
        if job is not None:
            job.token.check()
            job.report(100.0 * index / total, texts.READING.format(name=texts.SECTIONS[key]))
        sections.append(sources.guarded(key, reader, system, history, settings, now, hide))
    verdict, summary = judge(sections)
    return Report(now, hide, computer_facts(system), verdict, summary, tuple(sections))


def masker_for(report: Report, system=None, names=()) -> mask.Masker:
    return mask.Masker(report.hide, mask.own_identity(system), tuple(names), texts.HIDDEN_ADDRESS,
                       texts.HIDDEN_HARDWARE, texts.HIDDEN_NAME, texts.USER_WORD, texts.FOLDER_WORD)


def new_file(folder, when: float):
    """A new, empty report file: ``health-report-<date>-<time>.html``, with -2, -3… when that name exists. Never opens
    an existing file for writing. Returns (path, open file)."""
    folder.mkdir(parents=True, exist_ok=True)
    stem = time.strftime('health-report-%Y-%m-%d-%H%M%S', time.localtime(when))
    for number in range(1, 1000):
        path = folder / (f'{stem}.html' if number == 1 else f'{stem}-{number}.html')
        try:
            return path, open(path, 'x', encoding='utf-8', newline='\n')
        except FileExistsError:
            continue
    raise FileExistsError(str(folder))


def export(report: Report, system=None, folder=None, names=()) -> 'Path':
    """Write the report as one HTML file in a new file of the reports folder and return its path."""
    from . import render
    folder = folder or paths.reports_dir()
    document = render.document(report, masker_for(report, system, names))
    path, handle = new_file(folder, report.when)
    with handle:
        handle.write(document)
    return path
