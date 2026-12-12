"""The Latency page: the verdict large at the top left, one row for the router and one for the internet, then the
live timeline. The pings come from ``logic.Monitor`` once a second on a background thread (``core.jobs.Ticker``);
this page only shows them. Pinging runs only while the page is visible.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from core import history
from core.jobs import Ticker
from core.theme import PALETTE
from core.verdict import Status, label as status_label
from core.widgets import StatusBadge, label, line, restyle

from . import logic, texts
from .timeline import LOST_COLOUR, PUBLIC_COLOUR, ROUTER_COLOUR, Timeline

INTERVAL = 1.0      # seconds between pings


class _RowWidgets:
    def __init__(self, grid: QGridLayout, row: int):
        self.name = label()
        self.address = label(role='dim', selectable=True)
        self.value = label(role='value', wrap=True, selectable=True)
        self.badge = StatusBadge()
        self.reason = label(role='dim', wrap=True)
        grid.addWidget(self.name, row, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.address, row, 1, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.value, row, 2, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(self.badge, row, 3, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.reason, row + 1, 0, 1, 4)

    def show(self, row: logic.Row):
        self.name.setText(row.name)
        self.address.setText(row.address)
        self.value.setText(row.value)
        self.badge.set_status(row.verdict.status, '' if row.verdict.status == Status.GOOD else row.verdict.text)
        self.reason.setText(row.verdict.text)
        self.reason.setVisible(row.verdict.status not in (Status.GOOD,) and row.value != texts.MEASURING)


class LatencyPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self._monitor: logic.Monitor | None = None
        self._rows: dict[str, _RowWidgets] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 18)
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

        grid = QGridLayout()
        grid.setContentsMargins(0, 2, 0, 0)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(2, 1)
        for number, key in enumerate((logic.ROUTER, logic.PUBLIC)):
            self._rows[key] = _RowWidgets(grid, 2 * number)
        outer.addLayout(grid)

        controls = QHBoxLayout()
        controls.addWidget(label(texts.RANGE_LABEL, 'dim'))
        self.range = QComboBox()
        self.range.setAccessibleName(texts.RANGE_LABEL)
        for seconds, name in texts.RANGES.items():
            self.range.addItem(name, int(seconds))
        controls.addWidget(self.range)
        controls.addStretch(1)
        self.connection = label(role='dim')
        controls.addWidget(self.connection)
        outer.addLayout(controls)

        self.timeline = Timeline()
        outer.addWidget(self.timeline, 1)
        self.range.currentIndexChanged.connect(self._range_changed)
        self._samples = ()

        legend = label(wrap=True)
        legend.setTextFormat(Qt.TextFormat.RichText)
        legend.setText(
            f'<span style="color:{ROUTER_COLOUR}">━━</span> {texts.LEGEND_ROUTER} &nbsp;&nbsp; '
            f'<span style="color:{PUBLIC_COLOUR}">━━</span> {texts.LEGEND_PUBLIC} &nbsp;&nbsp; '
            f'<span style="color:{LOST_COLOUR}">■ ◆</span> <span style="color:{PALETTE["dim"]}">{texts.LEGEND_LOST}</span>')
        outer.addWidget(legend)
        outer.addWidget(label(texts.HISTORY_NOTE, 'dim', wrap=True))
        self.status.hide()          # until the first verdict

        self.ticker = Ticker(self._read, INTERVAL, parent=self)
        self.ticker.ticked.connect(self.apply)
        self.ticker.failed.connect(self.show_problem)

    # ----- runs on the ticker's thread -----

    def _read(self) -> logic.Snapshot:
        if self._monitor is None:
            self._monitor = logic.Monitor(self.ctx.platform, self.ctx.settings, history.History())
        return self._monitor.sample()

    # ----- window thread -----

    def showEvent(self, event):
        super().showEvent(event)
        self.ticker.start()

    def hideEvent(self, event):
        self.ticker.stop()
        super().hideEvent(event)

    def stop(self):
        """Called by the window when it closes: stop pinging and save the minute in progress."""
        self.ticker.stop()
        if self._monitor is not None:
            self._monitor.close()

    def _range_changed(self):
        self.timeline.set_range(self.range.currentData())
        self.timeline.show_samples(self._samples)

    def apply(self, snapshot: logic.Snapshot):
        verdict = snapshot.verdict
        if verdict is None:
            self.status.hide()
            self.verdict.setText(texts.MEASURING)
        else:
            self.status.setText(status_label(verdict.status))
            restyle(self.status, 'verdict', verdict.status.value)
            self.status.show()
            self.verdict.setText(verdict.text)
            self.setAccessibleDescription(f'{status_label(verdict.status)}. {verdict.text}')
        problem = snapshot.history_problem
        self.problem.setText(problem)
        self.problem.setVisible(bool(problem))
        for row in snapshot.rows:
            self._rows[row.key].show(row)
        self.connection.setText(texts.CONNECTION.format(kind=texts.CONNECTION_KINDS.get(snapshot.connection, '')))
        self._samples = snapshot.samples
        self.timeline.show_samples(snapshot.samples)

    def show_problem(self, message: str):
        self.problem.setText(texts.SAMPLE_FAILED.format(detail=message))
        self.problem.show()
