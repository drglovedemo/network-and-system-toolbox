"""The Disk health page: the verdict for all drives at the top left with "Check again" (the one primary button) at the
top right, then one report per drive: its name and kind, a table of checks (the drive's own check, temperature,
lifespan used, spare space, bad sectors, data errors; each against its healthy range, with a range strip where the
reading has a scale), an inline "Limited:" note when only part of the drive could be read, and the numbers that are
not judged. The check runs as a background job (``ctx.jobs``) when the page is first shown and on Check again; each
check is saved in the history.

States: loading (title + thin bar, first check only), result, error (critical shape + what to do + "Try again").
Nothing here keeps a colour: badges and strips paint with the active mode, so a light/dark switch needs no slot.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.jobs import DONE
from core.verdict import Status, word as status_word
from core.widgets import LimitedNote, VerdictHeader, button, label, scrolling_page, tabular

from . import logic, texts
from .report import ReportTable

TOOL = 'disk_health'
BAR_WIDTH = 420                     # px: the thin progress bar of the loading state


def _bar() -> QProgressBar:
    bar = QProgressBar()
    bar.setProperty('role', 'progress')
    bar.setRange(0, 0)                  # "busy": how long the drives take is not known
    bar.setTextVisible(False)
    bar.setMaximumWidth(BAR_WIDTH)
    return bar


class DriveBlock(QWidget):
    """One drive: name + kind, its report table, the Limited note, the numbers that are not judged."""

    def __init__(self, drive: logic.DriveReport, parent=None):
        super().__init__(parent)
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        head = QHBoxLayout()
        head.setSpacing(theme.SPACE[3])
        self.name = label(drive.name, 'section', selectable=True)
        self.kind = label(drive.description, 'dim', selectable=True)
        head.addWidget(self.name, 0, Qt.AlignmentFlag.AlignBottom)
        head.addWidget(self.kind, 1, Qt.AlignmentFlag.AlignBottom)
        col.addLayout(head)
        self.table = ReportTable(list(texts.HEADERS.values()))
        for check in drive.checks:
            self.table.add_row(check.status, check.name, check.result, check.healthy, check.reasons, check.scale,
                               ' '.join(check.reasons))
        col.addWidget(self.table)
        self.limited = LimitedNote(drive.limited)
        self.limited.setVisible(bool(drive.limited))
        col.addWidget(self.limited)
        facts = texts.SEPARATOR.join(p for p in (drive.facts, drive.saved) if p)
        self.facts = tabular(label(facts, 'small', wrap=True, selectable=True))
        self.facts.setVisible(bool(facts))
        col.addWidget(self.facts)


class DiskHealthPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.snapshot: logic.Snapshot | None = None
        self.failed = False
        self._loaded = False

        outer = scrolling_page(self)
        self.loading = QWidget()
        load = QVBoxLayout(self.loading)
        load.setContentsMargins(0, 0, 0, 0)
        load.setSpacing(theme.SPACE[3])
        load.addWidget(label(texts.WORKING, 'title'))
        load.addWidget(_bar())
        self.loading.hide()
        outer.addWidget(self.loading)

        self.header = VerdictHeader()
        # The shared header caps its height at one line (size policy Maximum): a long verdict in a narrow window
        # would be cut. Until core/widgets.py changes, let it grow.
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.check_button = button(texts.CHECK, 'primary', on_click=self.check)
        self.header.add_action(self.check_button)
        self.header.hide()
        outer.addWidget(self.header)
        self.busy = _bar()                  # a later check: the result stays, a thin bar says it is busy
        self.busy.hide()
        outer.addWidget(self.busy)

        self.drives = QWidget()
        self.list = QVBoxLayout(self.drives)
        self.list.setContentsMargins(0, theme.SPACE[3], 0, 0)
        self.list.setSpacing(theme.SPACE[6])
        outer.addWidget(self.drives)
        outer.addStretch(1)
        self.blocks: list[DriveBlock] = []

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded:                    # nothing slow before the window is up: the first check starts here
            self._loaded = True
            self.check()

    def check(self):
        if self.job is not None and self.job.active:
            return
        self._busy(True)
        system, settings = self.ctx.platform, self.ctx.settings

        def work(job):
            days = float(settings.get('history_days', 365)) if settings is not None else 365.0
            return logic.read(system, keep_days=days, cancel=job.token)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self.show_problem)
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    def _busy(self, busy: bool):
        first = self.snapshot is None and not self.failed
        self.check_button.setEnabled(not busy)
        self.loading.setVisible(busy and first)
        self.busy.setVisible(busy and not first)
        if busy and not first:
            self.header.set_meta(texts.WORKING)

    # ----- window thread -----

    def _finished(self, snapshot):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and snapshot is not None:
            self.show_snapshot(snapshot)
        elif self.snapshot is not None and not self.failed:
            self.header.set_meta(self._meta(self.snapshot))

    def show_problem(self, detail: str):
        """The error state: critical shape, what went wrong, what to do, and "Try again"."""
        self._busy(False)
        self.failed = True
        self.header.set_verdict(Status.CRITICAL, texts.FAILED_TITLE, texts.FAILED_WHAT.format(detail=detail))
        self.check_button.setText(texts.TRY_AGAIN)
        self.header.show()
        self.drives.hide()
        self.setAccessibleDescription(f'{status_word(Status.CRITICAL)}. {texts.FAILED_TITLE}')

    @staticmethod
    def _meta(snapshot: logic.Snapshot) -> str:
        return ' '.join(p for p in (snapshot.checked, snapshot.not_saved) if p)

    def show_snapshot(self, snapshot: logic.Snapshot):
        self.snapshot, self.failed = snapshot, False
        self.check_button.setText(texts.CHECK)
        self.header.set_verdict(snapshot.verdict.status, snapshot.verdict.text, meta=self._meta(snapshot))
        self.header.show()
        self.loading.hide()
        self.setAccessibleDescription(f'{status_word(snapshot.verdict.status)}. {snapshot.verdict.text}')
        for block in self.blocks:
            self.list.removeWidget(block)
            block.deleteLater()
        self.blocks = [DriveBlock(drive) for drive in snapshot.drives]
        for block in self.blocks:
            self.list.addWidget(block)
        self.drives.show()
        self._fit()

    # ----- narrow windows drop table columns instead of squeezing them -----

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        width = self.width() - 2 * theme.SIZE['page_margin']
        for block in self.blocks:
            block.table.fit(width)
