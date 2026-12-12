"""The Overview page: the verdict large at the top left, then one row per part (name, value, bar, status). The numbers
come from ``logic.Sampler`` once a second on a background thread (``core.jobs.Ticker``); this page only shows them.
Sampling runs only while the page is visible.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from core.jobs import Ticker
from core.verdict import Status, label as status_label
from core.widgets import Meter, StatusBadge, label, line, restyle

from . import logic, texts

INTERVAL = 1.0      # seconds between readings


class _RowWidgets:
    def __init__(self, grid: QGridLayout, row: int):
        self.name = label(role='dim')
        self.value = label(role='value', wrap=True, selectable=True)
        self.meter = Meter()
        self.badge = StatusBadge()
        self.reason = label(role='dim', wrap=True)
        grid.addWidget(self.name, row, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.value, row, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.meter, row, 2, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.badge, row, 3, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.reason, row + 1, 1, 1, 3)
        self.widgets = (self.name, self.value, self.meter, self.badge, self.reason)

    def show(self, row: logic.Row):
        self.name.setText(row.name)
        self.value.setText(row.value)
        self.meter.set_percent(row.percent)
        self.meter.setAccessibleName(row.name)
        self.badge.set_status(row.verdict.status, '' if row.verdict.status == Status.GOOD else row.verdict.text)
        self.reason.setText(row.verdict.text)
        self.reason.setVisible(row.verdict.status != Status.GOOD)


class OverviewPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self._sampler: logic.Sampler | None = None
        self._rows: dict[str, _RowWidgets] = {}
        self._keys: tuple[str, ...] = ()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(14)
        self.status = label(status_label(Status.GOOD), 'verdict')
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.verdict = label(texts.MEASURING, 'verdict', wrap=True)
        head.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        head.addWidget(self.verdict, 1)
        outer.addLayout(head)
        self.problem = label(role='error', wrap=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        outer.addWidget(line())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        self.grid = QGridLayout(body)
        self.grid.setContentsMargins(0, 4, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(6)
        self.grid.setColumnStretch(1, 1)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self.status.hide()          # until the first reading

        self.ticker = Ticker(self._read, INTERVAL, parent=self)
        self.ticker.ticked.connect(self.apply)
        self.ticker.failed.connect(self.show_problem)

    # ----- runs on the ticker's thread -----

    def _read(self) -> logic.Snapshot:
        if self._sampler is None:
            self._sampler = logic.Sampler(self.ctx.platform)
        return self._sampler.sample()

    # ----- window thread -----

    def showEvent(self, event):
        super().showEvent(event)
        self.ticker.start()

    def hideEvent(self, event):
        self.ticker.stop()
        super().hideEvent(event)

    def stop(self):
        """Called by the window when it closes."""
        self.ticker.stop()

    def apply(self, snapshot: logic.Snapshot):
        self.problem.hide()
        self.status.setText(status_label(snapshot.verdict.status))
        restyle(self.status, 'verdict', snapshot.verdict.status.value)
        self.status.show()
        self.verdict.setText(snapshot.verdict.text)
        self.setAccessibleDescription(f'{status_label(snapshot.verdict.status)}. {snapshot.verdict.text}')
        keys = tuple(row.key for row in snapshot.rows)
        if keys != self._keys:
            self._rebuild(keys)
        for row in snapshot.rows:
            self._rows[row.key].show(row)

    def show_problem(self, message: str):
        self.problem.setText(texts.SAMPLE_FAILED.format(detail=message))
        self.problem.show()

    def _rebuild(self, keys):
        """A drive was plugged in or removed (or the first reading came): lay the rows out again."""
        for widgets in self._rows.values():
            for widget in widgets.widgets:
                self.grid.removeWidget(widget)
                widget.deleteLater()
        self._rows = {key: _RowWidgets(self.grid, 2 * number) for number, key in enumerate(keys)}
        self.grid.setRowStretch(2 * len(keys), 1)
        self._keys = keys
