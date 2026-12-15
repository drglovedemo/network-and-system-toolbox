"""The Wi-Fi page: the verdict and what to do at the top left with the Scan button at the top right, a report table of
the link (signal on its range strip: healthy from ``SIGNAL_WEAK`` %, the shared limit; channel, link speed, networks
nearby) and, after a scan, a table of the channels in use around you. The link is read on a ``Ticker`` every few
seconds while the page is visible; the scan is one background job (``ctx.jobs``) that runs only when Scan is clicked.
Nothing is saved; network names and hardware addresses are never read. Colours come only from the style sheet and the
shared widgets (DESIGN.md), so a light / dark switch needs nothing here.
"""
from __future__ import annotations

import re
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractItemView, QGridLayout, QHBoxLayout, QProgressBar, QSizePolicy, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from core import theme
from core.jobs import DONE, Ticker
from core.verdict import Status
from core.widgets import (Icon, RangeStrip, StatusBadge, VerdictHeader, button, label, rule, scrolling_page, tabular,
                          tidy_table)

from . import logic, texts

TOOL = 'wifi'
COLUMNS = ('band', 'channel', 'others', 'strongest', 'note')
NARROW = 640                # px of page width: below this the range strip steps aside (the % and its badge stay)
_SENTENCE_END = re.compile(r'(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡“(])')
LONG_VERDICT = 64           # characters: a longer first sentence is cut at its colon ("…: the details")


def split_verdict(text: str) -> tuple[str, str]:
    """The first sentence is the verdict line; the rest (more sentences, or the details in brackets) goes under it as
    the summary. A long first sentence is cut at its colon. Nothing inside brackets counts."""
    def outside(words: str, at: int) -> bool:
        return words[:at].count('(') == words[:at].count(')')
    first, rest = text, ''
    for end in _SENTENCE_END.finditer(text):
        if outside(text, end.start()):
            first, rest = text[:end.start()], text[end.end():]
            break
    if len(first) > LONG_VERDICT:
        at = first.find(': ')
        while at != -1 and not outside(first, at):
            at = first.find(': ', at + 1)
        if at != -1:
            tail = first[at + 2:]
            rest = ' '.join(part for part in (tail[:1].upper() + tail[1:], rest) if part)
            first = first[:at] + '.'
    return first, rest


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
        self._rows: dict[str, tuple] = {}
        self._failed = False                # the last link reading failed (the header says so)

        outer = scrolling_page(self)            # a short window scrolls the page instead of cutting the verdict off
        top = QHBoxLayout()
        top.setSpacing(theme.SPACE[5])
        states = QVBoxLayout()
        states.setSpacing(theme.SPACE[2])

        # Loading: until the first reading is in
        self.loading = QWidget()
        col = QVBoxLayout(self.loading)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(theme.SPACE[2])
        col.addWidget(label(texts.READING, 'title'))
        bar = QProgressBar()
        bar.setProperty('role', 'progress')
        bar.setRange(0, 0)
        bar.setTextVisible(False)
        bar.setMaximumWidth(theme.SIZE['range'] * 2)
        col.addWidget(bar)
        states.addWidget(self.loading)

        # The verdict (or a reading that failed: critical shape + what went wrong) and what to do
        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)  # a long verdict wraps whole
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

        # The link: Status | Reading | Result | Healthy range | Details
        self.report = QWidget()
        self.grid = QGridLayout(self.report)
        self.grid.setContentsMargins(0, theme.SPACE[3], 0, 0)
        self.grid.setHorizontalSpacing(theme.SPACE[5])
        self.grid.setVerticalSpacing(theme.SPACE[2])
        self.grid.setColumnStretch(4, 1)
        self._range_head = label(texts.HEAD_RANGE, 'head')
        heads = (texts.HEAD_STATUS, texts.HEAD_READING, texts.HEAD_RESULT, None, texts.HEAD_DETAILS)
        for column, text in enumerate(heads):
            self.grid.addWidget(self._range_head if text is None else label(text, 'head'), 0, column)
        self.grid.addWidget(rule(strong=True), 1, 0, 1, len(heads))
        self.report.hide()
        outer.addWidget(self.report)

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
        self._failed = True                 # the link reading failed: the header says so until the next reading
        sentence, summary = split_verdict(message)
        self.loading.hide()
        self.header.set_verdict(Status.CRITICAL, sentence, summary)
        self.header.show()
        self.advice.hide()
        self.setAccessibleDescription(self.header.accessibleName())

    def _show(self):
        if self.details is None:
            self._fill_channels()
            return                          # the first reading is on its way; a scan result waits for it
        name = getattr(self.ctx.platform, 'name', '')
        snapshot = self.snapshot = logic.judge(self.details, self.scanned, name)
        self.loading.hide()
        sentence, summary = split_verdict(snapshot.verdict.text)
        self.header.set_verdict(snapshot.verdict.status, sentence, summary)
        self.header.show()
        self.advice.setText(texts.WHAT_TO_DO.format(advice=snapshot.advice) if snapshot.advice else '')
        self.advice.setVisible(bool(snapshot.advice))
        self.setAccessibleDescription(f'{self.header.accessibleName()} {self.advice.text()}'.strip())
        self._fill_rows(snapshot.rows)
        self._fill_channels(snapshot)

    def _fill_rows(self, rows):
        keys = tuple(row.key for row in rows)
        if keys != tuple(self._rows):
            for widgets in self._rows.values():
                for widget in widgets:
                    self.grid.removeWidget(widget)
                    widget.hide()
                    widget.deleteLater()
            self._rows = {}
            top = Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
            for number, row in enumerate(rows):
                place = 2 + 2 * number
                badge = StatusBadge()
                name = QWidget()
                inside = QVBoxLayout(name)
                inside.setContentsMargins(0, 0, 0, 0)
                inside.setSpacing(2)
                inside.addWidget(label(texts.NAMES[row.key], 'cell'))
                reason = label(role='small', wrap=True)
                inside.addWidget(reason)
                inside.addStretch(1)
                value = tabular(label(role='cell', selectable=True))
                strip = QWidget()                           # only the signal has a healthy range
                if row.key == logic.SIGNAL:
                    strip = RangeStrip(0, 100, logic.SIGNAL_WEAK, 100, texts.PERCENT.format(signal=0),
                                       texts.PERCENT.format(signal=100),
                                       healthy_text=texts.HEALTHY_SIGNAL.format(signal=logic.SIGNAL_WEAK))
                detail = label(role='small', wrap=True, selectable=True)
                detail.setAlignment(top)
                self.grid.addWidget(badge, place, 0, top)
                self.grid.addWidget(name, place, 1)         # wrapping text: no alignment, or Qt cuts its height
                self.grid.addWidget(value, place, 2, top)
                self.grid.addWidget(strip, place, 3, top)
                self.grid.addWidget(detail, place, 4)
                line = rule()
                self.grid.addWidget(line, place + 1, 0, 1, 5)
                self._rows[row.key] = (badge, name, reason, value, strip, detail, line)
        for row in rows:
            badge, _, reason, value, strip, detail, _ = self._rows[row.key]
            value.setText(row.value)
            detail.setText(row.detail)
            badge.setVisible(row.verdict is not None)
            if row.verdict is not None:
                badge.set_status(row.verdict.status, row.verdict.text)
            reason.setText(row.verdict.text if row.verdict else '')
            reason.setVisible(row.verdict is not None and row.verdict.status != Status.GOOD)
            strip.has_reading = row.number is not None and isinstance(strip, RangeStrip)
            if strip.has_reading:
                strip.set_value(row.number, row.verdict.status if row.verdict else Status.GOOD, row.value)
        self.report.show()
        self._fit()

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

    def _fit(self):
        """A narrow window: the strip steps aside so the table fits (the % and its badge still say it all)."""
        wide = self.width() >= NARROW
        self._range_head.setVisible(wide)
        for widgets in self._rows.values():
            strip = widgets[4]
            strip.setVisible(wide and getattr(strip, 'has_reading', False))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()
