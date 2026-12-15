"""The Battery page: the verdict large at the top left with Refresh (the one primary button) at the top right, then a
report table: health against its healthy range (with a range strip), charge cycles, charge now and time left (plain
numbers, not judged), each with its detail line; an inline "Limited:" note when the health could not be read. Reading
runs as a background job (``ctx.jobs``) each time the page is shown and on Refresh, so the charge is fresh. Nothing is
changed; the first reading of each day is saved in the history.

States: loading (title + thin bar, first reading only), result, no battery (a calm, neutral fact: a desktop has
nothing to check), error (critical shape + what to do + "Try again"). Nothing keeps a colour: icons, badges and the
strip paint with the active mode, so a light/dark switch needs no slot.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from core import theme
from core.jobs import DONE
from core.verdict import Status, word as status_word
from core.widgets import Icon, LimitedNote, VerdictHeader, button, label, scrolling_page

from . import logic, texts
from .report import ReportTable

TOOL = 'battery'
BAR_WIDTH = 420                     # px: the thin progress bar of the loading state
CALM_ICON = 32                      # px: the battery shape of the "no battery" state


def _bar() -> QProgressBar:
    bar = QProgressBar()
    bar.setProperty('role', 'progress')
    bar.setRange(0, 0)
    bar.setTextVisible(False)
    bar.setMaximumWidth(BAR_WIDTH)
    return bar


class BatteryPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.report: logic.Report | None = None
        self.failed = False
        self.rows: dict = {}             # key → the row's widgets (logic.Row.key)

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
        self.refresh_button = button(texts.REFRESH, 'primary', on_click=self.refresh)
        self.header.add_action(self.refresh_button)
        self.header.hide()
        outer.addWidget(self.header)
        self.busy = _bar()
        self.busy.hide()
        outer.addWidget(self.busy)

        # A computer without a battery: a calm fact (neutral shape, plain title, one sentence), not a status.
        self.calm = QWidget()
        calm = QHBoxLayout(self.calm)
        calm.setContentsMargins(0, 0, 0, 0)
        calm.setSpacing(theme.SPACE[4])
        self.calm_icon = Icon('battery-medium', 'ink_muted', CALM_ICON)
        calm.addWidget(self.calm_icon, 0, Qt.AlignmentFlag.AlignTop)
        words = QVBoxLayout()
        words.setSpacing(theme.SPACE[2])
        self.calm_title = label(texts.NO_BATTERY, 'title', wrap=True)
        self.calm_text = label(texts.NO_BATTERY_NOTE, wrap=True, selectable=True)
        self.calm_meta = label('', 'small')
        for widget in (self.calm_title, self.calm_text, self.calm_meta):
            words.addWidget(widget)
        calm.addLayout(words, 1)
        self.calm.hide()
        outer.addWidget(self.calm)

        self.body = QWidget()
        col = QVBoxLayout(self.body)
        col.setContentsMargins(0, theme.SPACE[3], 0, 0)
        col.setSpacing(theme.SPACE[2])
        self.table = ReportTable(list(texts.HEADERS.values()))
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
        first = self.report is None and not self.failed
        self.refresh_button.setEnabled(not busy)
        self.loading.setVisible(busy and first)
        self.busy.setVisible(busy and not first and not self.calm.isVisibleTo(self))

    # ----- window thread -----

    def _finished(self, report):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and report is not None:
            self.show_report(report)

    def show_problem(self, detail: str):
        """The error state: critical shape, what went wrong, what to do, and "Try again"."""
        self._busy(False)
        self.failed = True
        self.header.set_verdict(Status.CRITICAL, texts.FAILED_TITLE, texts.FAILED_WHAT.format(detail=detail))
        self.refresh_button.setText(texts.TRY_AGAIN)
        self.header.show()
        self.body.hide()
        self.calm.hide()
        self.setAccessibleDescription(f'{status_word(Status.CRITICAL)}. {texts.FAILED_TITLE}')

    def show_report(self, report: logic.Report):
        self.report, self.failed = report, False
        self.loading.hide()
        self.refresh_button.setText(texts.REFRESH)
        meta = ' '.join(p for p in (report.checked, report.not_saved) if p)
        if report.no_battery:
            self.header.hide()
            self.body.hide()
            self.calm_meta.setText(meta)
            self.calm_meta.setVisible(bool(meta))
            self.calm.show()
            self.setAccessibleDescription(f'{texts.NO_BATTERY} {texts.NO_BATTERY_NOTE}')
            return
        self.calm.hide()
        summary = report.note if not report.rows else ''      # nothing to list: the reason goes under the verdict
        self.header.set_verdict(report.verdict.status, report.verdict.text, summary, meta)
        self.header.show()
        self.table.clear()
        self.rows = {row.key: self.table.add_row(row.status, row.name, row.value, row.healthy, (row.detail,),
                                                 row.scale, '' if row.status == Status.GOOD else row.detail)
                     for row in report.rows}
        self.limited.set_text(report.note if report.rows else '')
        self.limited.setVisible(bool(report.rows and report.note))
        self.body.setVisible(bool(report.rows))
        self._fit()
        self.setAccessibleDescription(f'{status_word(report.verdict.status)}. {report.verdict.text} {report.note}')

    # ----- narrow windows drop table columns instead of squeezing them -----

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        self.table.fit(self.width() - 2 * theme.SIZE['page_margin'])
