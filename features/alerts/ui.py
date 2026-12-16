"""The Alerts page: the verdict of the watch at the top (with the page's one button), then the last few alerts as a
list. Everything is read from ``ctx.tray`` (``core.alerts``); nothing slow happens here, the page only repaints when
the watch reports. Colours come from the style sheet only."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QWidget

from core.widgets import VerdictHeader, button, label, scrolling_page, tidy_table

from . import enable, logic, texts

COLUMNS = ('when', 'what', 'event')


class _History(QTableWidget):
    """The history as a report table, as tall as its rows so the page scrolls as one."""

    def __init__(self):
        super().__init__(0, len(COLUMNS))
        self.setHorizontalHeaderLabels([texts.HISTORY_HEADERS[key] for key in COLUMNS])
        tidy_table(self)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = self.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

    def fit(self):
        self.setFixedHeight(self.horizontalHeader().height() + sum(self.rowHeight(r) for r in range(self.rowCount()))
                            + 2 * self.frameWidth())


class AlertsPage(QWidget):
    def __init__(self, ctx, parent=None, confirm=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self.tray = getattr(ctx, 'tray', None)
        self.confirm = confirm
        self.action = None
        body = scrolling_page(self)
        self.header = VerdictHeader()
        self.button = button('', 'primary', on_click=self._act)
        self.header.add_action(self.button)
        body.addWidget(self.header)
        body.addWidget(label(texts.HISTORY_HEADING, 'section'))
        self.table = _History()
        body.addWidget(self.table)
        self.empty = label(texts.HISTORY_EMPTY, 'dim', wrap=True)
        body.addWidget(self.empty)
        clear_row = QHBoxLayout()
        self.clear = button(texts.CLEAR, on_click=self._clear)
        clear_row.addWidget(self.clear)
        clear_row.addStretch(1)
        body.addLayout(clear_row)
        body.addStretch(1)
        if self.tray is not None:
            self.tray.changed.connect(self.refresh)
            self.tray.monitor.alerted.connect(lambda _event: self.refresh())
        self.refresh()

    # ----- showing -----

    def refresh(self) -> None:
        if self.tray is None:
            verdict = logic.PageVerdict(logic.Level.LIMITED, texts.NO_TRAY, texts.NO_TRAY_SUMMARY)
            entries = []
        else:
            watch = self.tray.monitor.status()
            verdict = logic.verdict(self.tray.wanted(), self.tray.available(), watch)
            entries = self.tray.monitor.log.entries
        self.header.set_verdict(verdict.status, verdict.sentence, verdict.summary)
        self.action = verdict.action
        self.button.setVisible(verdict.action is not None)
        self.button.setText({logic.TURN_ON: texts.TURN_ON, logic.PAUSE: texts.PAUSE,
                             logic.RESUME: texts.RESUME}.get(verdict.action, ''))
        self.button.setAccessibleName(self.button.text())
        self._fill(entries)

    def _fill(self, entries) -> None:
        table = self.table
        table.setRowCount(len(entries))
        for number, alert in enumerate(entries):
            for column, text in enumerate((logic.when_text(alert.time), logic.what_text(alert),
                                           texts.EVENTS.get(alert.event, alert.event))):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                table.setItem(number, column, item)
        table.fit()
        has = bool(entries)
        table.setVisible(has)
        self.clear.setVisible(has)
        self.empty.setVisible(not has)

    # ----- buttons -----

    def _act(self) -> None:
        if self.tray is None:
            return
        if self.action == logic.TURN_ON:
            enable.turn_on(self.ctx, self.confirm, self)
        elif self.action == logic.PAUSE:
            self.tray.monitor.pause()
        elif self.action == logic.RESUME:
            self.tray.monitor.resume()
        self.refresh()

    def _clear(self) -> None:
        if self.tray is not None:
            self.tray.monitor.log.clear()
        self.refresh()
