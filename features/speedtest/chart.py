"""The history chart: every saved speed test as a point, joined by a line, over time. Qt's built-in charts
(``PySide6.QtCharts``). Two views: speed (download and upload, Mbps) and delay (ping and jitter, ms).
"""
from __future__ import annotations

from PySide6.QtCharts import QChart, QChartView, QDateTimeAxis, QLineSeries, QValueAxis
from PySide6.QtCore import QDateTime, QMargins, QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication

from core.theme import PALETTE

from . import texts

TOPS = (4, 8, 20, 40, 100, 200, 400, 1000, 2000, 4000, 10000)     # the axis top is the first one above the highest value
PRIMARY_COLOUR, SECONDARY_COLOUR = PALETTE['accent'], PALETTE['text']
DAY_MS = 86_400_000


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
        chart.legend().hide()
        chart.setMargins(QMargins(0, 0, 0, 8))
        chart.setBackgroundRoundness(0)
        chart.setBackgroundBrush(QBrush(QColor(PALETTE['background'])))
        chart.setBackgroundPen(QPen(Qt.PenStyle.NoPen))
        chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
        self.setChart(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setFrameShape(QChartView.Shape.NoFrame)
        self.setMinimumHeight(200)
        self.setAccessibleName(texts.HISTORY_HEADING)

        self.first = QLineSeries()
        self.first.setPen(_pen(PRIMARY_COLOUR, 1.8))
        self.second = QLineSeries()
        self.second.setPen(_pen(SECONDARY_COLOUR, 1.4))
        self.all_series = (self.first, self.second)
        for series in self.all_series:
            series.setPointsVisible(True)
            chart.addSeries(series)

        self.x_axis = QDateTimeAxis()
        self._style_axis(self.x_axis)
        self.x_axis.setTickCount(6)
        chart.addAxis(self.x_axis, Qt.AlignmentFlag.AlignBottom)
        self.y_axis = QValueAxis()
        self._style_axis(self.y_axis)
        self.y_axis.setLabelFormat('%d')
        self.y_axis.setTickCount(5)
        chart.addAxis(self.y_axis, Qt.AlignmentFlag.AlignLeft)
        for series in self.all_series:
            series.attachAxis(self.x_axis)
            series.attachAxis(self.y_axis)
        self.y_axis.setRange(0, TOPS[0])
        self.shown = 'speed'
        self.set_metric('speed')

    @staticmethod
    def _style_axis(axis):
        from core.widgets import chart_font     # 12 px from the tokens (0.9 x the app font gave 9 px on a Mac)
        font = chart_font()
        axis.setLabelsFont(font)
        axis.setTitleFont(font)
        axis.setLabelsColor(QColor(PALETTE['dim']))
        axis.setTitleBrush(QBrush(QColor(PALETTE['dim'])))
        axis.setGridLineColor(QColor(PALETTE['line']))
        axis.setLinePenColor(QColor(PALETTE['line']))
        axis.setMinorGridLineVisible(False)

    def set_metric(self, metric: str):
        self.shown = metric
        self.y_axis.setTitleText(texts.AXIS_SPEED if metric == 'speed' else texts.AXIS_DELAY)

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
