"""The Wi-Fi page: Scan button, the verdict and what to do, rows for signal / channel / link speed / networks nearby,
and after a scan a table of the channels in use around you. The link is read on a ``Ticker`` every few seconds while
the page is visible; the scan is one background job (``ctx.jobs``) that runs only when Scan is clicked. Nothing is
saved.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QGridLayout, QHBoxLayout, QHeaderView, QProgressBar,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core.jobs import DONE, Ticker
from core.verdict import Status, label as status_label
from core.widgets import scrolling_page, StatusBadge, button, label, line, restyle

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
        self._row_widgets: dict[str, tuple] = {}

        outer = scrolling_page(self)            # a short window scrolls the page instead of cutting the verdict off
        outer.addWidget(label(texts.INTRO, 'dim', wrap=True))

        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.scan_button = button(texts.SCAN, 'primary', on_click=self.start_scan)
        self.progress = QProgressBar()
        self.progress.setProperty('role', 'progress')
        self.progress.setRange(0, 0)                        # "busy": about 5 seconds
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(160)
        self.progress.hide()
        self.message = label(role='dim')
        controls.addWidget(self.scan_button)
        controls.addWidget(self.progress)
        controls.addWidget(self.message, 1)
        outer.addLayout(controls)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label(role='verdict', wrap=True, selectable=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.advice = label(role='dim', wrap=True, selectable=True)
        outer.addWidget(self.advice)
        self.problem = label(role='error', wrap=True, selectable=True)          # the 5-s reading failed
        outer.addWidget(self.problem)
        self.scan_problem = label(role='error', wrap=True, selectable=True)     # the scan failed (stays until the next)
        outer.addWidget(self.scan_problem)
        for widget in (self.status, self.verdict, self.advice, self.problem, self.scan_problem):
            widget.hide()
        outer.addWidget(line())

        body = QWidget()
        lower = QVBoxLayout(body)
        lower.setContentsMargins(0, 4, 0, 0)
        lower.setSpacing(12)
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(8)
        self.grid.setColumnStretch(2, 1)
        lower.addLayout(self.grid)

        lower.addWidget(label(texts.CHANNELS_HEADING, 'section'))
        self.hint = label(texts.BEFORE_SCAN, 'dim', wrap=True)
        lower.addWidget(self.hint)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([texts.HEADERS[key] for key in COLUMNS])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)     # the page scrolls instead
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.hide()
        lower.addWidget(self.table)
        lower.addStretch(1)
        outer.addWidget(body, 1)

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

    # ----- window thread -----

    def _scanned(self, result):
        self._busy(False)
        if self.job is not None and self.job.state == DONE and result is not None:
            self.scanned = result
            self.scan_key = logic.link_key(result, self.details)
            self._show()

    def apply_reading(self, details):
        self.problem.hide()                 # only a reading problem: a scan problem stays until the next scan
        self.details = details
        if self.scanned is not None and logic.scan_outdated(self.scan_key, details):
            self.scanned = self.scan_key = None     # the link moved to another channel or band: the scan no longer fits
            self.message.setText(texts.SCAN_OUTDATED)
        self._show()

    def show_problem(self, message: str, where=None):
        where = where if where is not None else self.problem
        if where is self.scan_problem:
            self._busy(False)
        where.setText(message)
        where.show()

    def _show(self):
        if self.details is None:
            return                          # the first reading is on its way; a scan result waits for it
        name = getattr(self.ctx.platform, 'name', '')
        snapshot = self.snapshot = logic.judge(self.details, self.scanned, name)
        self.status.setText(status_label(snapshot.verdict.status))
        restyle(self.status, 'verdict', snapshot.verdict.status.value)
        self.verdict.setText(snapshot.verdict.text)
        self.advice.setText(texts.WHAT_TO_DO.format(advice=snapshot.advice) if snapshot.advice else '')
        self.status.show()
        self.verdict.show()
        self.advice.setVisible(bool(snapshot.advice))
        self.setAccessibleDescription(f'{status_label(snapshot.verdict.status)}. {snapshot.verdict.text}')
        self._fill_rows(snapshot.rows)
        self._fill_channels(snapshot)

    def _fill_rows(self, rows):
        keys = tuple(row.key for row in rows)
        if keys != tuple(self._row_widgets):
            for widgets in self._row_widgets.values():
                for widget in widgets:
                    self.grid.removeWidget(widget)
                    widget.deleteLater()
            self._row_widgets = {}
            top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
            for number, row in enumerate(rows):
                widgets = (label(texts.NAMES[row.key]), label(selectable=True), label(role='dim', wrap=True,
                                                                                       selectable=True),
                           StatusBadge(), label(role='dim', wrap=True))
                first = 2 * number
                for column, widget in enumerate(widgets[:3]):
                    self.grid.addWidget(widget, first, column, Qt.AlignmentFlag.AlignTop)
                self.grid.addWidget(widgets[3], first, 3, top)
                self.grid.addWidget(widgets[4], first + 1, 0, 1, 4)
                self._row_widgets[row.key] = widgets
        for row in rows:
            _, value, detail, badge, reason = self._row_widgets[row.key]
            value.setText(row.value)
            detail.setText(row.detail)
            badge.setVisible(row.verdict is not None)
            if row.verdict is not None:
                badge.set_status(row.verdict.status, row.verdict.text)
            reason.setText(row.verdict.text if row.verdict else '')
            reason.setVisible(row.verdict is not None and row.verdict.status != Status.GOOD)

    def _fill_channels(self, snapshot: logic.Snapshot):
        channels = snapshot.channels
        scanned = isinstance(self.scanned, tuple)
        self.hint.setText(texts.NOTHING_HEARD if scanned else texts.BEFORE_SCAN)
        # Before a scan: how to start one. A scan that could not see anything: its reason is on the Channel row.
        self.hint.setVisible(not channels and (self.scanned is None or scanned))
        self.table.setVisible(bool(channels))
        self.table.setRowCount(len(channels))
        for number, row in enumerate(channels):
            note = logic.channel_note(row)
            cells = (texts.BAND.format(band=row.band), row.channel, row.others, logic.strength_words(row.strongest), note)
            for column, value in enumerate(cells):
                item = QTableWidgetItem()
                item.setData(Qt.ItemDataRole.DisplayRole, value)
                if row.yours:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self.table.setItem(number, column, item)
        for column in range(len(COLUMNS)):
            self.table.resizeColumnToContents(column)
        rows = sum(self.table.rowHeight(number) for number in range(len(channels)))
        self.table.setFixedHeight(self.table.horizontalHeader().sizeHint().height() + rows + 2 * self.table.frameWidth())
