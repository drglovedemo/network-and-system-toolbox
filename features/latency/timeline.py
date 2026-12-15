"""The live timeline: delay of the router and of the internet as two lines, lost pings as marks below the zero line.
Qt's built-in charts (``PySide6.QtCharts``). ``Timeline.show_samples`` redraws from the samples once a second.

The vertical axis is a ``QCategoryAxis`` whose labels are the delay values (0, 25, 50...): the strip below zero has no
label, it is only where the lost-ping marks sit.
"""
from __future__ import annotations

from PySide6.QtCharts import QCategoryAxis, QChart, QChartView, QLineSeries, QScatterSeries, QValueAxis
from PySide6.QtCore import QMargins, QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication

from core.theme import PALETTE, STATUS_COLOURS

from . import texts

TOPS = (20, 40, 100, 200, 400, 1000)        # ms: the top of the delay axis is the first one above the highest delay
STRIP = 0.16                                # the lost-ping strip below zero, as a share of the axis height
ROUTER_COLOUR, PUBLIC_COLOUR = PALETTE['text'], PALETTE['accent']
LOST_COLOUR = STATUS_COLOURS['critical']


def _pen(colour: str, width: float) -> QPen:
    pen = QPen(QColor(colour))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def top_for(highest: float) -> int:
    """The axis top for the highest delay on screen: the smallest of TOPS that holds it."""
    return next((top for top in TOPS if highest <= top), TOPS[-1])


class Timeline(QChartView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.chart_ = QChart()
        chart = self.chart_
        chart.legend().hide()
        chart.setMargins(QMargins(0, 0, 0, 0))
        chart.setBackgroundRoundness(0)
        chart.setBackgroundBrush(QBrush(QColor(PALETTE['background'])))
        chart.setBackgroundPen(QPen(Qt.PenStyle.NoPen))
        chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
        self.setChart(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setFrameShape(QChartView.Shape.NoFrame)
        self.setMinimumHeight(220)
        self.setAccessibleName(texts.TITLE)

        self.router = QLineSeries()
        self.router.setPen(_pen(ROUTER_COLOUR, 1.4))
        self.public = QLineSeries()
        self.public.setPen(_pen(PUBLIC_COLOUR, 1.8))
        self.router_lost = self._marks(QScatterSeries.MarkerShape.MarkerShapeRectangle)
        self.public_lost = self._marks(QScatterSeries.MarkerShape.MarkerShapeRotatedRectangle)
        self.all_series = (self.router, self.public, self.router_lost, self.public_lost)
        for series in self.all_series:
            chart.addSeries(series)

        self.x_axis = QValueAxis()
        self._style_axis(self.x_axis)
        self.x_axis.setLabelFormat('%d')
        self.x_axis.setTickCount(7)
        chart.addAxis(self.x_axis, Qt.AlignmentFlag.AlignBottom)
        self.y_axis: QCategoryAxis | None = None
        self._y_key = None
        self._range, self._unit = 60, 1
        self._set_range(60)
        self._set_top(TOPS[0])

    @staticmethod
    def _marks(shape) -> QScatterSeries:
        series = QScatterSeries()
        series.setMarkerShape(shape)
        series.setMarkerSize(7)
        series.setBrush(QBrush(QColor(LOST_COLOUR)))
        series.setPen(QPen(Qt.PenStyle.NoPen))
        return series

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

    def _set_range(self, seconds: int):
        self._range = seconds
        self._unit = 60 if seconds >= 3600 else 1
        self.x_axis.setRange(-seconds / self._unit, 0)
        self.x_axis.setTickCount(7 if seconds != 300 else 6)
        self.x_axis.setTitleText(texts.AGO_MINUTES if self._unit == 60 else texts.AGO_SECONDS)

    def _set_top(self, top: int):
        """Lay the vertical axis out for a delay axis that goes up to ``top`` ms."""
        if self._y_key == top:
            return
        step = top // 4
        strip = top * STRIP
        axis = QCategoryAxis()
        self._style_axis(axis)
        axis.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
        axis.setStartValue(-strip)
        for number in range(5):
            axis.append(str(number * step), number * step)
        axis.setRange(-strip, top)
        axis.setTitleText(texts.DELAY_AXIS)
        if self.y_axis is not None:
            self.chart_.removeAxis(self.y_axis)
        self.chart_.addAxis(axis, Qt.AlignmentFlag.AlignLeft)
        for series in self.all_series:
            series.attachAxis(self.x_axis)
            series.attachAxis(axis)
        self.y_axis, self._y_key = axis, top

    def set_range(self, seconds: int):
        self._set_range(int(seconds))

    def show_samples(self, samples):
        """Redraw from ``logic.Sample`` objects (oldest first); the newest one is 'now'."""
        if not samples:
            return
        now, unit = samples[-1].time, self._unit
        lines = {'router': [], 'public': []}
        lost = {'router': [], 'public': []}
        highest = 0.0
        for sample in reversed(samples):
            age = now - sample.time
            if age > self._range:
                break
            x = -age / unit
            for key in ('router', 'public'):
                ping = getattr(sample, key)
                if ping is None:
                    continue
                if ping.ok:
                    lines[key].append(QPointF(x, ping.ms))
                    highest = max(highest, ping.ms)
                else:
                    lost[key].append(x)
        top = top_for(highest)
        self._set_top(top)
        strip = top * STRIP
        self.router.replace(lines['router'][::-1])
        self.public.replace(lines['public'][::-1])
        self.router_lost.replace([QPointF(x, -strip * 0.3) for x in lost['router']])
        self.public_lost.replace([QPointF(x, -strip * 0.7) for x in lost['public']])
