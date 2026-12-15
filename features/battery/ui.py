"""The Battery page: the verdict large at the top left with Refresh (the one primary button) at the top right, then a
report table: health against its healthy range (with a range strip), charge cycles, charge now and time left (plain
numbers, not judged), each with its detail line; an inline "Limited:" note when the health could not be read. Reading
runs as a background job (``ctx.jobs``) each time the page is shown and on Refresh, so the charge is fresh. Nothing is
changed; the first reading of each day is saved in the history.

States (``core.widgets.PageState``): loading (title + thin bar, first reading only), result, no battery (the plain
empty state: a desktop has nothing to check; a calm fact, not a problem), error (critical shape + what to do + "Try
again"). Nothing keeps a colour: badges and the strip paint with the active mode, so a light/dark switch needs no
slot.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.jobs import DONE
from core.verdict import Status, word as status_word
from core.widgets import (LimitedNote, PageState, ReportTable, VerdictHeader, button, scrolling_page,
                          split_verdict)

from . import logic, texts

TOOL = 'battery'
BAR_WIDTH = 420                     # px: the thin bar under the verdict while a later reading runs


class BatteryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.report: logic.Report | None = None
        self.failed = False
        self.rows: dict = {}             # key → the row's widgets (logic.Row.key → core.widgets.ReportRow)

        outer = scrolling_page(self)
        self.state = PageState()        # loading (first reading), no battery (empty), error
        self.try_button = button(texts.TRY_AGAIN, 'primary', on_click=self.refresh)
        outer.addWidget(self.state)

        self.header = VerdictHeader()
        self.refresh_button = button(texts.REFRESH, 'primary', on_click=self.refresh)
        self.header.add_action(self.refresh_button)
        self.header.hide()
        outer.addWidget(self.header)
        self.busy = QProgressBar()
        self.busy.setProperty('role', 'progress')
        self.busy.setRange(0, 0)
        self.busy.setTextVisible(False)
        self.busy.setMaximumWidth(BAR_WIDTH)
        self.busy.hide()
        outer.addWidget(self.busy)

        self.body = QWidget()
        col = QVBoxLayout(self.body)
        col.setContentsMargins(0, theme.SPACE[3], 0, 0)
        col.setSpacing(theme.SPACE[2])
        self.table = ReportTable(list(texts.HEADERS.values()))
        # The shared table picks its columns from its own width; its width must not follow its content, or hiding a
        # column changes the width again and the two chase each other (stack overflow). TODO: drop when core fixes it.
        self.table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        col.addWidget(self.table)
        self.limited = LimitedNote()
        self.limited.hide()
        col.addWidget(self.limited)
        self.body.hide()
        outer.addWidget(self.body)
        outer.addStretch(1)

    # ----- reading -----

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()                  # nothing slow before the window is up; the charge is fresh on each visit

    def refresh(self):
        if self.job is not None and self.job.active:
            return
        self._busy(True)
        system, settings = self.ctx.platform, self.ctx.settings

        def work(job):
            days = float(settings.get('history_days', 365)) if settings is not None else 365.0
            return logic.read(system, keep_days=days)
        self.job = self.ctx.jobs.submit(texts.WORKING, TOOL, work, start=False)
        self.job.finished.connect(self._finished)
        self.job.failed.connect(self.show_problem)
        self.job.start()

    def stop(self):
        """Called by the window when it closes."""
        if self.job is not None:
            self.job.cancel()

    def _busy(self, busy: bool):
        shown = self.report is not None and not self.report.no_battery
        self.refresh_button.setEnabled(not busy)
        self.try_button.setEnabled(not busy)
        if busy and not shown and self.state.kind != 'empty':
            self.state.loading(texts.WORKING)
        self.busy.setVisible(busy and shown)

    # ----- window thread -----

    def _finished(self, report):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and report is not None:
            self.show_report(report)
        elif self.state.kind == 'loading':
            self.state.clear()

    def show_problem(self, detail: str):
        """The error state: critical shape, what went wrong, what to do, and "Try again"."""
        self._busy(False)
        self.failed, self.report = True, None
        self.state.error(texts.FAILED_TITLE, texts.FAILED_WHAT.format(detail=detail), self.try_button)
        self.header.hide()
        self.body.hide()
        self.setAccessibleDescription(f'{status_word(Status.CRITICAL)}. {texts.FAILED_TITLE}')

    def show_report(self, report: logic.Report):
        self.report, self.failed = report, False
        meta = ' '.join(p for p in (report.checked, report.not_saved) if p)
        if report.no_battery:
            self.header.hide()
            self.body.hide()
            self.state.empty(texts.NO_BATTERY, texts.NO_BATTERY_NOTE)
            self.setAccessibleDescription(f'{texts.NO_BATTERY} {texts.NO_BATTERY_NOTE}')
            return
        self.state.clear()
        headline, rest = split_verdict(report.verdict.text)
        if not report.rows and report.note:                   # nothing to list: the reason goes under the verdict
            rest = f'{rest} {report.note}'.strip()
        self.header.set_verdict(report.verdict.status, headline, rest, meta)
        self.header.show()
        self.table.clear()
        self.rows = {row.key: self.table.add_row(row.status, row.name, row.value, row.healthy, (row.detail,),
                                                 row.scale, '' if row.status == Status.GOOD else row.detail)
                     for row in report.rows}
        self.limited.set_text(report.note if report.rows else '')
        self.limited.setVisible(bool(report.rows and report.note))
        self.body.setVisible(bool(report.rows))
        self.setAccessibleDescription(f'{status_word(report.verdict.status)}. {report.verdict.text} {report.note}')
