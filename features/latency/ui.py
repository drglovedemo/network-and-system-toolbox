"""The Latency page: the verdict large at the top left (which side is bad), a short plain intro to what a ping is, the
report table (delay and lost pings of the router and of the internet, each on its healthy range), then the live
timeline with its drawn legend. The pings come from ``logic.Monitor`` once a second on a background thread
(``core.jobs.Ticker``); this page only shows them. Pinging runs only while the page is visible.

The timeline bakes colours into its chart, so the page calls ``restyle()`` on ``theme_changed``; everything else
takes its colours from the style sheet.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QProgressBar, QSizePolicy, QVBoxLayout, QWidget

from core import history, theme
from core.checks import format_ms
from core.checks.ping import MIN_SAMPLES, PUBLIC_DELAY_WARNING
from core.jobs import Ticker
from core.widgets import VerdictHeader, label, scrolling_page

from . import logic, texts
from .report_table import ProblemLine, ReportRow, ReportTable, keep_units, split_sentence
from .timeline import FlowLayout, LegendKey, Timeline

INTERVAL = 1.0      # seconds between pings


def report_row(reading: logic.Reading) -> ReportRow:
    return ReportRow(reading.key, reading.status, reading.name, reading.value, reading.healthy, reading.reason,
                     reading.note, reading.scale, reading.reading, reading.reading_text)


class LatencyPage(QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.setObjectName('Page')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.ctx = ctx
        self._monitor: logic.Monitor | None = None
        self._samples = ()

        outer = scrolling_page(self)
        # ----- measuring: until the first verdict -----
        self.loading = QWidget()
        column = QVBoxLayout(self.loading)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(theme.SPACE[2])
        column.addWidget(label(texts.MEASURING, 'title'))
        self.loading_bar = QProgressBar()
        self.loading_bar.setProperty('role', 'progress')
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setRange(0, MIN_SAMPLES)
        self.loading_bar.setValue(0)
        self.loading_bar.setMaximumWidth(360)
        column.addWidget(self.loading_bar)
        column.addWidget(label(texts.LOADING_TEXT.format(total=MIN_SAMPLES), 'small'))
        outer.addWidget(self.loading)

        self.header = VerdictHeader()
        self.header.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)   # grows to fit a
        self.header.hide()                                  # wrapped verdict (core's Maximum clips it when tight)
        outer.addWidget(self.header)
        self.intro = label(texts.INTRO, 'dim', wrap=True)
        outer.addWidget(self.intro)
        self.problem = ProblemLine()
        outer.addWidget(self.problem)
        outer.addSpacing(theme.SPACE[2])
        self.table = ReportTable(texts.TABLE_HEAD.values(), texts.CHECKING, texts.HEALTHY_INLINE)
        outer.addWidget(self.table)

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
            pair.addWidget(label(keep_units(text), 'small'))
            legend.addWidget(item)
            self.legend_items[kind] = item
        self.legend_items['band'].hide()
        outer.addWidget(self.legend)
        outer.addWidget(label(texts.HISTORY_NOTE, 'small', wrap=True))
        self.range.currentIndexChanged.connect(self._range_changed)
        self.table.set_rows(report_row(r) for r in self._waiting_readings())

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

    @property
    def rows(self):
        """The table's rows by key (for tests)."""
        return self.table.rows

    def apply(self, snapshot: logic.Snapshot):
        verdict = snapshot.verdict
        kind = texts.CONNECTION_KINDS.get(snapshot.connection, texts.CONNECTION_KINDS['unknown'])
        if verdict is None:
            self.header.hide()
            self.loading.show()
            self.loading_bar.setValue(min(MIN_SAMPLES, len(snapshot.samples)))
        else:
            sentence, rest = split_sentence(verdict.text)
            self.header.set_verdict(verdict.status, keep_units(sentence), keep_units(rest),
                                    texts.META.format(kind=kind))
            self.loading.hide()
            self.header.show()
            self.setAccessibleDescription(self.header.accessibleName())
        self.problem.set_text(snapshot.history_problem)
        if snapshot.readings:
            self.table.set_rows(report_row(r) for r in snapshot.readings)
        self._show_samples(snapshot.samples)

    def _show_samples(self, samples):
        self._samples = samples
        self.timeline.show_samples(samples)
        self.legend_items['band'].setVisible(self.timeline.band_shown)

    def show_problem(self, message: str):
        self.problem.set_text(texts.SAMPLE_FAILED.format(detail=message))
