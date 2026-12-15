"""The history chart: every saved speed test as a point, joined by a line, over time. Qt's built-in charts
(``PySide6.QtCharts``). Two views: speed (download and upload, Mbps) and delay (ping and jitter, ms).

Colours: QtCharts bakes them into pens, so ``restyle()`` sets them from the ACTIVE mode; the page calls it on
``theme_changed`` (DESIGN.md hard rule: nothing keeps a colour). ``LegendKey`` draws a legend line at paint time.
"""
from __future__ import annotations

from PySide6.QtCharts import QChart, QChartView, QDateTimeAxis, QLineSeries, QValueAxis
from PySide6.QtCore import QDateTime, QPointF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.widgets import chart_colours, style_chart

from . import texts

TOPS = (4, 8, 20, 40, 100, 200, 400, 1000, 2000, 4000, 10000)     # the axis top is the first one above the highest value
DAY_MS = 86_400_000
UNITS = {'speed': '%d Mbps', 'delay': '%d ms'}


def top_for(highest: float) -> int:
    """The axis top for the highest value on screen: the smallest of TOPS that holds it (each divides by four)."""
    return next((top for top in TOPS if highest <= top), TOPS[-1])


def _pen(colour: str, width: float) -> QPen:
    pen = QPen(QColor(colour))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def values(row, metric: str) -> tuple[float, float]:
    """(first line, second line) of one test for a view."""
    return (row.download, row.upload) if metric == 'speed' else (row.ping, row.jitter)


class HistoryChart(QChartView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.chart_ = QChart()
        chart = self.chart_
        chart.setBackgroundRoundness(0)
        chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
        self.setChart(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setFrameShape(QChartView.Shape.NoFrame)
        self.setMinimumHeight(200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName(texts.HISTORY_HEADING)

        self.first = QLineSeries()
        self.second = QLineSeries()
        self.all_series = (self.first, self.second)
        for series in self.all_series:
            series.setPointsVisible(True)
            chart.addSeries(series)

        self.x_axis = QDateTimeAxis()
        self.x_axis.setTickCount(6)
        self.x_axis.setGridLineVisible(False)
        chart.addAxis(self.x_axis, Qt.AlignmentFlag.AlignBottom)
        self.y_axis = QValueAxis()
        self.y_axis.setTickCount(5)
        self.y_axis.setMinorGridLineVisible(False)
        chart.addAxis(self.y_axis, Qt.AlignmentFlag.AlignLeft)
        for series in self.all_series:
            series.attachAxis(self.x_axis)
            series.attachAxis(self.y_axis)
        self.y_axis.setRange(0, TOPS[0])
        self.shown = 'speed'
        self.set_metric('speed')
        self.restyle()

    def sizeHint(self):
        return QSize(600, 220)

    def restyle(self):
        """The active mode's colours (after a light/dark switch too)."""
        colours = chart_colours()
        style_chart(self.chart_)
        self.chart_.layout().setContentsMargins(0, 0, 0, 0)
        self.setBackgroundBrush(QBrush(Qt.BrushStyle.NoBrush))
        self.first.setPen(_pen(colours['line'], 1.6))
        self.second.setPen(_pen(colours['second'], 1.4))
        self.update()

    def set_metric(self, metric: str):
        self.shown = metric
        self.y_axis.setLabelFormat(UNITS.get(metric, '%d'))

    def show_rows(self, rows, since: float, until: float):
        """Draw ``SpeedRow`` objects (oldest first) over the time from ``since`` to ``until`` (seconds since 1970;
        ``since`` 0 = from the first test)."""
        rows = list(rows)
        if since <= 0:
            since = rows[0].time if rows else until - 86400
        start_ms, end_ms = int(since * 1000), int(until * 1000)
        if end_ms - start_ms < DAY_MS:                       # a single test: show a day around it
            start_ms = end_ms - DAY_MS
        end_ms += max(DAY_MS // 8, (end_ms - start_ms) // 50)       # room on the right so the newest test is whole
        self.x_axis.setRange(QDateTime.fromMSecsSinceEpoch(start_ms), QDateTime.fromMSecsSinceEpoch(end_ms))
        self.x_axis.setFormat('dd/MM' if end_ms - start_ms <= 370 * DAY_MS else 'MM/yy')
        firsts, seconds, highest = [], [], 0.0
        for row in rows:
            one, two = values(row, self.shown)
            x = row.time * 1000
            firsts.append(QPointF(x, one))
            seconds.append(QPointF(x, two))
            highest = max(highest, one, two)
        top = top_for(highest)
        self.y_axis.setRange(0, top)
        self.y_axis.setTickCount(5)
        self.first.replace(firsts)
        self.second.replace(seconds)


class LegendKey(QWidget):
    """A drawn legend line in a chart colour role ('line' or 'second'), never a text glyph. Colour read while
    painting."""

    def __init__(self, role: str, parent=None):
        super().__init__(parent)
        self.role = role
        self.setFixedSize(18, 12)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(_pen(chart_colours()[self.role], 2))
        p.drawLine(QPointF(2, 6), QPointF(16, 6))
        p.end()
