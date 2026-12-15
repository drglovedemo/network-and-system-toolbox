"""The Wi-Fi page: the verdict and what to do at the top left with the Scan button at the top right, a report table of
the link (signal on its range strip: healthy from ``SIGNAL_WEAK`` %, the shared limit; channel, link speed, networks
nearby) and, after a scan, a table of the channels in use around you. The link is read on a ``Ticker`` every few
seconds while the page is visible; the scan is one background job (``ctx.jobs``) that runs only when Scan is clicked.
Nothing is saved; network names and hardware addresses are never read. Colours come only from the style sheet and the
shared widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QProgressBar, QSizePolicy, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from core import theme
from core.jobs import DONE, Ticker
from core.verdict import Scale, Status
from core.widgets import (Icon, PageState, ReportTable, VerdictHeader, button, label, scrolling_page, split_verdict,
                          tidy_table)

from . import logic, texts

TOOL = 'wifi'
COLUMNS = ('band', 'channel', 'others', 'strongest', 'note')


class WifiPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.job = None
        self.details = None                 # the latest link reading (None until the first one)
        self.scanned = None                 # the last scan (None until Scan is clicked)
        self.scan_key = None                # (channel, band) the scan was made on (logic.link_key)
        self.snapshot: logic.Snapshot | None = None
        self._failed = False                # the last link reading failed (the header says so)

        outer = scrolling_page(self)            # a short window scrolls the page instead of cutting the verdict off
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[5])
        states = QVBoxLayout()
        states.setSpacing(theme.SPACE[2])

        self.state = PageState()                            # loading until the first reading; a reading that failed
        self.state.loading(texts.READING)
        states.addWidget(self.state)

        # The verdict (or a reading that failed: critical shape + what went wrong) and what to do
        self.header = VerdictHeader()
        self.verdict = self.header.sentence
        self.status = self.header.icon
        self.header.hide()
        states.addWidget(self.header)
        self.advice = label(wrap=True, selectable=True)
        self.advice.setContentsMargins(theme.SIZE['icon_verdict'] + theme.SPACE[3], 0, 0, 0)   # under the sentence
        self.advice.hide()
        states.addWidget(self.advice)
        top.addLayout(states, 1)
        self.scan_button = button(texts.SCAN, 'primary', on_click=self.start_scan, icon='wifi')
        top.addWidget(self.scan_button, 0, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(top)

        # The link: Status | Reading | Result | Healthy range | Where it sits
        self.outer = outer
        self.report = self._new_report()
        self.report.hide()
        outer.addSpacing(theme.SPACE[3])
        outer.addWidget(self.report)
        self._shown_rows = None

        # Channels nearby: before a scan, how to start one; while scanning, a thin bar
        outer.addWidget(label(texts.CHANNELS_HEADING, 'section'))
        self.hint = label(texts.BEFORE_SCAN, wrap=True)
        outer.addWidget(self.hint)
        busy = QHBoxLayout()
        busy.setSpacing(theme.SPACE[3])
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": about 5 seconds
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(theme.SIZE['range'])
        self.progress.hide()
        self.message = label(role='small', wrap=True)
        self.message.hide()
        busy.addWidget(self.progress, 0, Qt.AlignmentFlag.AlignVCenter)
        busy.addWidget(self.message, 1)
        outer.addLayout(busy)
        self.scan_problem_row = QWidget()                   # the scan failed (stays until the next scan)
        row = QHBoxLayout(self.scan_problem_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.SPACE[2])
        row.addWidget(Icon(theme.STATUS['critical']['icon'], 'status.critical'), 0, Qt.AlignmentFlag.AlignTop)
        self.scan_problem = label(role='error', wrap=True, selectable=True)
        row.addWidget(self.scan_problem, 1)
        self.scan_problem_row.hide()
        outer.addWidget(self.scan_problem_row)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        tidy_table(self.table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)     # the page scrolls instead
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.hide()
        outer.addWidget(self.table)
        outer.addStretch(1)
        self.intro = label(texts.INTRO, 'hint', wrap=True)  # what is read and what never is: a footnote, like a report
        outer.addWidget(self.intro)

        self.ticker = Ticker(self._read, logic.INTERVAL, parent=self)
        self.ticker.ticked.connect(self.apply_reading)
        self.ticker.failed.connect(lambda message: self.show_problem(texts.READ_FAILED.format(detail=message)))

    # ----- runs on the ticker's thread -----

    clock = staticmethod(time.monotonic)    # tests put a fake clock on the page

    def _read(self):
        began = self.clock()
        try:
            return logic.read(self.ctx.platform)
        finally:                            # a slow reading (a Mac) spaces the next ones out
            self.ticker.interval = logic.next_interval(self.clock() - began)

    # ----- the ticker runs only while the page is visible -----

    def showEvent(self, event):
        super().showEvent(event)
        self.ticker.start()

    def hideEvent(self, event):
        self.ticker.stop()
        super().hideEvent(event)

    def stop(self):
        """Called by the window when it closes."""
        self.ticker.stop()
        if self.job is not None:
            self.job.cancel()

    # ----- the scan (only on a click) -----

    def start_scan(self):
        if self.job is not None and self.job.active:
            return
        self.scan_problem_row.hide()
        self.scan_problem.hide()
        self._busy(True)
        self.job = self.ctx.jobs.submit(texts.SCANNING, TOOL, lambda job: logic.scan(self.ctx.platform), start=False)
        self.job.finished.connect(self._scanned)
        self.job.failed.connect(lambda message: self.show_problem(texts.SCAN_FAILED.format(detail=message),
                                                                  self.scan_problem))
        self.job.start()

    def _busy(self, busy: bool):
        self.scan_button.setEnabled(not busy)
        self.progress.setVisible(busy)
        self.message.setText(texts.SCANNING if busy else '')
        self.message.setVisible(busy)
        if busy:
            self.hint.hide()

    # ----- window thread -----

    def _scanned(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.scanned = result
            self.scan_key = logic.link_key(result, self.details)
        self._show()

    def apply_reading(self, details):
        self._failed = False                # only a reading problem: a scan problem stays until the next scan
        self.details = details
        if self.scanned is not None and logic.scan_outdated(self.scan_key, details):
            self.scanned = self.scan_key = None     # the link moved to another channel or band: the scan no longer fits
            self.message.setText(texts.SCAN_OUTDATED)
            self.message.show()
        self._show()

    def show_problem(self, message: str, where=None):
        if where is self.scan_problem:      # the scan failed: said in the Channels part
            self._busy(False)
            self.scan_problem.setText(message)
            self.scan_problem.show()
            self.scan_problem_row.show()
            self._fill_channels()
            return
        self._failed = True                 # the link reading failed: said until the next reading
        self.header.hide()
        self.advice.hide()
        self.report.hide()
        self.state.error(*split_verdict(message))
        self.setAccessibleDescription(self.state.accessibleName())

    def _show(self):
        if self.details is None:
            self._fill_channels()
            return                          # the first reading is on its way; a scan result waits for it
        name = getattr(self.ctx.platform, 'name', '')
        snapshot = self.snapshot = logic.judge(self.details, self.scanned, name)
        self.state.clear()
        self.header.set_verdict(snapshot.verdict.status, *split_verdict(snapshot.verdict.text))
        self.header.show()
        self.advice.setText(texts.WHAT_TO_DO.format(advice=snapshot.advice) if snapshot.advice else '')
        self.advice.setVisible(bool(snapshot.advice))
        self.setAccessibleDescription(f'{self.header.accessibleName()} {self.advice.text()}'.strip())
        self._fill_rows(snapshot.rows)
        self._fill_channels(snapshot)

    @staticmethod
    def _new_report() -> ReportTable:
        table = ReportTable((texts.HEAD_STATUS, texts.HEAD_READING, texts.HEAD_RESULT, texts.HEAD_RANGE,
                            texts.HEAD_WHERE))
        # The page decides the width, not the table's columns: core ReportTable hides columns by its own width, and a
        # minimum width that follows those columns can flip it back and forth for ever (reported to the groundwork).
        table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        return table

    def _fill_rows(self, rows):
        if rows == self._shown_rows:                        # the same reading again: nothing to redraw
            self.report.show()
            return
        self._shown_rows = rows
        old, self.report = self.report, self._new_report()  # a fresh table: the old rows go at once, none linger
        self.outer.replaceWidget(old, self.report)
        old.hide()
        old.deleteLater()
        healthy = texts.HEALTHY_SIGNAL.format(signal=logic.SIGNAL_WEAK)
        for row in rows:
            status = row.verdict.status if row.verdict else None
            judged = row.verdict is not None and status != Status.GOOD
            scale = None
            if row.key == logic.SIGNAL and row.number is not None:      # only the signal has a healthy range
                scale = Scale(0, 100, logic.SIGNAL_WEAK, 100, texts.PERCENT.format(signal=0),
                              texts.PERCENT.format(signal=100), row.number, row.value, ' %')
            self.report.add_row(status, texts.NAMES[row.key], row.value, healthy if scale else '',
                                reasons=(row.verdict.text if judged else '', row.detail), scale=scale,
                                badge_reason=row.verdict.text if row.verdict else '')
        self.report.show()

    def _fill_channels(self, snapshot: logic.Snapshot | None = None):
        channels = snapshot.channels if snapshot is not None else ()
        scanned = isinstance(self.scanned, tuple)
        busy = self.progress.isVisible()
        self.hint.setText(texts.NOTHING_HEARD if scanned else texts.BEFORE_SCAN)
        # Before a scan: how to start one. A scan that could not see anything: its reason is on the Channel row.
        self.hint.setVisible(not busy and not channels and (self.scanned is None or scanned)
                             and self.scan_problem_row.isHidden())
        self.table.setVisible(bool(channels))
        self.table.setRowCount(len(channels))
        number_font = theme.ui_font('table', tabular=True)
        for number, row in enumerate(channels):
            note = logic.channel_note(row)
            cells = (texts.BAND.format(band=row.band), row.channel, row.others, logic.strength_words(row.strongest), note)
            for column, value in enumerate(cells):
                item = QTableWidgetItem()
                item.setData(Qt.ItemDataRole.DisplayRole, value)
                font = QFont(item.font() if column in (0, 4) else number_font)     # a copy: bold stays on this row
                if row.yours:
                    font.setWeight(QFont.Weight.DemiBold)
                item.setFont(font)
                self.table.setItem(number, column, item)
        for column in range(len(COLUMNS)):
            self.table.resizeColumnToContents(column)
        rows = sum(self.table.rowHeight(number) for number in range(len(channels)))
        self.table.setFixedHeight(self.table.horizontalHeader().sizeHint().height() + rows + 2 * self.table.frameWidth())
