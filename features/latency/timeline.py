"""The live timeline: delay of the router and of the internet as two lines over the internet's healthy range (a soft
band), and lost pings as markers in a lane above the lines: ONE marker per run of consecutive lost pings (a triangle
for the internet, a diamond for the router), with a "3 lost" count when the run is longer than one. Qt's built-in
charts (``PySide6.QtCharts``). ``Timeline.show_samples`` redraws from the samples once a second.

The vertical axis is a ``QCategoryAxis`` whose labels are the delay values (0, 25, 50... ms): the lane above the top
label has no label, it is only where the lost-ping markers sit.

Colours: QtCharts bakes them into pens and brushes, so ``restyle()`` sets them from the ACTIVE mode; the page calls it
on ``theme_changed`` (DESIGN.md hard rule: nothing keeps a colour).
"""
from __future__ import annotations

from PySide6.QtCharts import (QAreaSeries, QCategoryAxis, QChart, QChartView, QLineSeries, QScatterSeries,
                              QValueAxis)
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PySide6.QtCore import QSize
from PySide6.QtCore import QPoint, QRect
from PySide6.QtWidgets import QGraphicsSimpleTextItem, QLayout, QSizePolicy, QWidget

from core.checks.ping import PUBLIC, PUBLIC_DELAY_WARNING, ROUTER
from core.widgets import chart_colours, chart_font, style_chart

from . import texts
from .logic import lost_runs

TOPS = (20, 40, 100, 200, 400, 1000)        # ms: the top of the delay axis is the first one above the highest delay
LANE = 0.2                                  # the lost-ping lane above the top, as a share of the axis height
PUBLIC_LANE, ROUTER_LANE = 0.7, 0.3         # where in the lane each target's markers sit (share of the lane)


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
        chart.setBackgroundRoundness(0)
        chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
        self.setChart(chart)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setFrameShape(QChartView.Shape.NoFrame)
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName(texts.CHART_HEADING)
        self.band_shown = False

        self.band_top, self.band_bottom = QLineSeries(), QLineSeries()
        self.band = QAreaSeries(self.band_top, self.band_bottom)
        self.band_top.setParent(self.band)          # QAreaSeries does not own its edges; Python would free them
        self.band_bottom.setParent(self.band)
        self.router = QLineSeries()
        self.public = QLineSeries()
        self.public_lost = self._marks(QScatterSeries.MarkerShape.MarkerShapeTriangle)
        self.router_lost = self._marks(QScatterSeries.MarkerShape.MarkerShapeRotatedRectangle)
        self.all_series = (self.band, self.router, self.public, self.router_lost, self.public_lost)
        for series in self.all_series:
            chart.addSeries(series)

        self.x_axis = QValueAxis()
        self.x_axis.setTickCount(7)
        self.x_axis.setMinorGridLineVisible(False)
        self.x_axis.setGridLineVisible(False)
        chart.addAxis(self.x_axis, Qt.AlignmentFlag.AlignBottom)
        self.y_axis: QCategoryAxis | None = None
        self._y_key = None
        self._range, self._unit = 60, 1
        self._labels: list[QGraphicsSimpleTextItem] = []
        self._runs: list[tuple[float, float, int]] = []     # (x, y, count) of each run marker that gets a count
        self._set_range(60)
        self._set_top(TOPS[0])
        self.restyle()

    @staticmethod
    def _marks(shape) -> QScatterSeries:
        series = QScatterSeries()
        series.setMarkerShape(shape)
        series.setMarkerSize(9)
        return series

    # ----- colours (QtCharts bakes them: set again after a light/dark switch) -----

    def restyle(self):
        colours = chart_colours()
        style_chart(self.chart_)
        self.chart_.layout().setContentsMargins(0, 0, 0, 0)
        self.setBackgroundBrush(QBrush(Qt.BrushStyle.NoBrush))
        self.router.setPen(_pen(colours['second'], 1.4))
        self.public.setPen(_pen(colours['line'], 1.6))
        self.band.setBrush(QBrush(QColor(colours['band'])))
        self.band.setPen(QPen(Qt.PenStyle.NoPen))
        for marks in (self.public_lost, self.router_lost):
            marks.setColor(QColor(colours['lost']))
            marks.setBorderColor(QColor(colours['lost']))
        self._place_counts()
        self.update()

    # ----- axes -----

    def _set_range(self, seconds: int):
        self._range = seconds
        self._unit = 60 if seconds >= 3600 else 1
        self.x_axis.setRange(-seconds / self._unit, 0)
        self.x_axis.setTickCount(7 if seconds != 300 else 6)
        self.x_axis.setLabelFormat(texts.AXIS_MINUTES if self._unit == 60 else texts.AXIS_SECONDS)
        self._key_band()

    def _key_band(self):
        """The internet's healthy range (under PUBLIC_DELAY_WARNING ms). Shown only when the axis goes above it: while
        every delay is under it, the whole chart would be the band and it would say nothing."""
        top = PUBLIC_DELAY_WARNING
        left = -self._range / self._unit
        self.band_top.replace([QPointF(left, top), QPointF(0, top)])
        self.band_bottom.replace([QPointF(left, 0), QPointF(0, 0)])
        self.band_shown = (self._y_key or 0) > PUBLIC_DELAY_WARNING
        self.band.setVisible(self.band_shown)

    def sizeHint(self):
        return QSize(600, 240)

    def _set_top(self, top: int):
        """Lay the vertical axis out for a delay axis that goes up to ``top`` ms, with the lost-ping lane above."""
        if self._y_key == top:
            return
        step = top // 4
        axis = QCategoryAxis()
        axis.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
        axis.setStartValue(0)
        for number in range(5):
            axis.append(f'{number * step} ms', number * step)
        axis.setRange(0, top * (1 + LANE))
        axis.setMinorGridLineVisible(False)
        if self.y_axis is not None:
            self.chart_.removeAxis(self.y_axis)
        self.chart_.addAxis(axis, Qt.AlignmentFlag.AlignLeft)
        for series in self.all_series:
            series.attachAxis(self.x_axis)
            series.attachAxis(axis)
        self.y_axis, self._y_key = axis, top
        self._key_band()
        style_chart(self.chart_)                     # the new axis gets the active colours and the axis font

    def set_range(self, seconds: int):
        self._set_range(int(seconds))

    # ----- data -----

    def show_samples(self, samples):
        """Redraw from ``logic.Sample`` objects (oldest first); the newest one is 'now'."""
        if not samples:
            return
        now, unit = samples[-1].time, self._unit
        shown = [s for s in samples if now - s.time <= self._range]
        lines = {ROUTER: [], PUBLIC: []}
        highest = 0.0
        for sample in shown:
            x = -(now - sample.time) / unit
            for key in (ROUTER, PUBLIC):
                ping = getattr(sample, key)
                if ping is not None and ping.ok:
                    lines[key].append(QPointF(x, ping.ms))
                    highest = max(highest, ping.ms)
        top = top_for(highest)
        self._set_top(top)
        self.router.replace(lines[ROUTER])
        self.public.replace(lines[PUBLIC])
        self._runs = []
        for key, marks, lane in ((PUBLIC, self.public_lost, PUBLIC_LANE), (ROUTER, self.router_lost, ROUTER_LANE)):
            y = top * (1 + LANE * lane)
            points = []
            for first, last, count in lost_runs(shown, key):
                x = -(now - (first + last) / 2) / unit          # one marker in the middle of the run
                points.append(QPointF(x, y))
                if count > 1:
                    self._runs.append((x, y, count))
            marks.replace(points)
        self._place_counts()

    def _place_counts(self):
        """The "3 lost" count beside each run marker (scene text: placed again after a redraw or a resize)."""
        scene = self.chart_.scene()
        if scene is None:
            return
        while len(self._labels) < len(self._runs):
            item = QGraphicsSimpleTextItem()
            scene.addItem(item)
            self._labels.append(item)
        colour = QColor(chart_colours()['labels'])
        font = chart_font()
        plot = self.chart_.plotArea()
        markers = {}                                    # lane y -> x positions of every marker in it (pixels)
        for series in (self.public_lost, self.router_lost):
            for point in series.points():
                at = self.chart_.mapToPosition(point, series)
                markers.setdefault(round(at.y()), []).append(at.x())
        for number, item in enumerate(self._labels):
            if number >= len(self._runs):
                item.hide()
                continue
            x, y, count = self._runs[number]
            item.setText(texts.LOST_COUNT.format(count=count))
            item.setFont(font)
            item.setBrush(QBrush(colour))
            at = self.chart_.mapToPosition(QPointF(x, y), self.public_lost)
            box = item.boundingRect()
            left = at.x() + 7
            if left + box.width() > plot.right():         # no room on the right: put it on the left
                left = at.x() - 7 - box.width()
            others = [mx for mx in markers.get(round(at.y()), []) if abs(mx - at.x()) > 0.5]
            if any(left - 6 <= mx <= left + box.width() + 6 for mx in others):
                item.hide()                                 # it would cover another marker: the marker alone says it
                continue
            item.setPos(left, at.y() - box.height() / 2)
            item.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_counts()


class LegendKey(QWidget):
    """A drawn legend key (a line, a triangle, a diamond or a band), never a text glyph. Colour read while painting."""

    def __init__(self, kind: str, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(18, 12)

    def paintEvent(self, _event):
        colours = chart_colours()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.kind in ('line', 'second'):
            p.setPen(_pen(colours[self.kind], 2))
            p.drawLine(QPointF(2, 6), QPointF(16, 6))
        elif self.kind == 'band':
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(colours['band']))
            p.drawRect(QRectF(1, 2, 16, 8))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(colours['lost']))
            shape = ([QPointF(9, 1), QPointF(15, 11), QPointF(3, 11)] if self.kind == 'triangle' else
                     [QPointF(9, 1), QPointF(14, 6), QPointF(9, 11), QPointF(4, 6)])
            p.drawPolygon(QPolygonF(shape))
        p.end()


class FlowLayout(QLayout):
    """Lays its items out left to right and wraps to a new line when the width runs out (the legend fits the 720 px
    window and the longer Spanish texts)."""

    def __init__(self, parent=None, spacing: int = 12, line_spacing: int = 4):
        super().__init__(parent)
        self._items = []
        self._spacing, self._line_spacing = spacing, line_spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._lay(QRect(0, 0, width, 0), move=False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._lay(rect, move=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _lay(self, rect, move: bool) -> int:
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            if item.widget() is not None and item.widget().isHidden():
                continue
            hint = item.sizeHint()
            if x + hint.width() > rect.right() + 1 and line > 0:
                x, y, line = rect.x(), y + line + self._line_spacing, 0
            if move:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._spacing
            line = max(line, hint.height())
        return y + line - rect.y()
