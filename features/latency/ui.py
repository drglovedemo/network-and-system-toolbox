"""The Latency page: the verdict large at the top left (which side is bad), a short plain intro to what a ping is, the
report table (delay and lost pings of the router and of the internet, each on its healthy range), then the live
timeline with its drawn legend. The pings come from ``logic.Monitor`` once a second on a background thread
(``core.jobs.Ticker``); this page only shows them. Pinging runs only while the page is visible.

The timeline bakes colours into its chart, so the page calls ``restyle()`` on ``theme_changed``; everything else
takes its colours from the style sheet.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QSizePolicy, QWidget

from core import history, theme
from core.checks import format_ms
from core.checks.ping import MIN_SAMPLES, PUBLIC_DELAY_WARNING
from core.jobs import Ticker
from core.verdict import Status
from core.widgets import PageState, ReportTable, VerdictHeader, label, restyle, scrolling_page, split_verdict

from . import logic, texts
from .timeline import FlowLayout, LegendKey, Timeline

INTERVAL = 1.0      # seconds between pings


def _shape(readings) -> tuple:
    """What decides the table's widgets (badge, reason line, strip): the same shape is updated in place."""
    return tuple((r.key, r.status is None, r.status == Status.LIMITED, bool(r.reason), r.scale is not None)
                 for r in readings)


class LatencyPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self._monitor: logic.Monitor | None = None
        self._samples = ()

        outer = scrolling_page(self)
        self.state = PageState()                            # measuring: until the first verdict
        outer.addWidget(self.state)
        self.header = VerdictHeader()
        self.header.hide()
        outer.addWidget(self.header)
        self.intro = label(texts.INTRO, 'dim', wrap=True)
        outer.addWidget(self.intro)
        self.problem = label('', 'error', wrap=True, selectable=True)
        self.problem.hide()
        outer.addWidget(self.problem)
        outer.addSpacing(theme.SPACE[2])
        self.table = ReportTable(texts.TABLE_HEAD.values())
        # Until core's fix: the table's own width changes must not resize it again (endless resize loop).
        self.table.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        outer.addWidget(self.table)
        self._shape = None
        self.rows: dict = {}                                # key -> core.widgets.ReportRow

        # ----- the timeline -----
        heading = QHBoxLayout()
        heading.setSpacing(theme.SPACE[2])
        title = label(texts.CHART_HEADING, 'section')
        title.setIndent(0)
        heading.addWidget(title)
        heading.addStretch(1)
        heading.addWidget(label(texts.RANGE_LABEL, 'dim'))
        self.range = QComboBox()
        self.range.setAccessibleName(texts.RANGE_LABEL)
        for seconds, name in texts.RANGES.items():
            self.range.addItem(name, int(seconds))
        heading.addWidget(self.range)
        outer.addSpacing(theme.SPACE[3])
        outer.addLayout(heading)
        self.timeline = Timeline()
        outer.addWidget(self.timeline, 1)
        self.legend = QWidget()
        legend = FlowLayout(self.legend, theme.SPACE[3], theme.SPACE[1])
        keys = (('line', texts.LEGEND_PUBLIC), ('second', texts.LEGEND_ROUTER),
                ('band', texts.LEGEND_HEALTHY.format(ms=format_ms(PUBLIC_DELAY_WARNING))),
                ('triangle', texts.LEGEND_LOST_PUBLIC), ('diamond', texts.LEGEND_LOST_ROUTER))
        self.legend_items = {}
        for kind, text in keys:
            item = QWidget()
            pair = QHBoxLayout(item)
            pair.setContentsMargins(0, 0, 0, 0)
            pair.setSpacing(theme.SPACE[1])
            pair.addWidget(LegendKey(kind), 0, Qt.AlignmentFlag.AlignVCenter)
            pair.addWidget(label(text, 'small'))
            legend.addWidget(item)
            self.legend_items[kind] = item
        self.legend_items['band'].hide()
        outer.addWidget(self.legend)
        outer.addWidget(label(texts.HISTORY_NOTE, 'small', wrap=True))
        self.range.currentIndexChanged.connect(self._range_changed)
        self._show_rows(self._waiting_readings())
        self.state.loading(texts.MEASURING, texts.LOADING_TEXT.format(total=MIN_SAMPLES), 0)

        self.ticker = Ticker(self._read, INTERVAL, parent=self)
        self.ticker.ticked.connect(self.apply)
        self.ticker.failed.connect(self.show_problem)
        ctx.theme.theme_changed.connect(self.restyle)

    @staticmethod
    def _waiting_readings():
        """Both targets' lines while nothing is measured yet ("Measuring…")."""
        return (logic.readings_for(logic.make_target(logic.ROUTER, None, [])) +
                logic.readings_for(logic.make_target(logic.PUBLIC, None, [])))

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

    def restyle(self):
        """After a light/dark switch: the chart's baked pens and brushes (the rest follows the style sheet)."""
        self.timeline.restyle()
        self.update()

    def _range_changed(self):
        self.timeline.set_range(self.range.currentData())
        self._show_samples(self._samples)

    def apply(self, snapshot: logic.Snapshot):
        verdict = snapshot.verdict
        if verdict is None:
            self.header.hide()
            self.state.loading(texts.MEASURING, texts.LOADING_TEXT.format(total=MIN_SAMPLES),
                               100 * min(MIN_SAMPLES, len(snapshot.samples)) / MIN_SAMPLES)
        else:
            kind = texts.CONNECTION_KINDS.get(snapshot.connection, texts.CONNECTION_KINDS['unknown'])
            router, public = (row.address for row in snapshot.rows)
            self.header.set_verdict(verdict.status, *split_verdict(verdict.text),
                                    texts.META.format(router=router, public=public, kind=kind))
            self.state.clear()
            self.header.show()
            self.setAccessibleDescription(self.header.accessibleName())
        self.problem.setText(snapshot.history_problem)
        self.problem.setVisible(bool(snapshot.history_problem))
        if snapshot.readings:
            self._show_rows(snapshot.readings)
        self._show_samples(snapshot.samples)

    def _show_rows(self, readings):
        """Rebuild the table when its shape changes; otherwise update the numbers in place (a ping every second)."""
        shape = _shape(readings)
        if shape != self._shape:
            self.table.clear()
            self.rows = {r.key: self.table.add_row(r.status, r.name, r.value, r.healthy, r.reason, r.scale, r.reason)
                         for r in readings}
            self._shape = shape
        for r in readings:
            widgets = self.rows[r.key]
            if widgets.badge is not None:
                widgets.badge.set_status(r.status, r.reason)
            widgets.result.setText(r.value)
            restyle(widgets.result, 'role', 'result' if r.status not in (None, Status.LIMITED) else 'result-muted')
            if widgets.why is not None:
                widgets.why.setText(r.reason)
            if widgets.strip is not None:
                widgets.strip.set_value(r.scale.value, r.status, r.scale.value_text)

    def _show_samples(self, samples):
        self._samples = samples
        self.timeline.show_samples(samples)
        self.legend_items['band'].setVisible(self.timeline.band_shown)

    def show_problem(self, message: str):
        self.problem.setText(texts.SAMPLE_FAILED.format(detail=message))
        self.problem.show()
