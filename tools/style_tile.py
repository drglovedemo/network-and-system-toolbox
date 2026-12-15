"""Render the redesign style tile (PROPOSAL) to docs/design/style-tile[-dark][-es].png (light/dark, English/Spanish).

Builds one real screen of the app in the proposed "lab report" direction (the Overview page with the sidebar), plus a
specimen strip (type, button states, badges, palette), using only ``core/theme_next.py`` and the bundled assets in
``docs/design/assets``. Everything is drawn offscreen: no window ever appears. All data is made up.

    .venv python tools/style_tile.py            (both modes, both languages: four pictures)
    .venv python tools/style_tile.py dark es    (any mix of light / dark and en / es)
"""
from __future__ import annotations

import os
import random
import re
import sys
from pathlib import Path

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ.setdefault('QT_SCALE_FACTOR', '2')          # a crisp 2x picture for the owner

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCharts import QAreaSeries, QCategoryAxis, QChart, QChartView, QLineSeries, QScatterSeries, QValueAxis  # noqa: E402
from PySide6.QtCore import QMargins, QPointF, QRectF, QSize, Qt  # noqa: E402
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF  # noqa: E402
from PySide6.QtWidgets import (QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,  # noqa: E402
                               QSizePolicy, QVBoxLayout, QWidget)

from core import theme_next as T  # noqa: E402

ASSETS = ROOT / 'docs' / 'design' / 'assets'
ICONS = ASSETS / 'icons'
OUT = ROOT / 'docs' / 'design'
C, S = T.COLOURS, T.STATUS
WINDOW = QSize(1200, 880)
COLS = (112, 236, 176, 172, T.SIZE['range'])          # status | check | result | healthy range | range strip

# ---------------------------------------------------------------- texts (made-up data only)
TEXTS = {
    'en': {
        'app': 'Health Multitool',
        'groups': ('Network', 'This computer'),
        'nav_top': [('activity', 'Overview'), ('stethoscope', 'Slow internet')],
        'nav_net': [('timer', 'Latency'), ('signpost', 'DNS'), ('arrow-down-up', 'Speed test'), ('route', 'Traceroute'),
                    ('globe-lock', 'Public IP'), ('cable', 'Connections'), ('wifi', 'Wi-Fi'), ('router', 'Home devices')],
        'nav_pc': [('hard-drive', 'Disk health'), ('battery-medium', 'Battery'), ('folder-tree', 'Storage'),
                   ('power', 'Startup apps')],
        'settings': 'Settings',
        'verdict': 'Your system drive is almost full.',
        'summary': 'The internet works but drops some pings. Everything else is fine.',
        'meta': 'Checked 14:32:05 · updates every second',
        'primary': 'Open Storage', 'secondary': 'Copy report',
        'words': {'good': 'Good', 'warning': 'Warning', 'critical': 'Critical', 'limited': 'Limited'},
        'head': ('Status', 'Check', 'Result', 'Healthy range', 'Where it sits'),
        'rows': [
            ('critical', 'System drive (C:)', '9 GB free of 476 GB', 'at least 10 % free', (0, 100, 10, 100, 2),
             'Only 2 % is free. Windows needs room for updates and its swap file.'),
            ('warning', 'Lost pings, last 10 min', '3.2 %', 'under 1 %', (0, 5, 0, 1, 3.2),
             '19 of 600 pings got no answer. Calls and games may stutter.'),
            ('good', 'Internet latency', '24 ms', 'under 80 ms', (0, 200, 0, 80, 24), ''),
            ('good', 'Wi-Fi signal', '−61 dBm', 'stronger than −70 dBm', (-90, -30, -70, -30, -61), ''),
            ('good', 'Memory in use', '11.2 of 16 GB', 'under 85 %', (0, 100, 0, 85, 70), ''),
            ('good', 'Processor busy', '12 %', 'under 85 %', (0, 100, 0, 85, 12), ''),
            ('limited', 'GPU temperature', 'Not available', 'under 83 °C', None,
             'Needs NVIDIA’s nvidia-smi tool, which comes with the graphics driver.'),
            ('limited', 'Disk health', 'OK by Windows’ own flag', 'no warnings', None,
             'Install smartmontools to read the drive’s full health report.'),
        ],
        'note': '2 checks are limited, so parts of this report are missing. Install the helper programs to see them.',
        'note_button': 'Install helpers',
        'chart': 'Latency, last 10 minutes',
        'legend': ('Latency', 'Lost ping', 'Healthy (under 80 ms)'),
        'spec_title': 'Style tile (proposal): lab-report direction, {mode} mode · IBM Plex Sans + Plex Mono · '
                      'Lucide icons',
        'modes': {'light': 'light', 'dark': 'dark'},
        'spec_heads': ('Type', 'Buttons', 'Status', 'Palette'),
        'type_rows': [('Verdict 26/600', 'verdict', 'Drive almost full.'),
                      ('Section 15/600', 'section', 'Latency, last 10 minutes'),
                      ('Body 14/400', 'body', 'The internet works but drops some pings.'),
                      ('Table 13 tabular', 'cell', '24 ms   3.2 %   476 GB   11.2 GB'),
                      ('Small 12/400', 'small', 'Checked 14:32:05 · updates every second'),
                      ('Data Mono 13', 'data', '192.0.2.14   router.example   :443')],
        'states': ('Rest', 'Hover', 'Focus', 'Pressed', 'Disabled'),
        'btn': ('Run check', 'Cancel'),
        'checking': 'Checking…',
        'swatches': [('paper', 'Paper'), ('ink', 'Ink'), ('ink_muted', 'Ink muted'), ('rule', 'Rule'),
                     ('rail', 'Rail'), ('accent', 'Accent')],
    },
    'es': {
        'app': 'Health Multitool',
        'groups': ('Red', 'Esta computadora'),
        'nav_top': [('activity', 'Resumen'), ('stethoscope', 'Internet lento')],
        'nav_net': [('timer', 'Latencia'), ('signpost', 'DNS'), ('arrow-down-up', 'Prueba de velocidad'),
                    ('route', 'Traceroute'), ('globe-lock', 'IP pública'), ('cable', 'Conexiones'), ('wifi', 'Wi-Fi'),
                    ('router', 'Dispositivos de casa')],
        'nav_pc': [('hard-drive', 'Salud del disco'), ('battery-medium', 'Batería'), ('folder-tree', 'Almacenamiento'),
                   ('power', 'Apps de inicio')],
        'settings': 'Configuración',
        'verdict': 'Tu unidad del sistema está casi llena.',
        'summary': 'Internet funciona, pero se pierden algunos pings. Todo lo demás está bien.',
        'meta': 'Revisado 14:32:05 · se actualiza cada segundo',
        'primary': 'Abrir Almacenamiento', 'secondary': 'Copiar reporte',
        'words': {'good': 'Bien', 'warning': 'Atención', 'critical': 'Crítico', 'limited': 'Limitado'},
        'head': ('Estado', 'Revisión', 'Resultado', 'Rango sano', 'Dónde está'),
        'rows': [
            ('critical', 'Unidad del sistema (C:)', '9 GB libres de 476 GB', 'al menos 10 % libre', (0, 100, 10, 100, 2),
             'Solo queda 2 % libre. Windows necesita espacio para actualizaciones y su archivo de intercambio.'),
            ('warning', 'Pings perdidos, últimos 10 min', '3.2 %', 'menos de 1 %', (0, 5, 0, 1, 3.2),
             '19 de 600 pings no tuvieron respuesta. Las llamadas y los juegos pueden trabarse.'),
            ('good', 'Latencia de internet', '24 ms', 'menos de 80 ms', (0, 200, 0, 80, 24), ''),
            ('good', 'Señal Wi-Fi', '−61 dBm', 'más fuerte que −70 dBm', (-90, -30, -70, -30, -61), ''),
            ('good', 'Memoria en uso', '11.2 de 16 GB', 'menos de 85 %', (0, 100, 0, 85, 70), ''),
            ('good', 'Procesador ocupado', '12 %', 'menos de 85 %', (0, 100, 0, 85, 12), ''),
            ('limited', 'Temperatura de la GPU', 'No disponible', 'menos de 83 °C', None,
             'Necesita la herramienta nvidia-smi de NVIDIA, que viene con el controlador de video.'),
            ('limited', 'Salud del disco', 'Bien según Windows', 'sin avisos', None,
             'Instala smartmontools para leer el reporte completo de la unidad.'),
        ],
        'note': '2 revisiones están limitadas, así que faltan partes de este reporte. Instala los programas auxiliares '
                'para verlas.',
        'note_button': 'Instalar auxiliares',
        'chart': 'Latencia, últimos 10 minutos',
        'legend': ('Latencia', 'Ping perdido', 'Sano (menos de 80 ms)'),
        'modes': {'light': 'claro', 'dark': 'oscuro'},
        'spec_title': 'Style tile (propuesta): reporte de laboratorio, modo {mode} · IBM Plex Sans + Plex Mono · '
                      'íconos Lucide',
        'spec_heads': ('Tipografía', 'Botones', 'Estado', 'Paleta'),
        'type_rows': [('Veredicto 26/600', 'verdict', 'Unidad casi llena.'),
                      ('Sección 15/600', 'section', 'Latencia, últimos 10 minutos'),
                      ('Texto 14/400', 'body', 'Internet funciona, pero se pierden algunos pings.'),
                      ('Tabla 13 tabular', 'cell', '24 ms   3.2 %   476 GB   11.2 GB'),
                      ('Pequeño 12/400', 'small', 'Revisado 14:32:05 · se actualiza cada segundo'),
                      ('Datos Mono 13', 'data', '192.0.2.14   router.example   :443')],
        'states': ('Reposo', 'Encima', 'Foco', 'Presionado', 'Desactivado'),
        'btn': ('Revisar', 'Cancelar'),
        'checking': 'Revisando…',
        'swatches': [('paper', 'Papel'), ('ink', 'Tinta'), ('ink_muted', 'Tinta tenue'), ('rule', 'Línea'),
                     ('rail', 'Barra'), ('accent', 'Acento')],
    },
}


# ---------------------------------------------------------------- small building blocks

def ratio() -> float:
    return QApplication.instance().devicePixelRatio()


def icon_label(name: str, colour: str, size: int = T.SIZE['icon']) -> QLabel:
    widget = QLabel()
    widget.setPixmap(T.icon_pixmap(ICONS, name, colour, size, ratio()))
    widget.setFixedSize(size, size)
    return widget


def label(text: str, role: str | None = None, *, wrap: bool = False, tabular: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty('role', role)
    widget.setWordWrap(wrap)
    if tabular:
        font = widget.font()
        font.setFeature(QFont.Tag('tnum'), 1)
        widget.setFont(font)
    return widget


def rule(strong: bool = False) -> QFrame:
    widget = QFrame()
    widget.setProperty('role', 'rule-strong' if strong else 'rule')
    return widget


def button(text: str, role: str | None = None, icon: str | None = None, demo: str | None = None) -> QPushButton:
    widget = QPushButton(text)
    if role:
        widget.setProperty('role', role)
    if demo:
        widget.setProperty('demo', demo)
    if icon:
        on = C['on_accent'] if role == 'primary' else C['ink']
        widget.setIcon(QIcon(T.icon_pixmap(ICONS, icon, on, T.SIZE['icon'], ratio())))
        widget.setIconSize(QSize(T.SIZE['icon'], T.SIZE['icon']))
        widget.setText(' ' + text)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget


class Badge(QFrame):
    """Status = shape icon + word on a tint, in the status colour (never colour alone)."""

    def __init__(self, status: str, word: str):
        super().__init__()
        self.setProperty('status', status)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 0, 9, 0)
        row.setSpacing(5)
        row.addWidget(icon_label(S[status]['icon'], S[status]['fg'], 14))
        row.addWidget(label(word, 'badge'))
        self.setFixedHeight(T.SIZE['badge'])
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(word)


class RangeStrip(QWidget):
    """The signature move: where a reading sits against its healthy range, like a lab result.
    A neutral scale, the healthy band on it, and a tick for the value in the row's status colour."""

    def __init__(self, scale_lo, scale_hi, band_lo, band_hi, value, status):
        super().__init__()
        self.args = (scale_lo, scale_hi, band_lo, band_hi, value, status)
        self.setFixedSize(T.SIZE['range'], 18)

    def paintEvent(self, _event):
        lo, hi, blo, bhi, value, status = self.args
        w, h = self.width(), self.height()
        x = lambda v: 1 + (w - 2) * (min(max(v, lo), hi) - lo) / (hi - lo)   # noqa: E731
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(C['range_track']))
        p.drawRoundedRect(QRectF(0, h / 2 - 3, w, 6), 3, 3)
        p.setBrush(QColor(C['range_band']))
        p.drawRoundedRect(QRectF(x(blo), h / 2 - 3, x(bhi) - x(blo), 6), 3, 3)
        p.setBrush(QColor(S[status]['fg']))
        p.drawRoundedRect(QRectF(x(value) - 1.5, 1, 3, h - 2), 1.5, 1.5)
        p.end()


# ---------------------------------------------------------------- the shell

def app_mark(size: int = 22) -> QLabel:
    """The app icon redrawn for the new palette: the pulse line in white on a petrol square (drawn, no file)."""
    r = ratio()
    pix = QPixmap(round(size * r), round(size * r))
    pix.setDevicePixelRatio(r)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(C['accent']))
    p.drawRoundedRect(QRectF(0, 0, size, size), 5, 5)
    k = size / 64
    path = QPainterPath(QPointF(10 * k, 34 * k))
    for px, py in ((22, 34), (27, 20), (34, 46), (40, 27), (44, 34), (54, 34)):
        path.lineTo(QPointF(px * k, py * k))
    pen = QPen(QColor(C['on_accent']), 5 * k)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.drawPath(path)
    p.end()
    widget = QLabel()
    widget.setPixmap(pix)
    return widget


def nav_button(icon: str, title: str, checked: bool = False) -> QPushButton:
    widget = QPushButton(' ' + title)
    widget.setProperty('nav', True)
    widget.setCheckable(True)
    widget.setChecked(checked)
    qicon = QIcon()
    qicon.addPixmap(T.icon_pixmap(ICONS, icon, C['rail_text'], T.SIZE['icon'], ratio()), QIcon.Mode.Normal,
                    QIcon.State.Off)
    qicon.addPixmap(T.icon_pixmap(ICONS, icon, C['ink'], T.SIZE['icon'], ratio()), QIcon.Mode.Normal, QIcon.State.On)
    widget.setIcon(qicon)
    widget.setIconSize(QSize(T.SIZE['icon'], T.SIZE['icon']))
    widget.setAccessibleName(title)
    return widget


def sidebar(t: dict) -> QFrame:
    bar = QFrame()
    bar.setObjectName('Sidebar')
    bar.setFixedWidth(T.SIZE['sidebar'])
    col = QVBoxLayout(bar)
    col.setContentsMargins(T.SPACE[3], T.SPACE[4], 0, T.SPACE[3])
    col.setSpacing(2)
    head = QHBoxLayout()
    head.setContentsMargins(4, 0, 0, T.SPACE[3])
    head.setSpacing(T.SPACE[2])
    head.addWidget(app_mark())
    name = QLabel(t['app'])
    name.setObjectName('AppName')
    head.addWidget(name, 1)
    col.addLayout(head)
    for number, (icon, title) in enumerate(t['nav_top']):
        col.addWidget(nav_button(icon, title, checked=number == 0))
    for group, items in zip(t['groups'], (t['nav_net'], t['nav_pc'])):
        col.addSpacing(T.SPACE[3])
        g = label(group, 'group')
        g.setContentsMargins(12, 0, 0, 4)
        col.addWidget(g)
        for icon, title in items:
            col.addWidget(nav_button(icon, title))
    col.addStretch(1)
    col.addWidget(nav_button('settings', t['settings']))
    return bar


# ---------------------------------------------------------------- the Overview page

def cells(widgets) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(T.SPACE[4])
    for width, widget in zip(COLS, widgets):
        box = QWidget()
        box.setFixedWidth(width)
        box.setMinimumHeight(T.SIZE['badge'])
        inner = QHBoxLayout(box)
        inner.setContentsMargins(0, 0, 0, 0)
        if isinstance(widget, QLabel):
            widget.setMinimumHeight(T.SIZE['badge'])         # text lines up with the badge's middle
        inner.addWidget(widget, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        row.addWidget(box)
    row.addStretch(1)
    return row


def report_table(t: dict) -> QWidget:
    table = QWidget()
    col = QVBoxLayout(table)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(0)
    head = cells([label(text, 'head') for text in t['head']])
    head.setContentsMargins(0, 0, 0, T.SPACE[2])
    col.addLayout(head)
    col.addWidget(rule(strong=True))
    for status, name, result, healthy, rng, reason in t['rows']:
        row = QWidget()
        row.setMinimumHeight(T.SIZE['row'])
        rcol = QVBoxLayout(row)
        rcol.setContentsMargins(0, T.SPACE[2], 0, T.SPACE[2])
        rcol.setSpacing(2)
        limited = status == 'limited'
        result_label = label(result, 'dim' if limited else 'cell', tabular=True)
        if not limited:
            result_label.setStyleSheet('font-weight: 500;')
        strip = RangeStrip(*rng, status) if rng else label('', 'small')
        rcol.addLayout(cells([Badge(status, t['words'][status]), label(name, 'cell'), result_label,
                              label(healthy, 'small', tabular=True), strip]))
        if reason:
            why = QHBoxLayout()
            why.setContentsMargins(COLS[0] + T.SPACE[4], 0, 0, 0)
            why.addWidget(label(reason, 'small'), 1)
            rcol.addLayout(why)
        col.addWidget(row)
        col.addWidget(rule())
    return table


def limited_note(t: dict) -> QFrame:
    note = QFrame()
    note.setProperty('role', 'note')
    row = QHBoxLayout(note)
    row.setContentsMargins(T.SPACE[3], T.SPACE[2], T.SPACE[2], T.SPACE[2])
    row.setSpacing(T.SPACE[3])
    row.addWidget(icon_label('circle-dashed', S['limited']['fg']))
    text = label(t['note'], 'body', wrap=True)
    text.setStyleSheet(f'color: {S["limited"]["fg"]};')
    row.addWidget(text, 1)
    row.addWidget(button(t['note_button'], icon='hard-drive-download'))
    return note


class LegendKey(QWidget):
    """A drawn legend key (line, triangle or band), never a text glyph."""

    def __init__(self, kind: str):
        super().__init__()
        self.kind = kind
        self.setFixedSize(18, 12)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.kind == 'line':
            p.setPen(QPen(QColor(C['accent']), 2))
            p.drawLine(QPointF(1, 6), QPointF(17, 6))
        elif self.kind == 'mark':
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(S['warning']['fg']))
            p.drawPolygon(QPolygonF([QPointF(9, 1), QPointF(15, 11), QPointF(3, 11)]))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['range_band']))
            p.drawRect(QRectF(1, 2, 16, 8))
        p.end()


def latency_chart(t: dict) -> QWidget:
    rnd = random.Random(7)
    seconds = 600
    lost = sorted(rnd.sample(range(350, 392), 15) + [61, 188, 455, 517])       # 19 lost pings
    line, marks = QLineSeries(), QScatterSeries()
    for s in range(seconds):
        if s in lost:
            marks.append(s, 152)
            continue
        base = 22 + rnd.gauss(0, 2.5)
        if 340 <= s <= 395:
            base += 70 * (1 - abs(s - 368) / 30) if abs(s - 368) < 30 else 15
        line.append(s, max(8.0, base))
    upper, lower = QLineSeries(), QLineSeries()
    upper.append(0, 80), upper.append(seconds, 80)
    lower.append(0, 0), lower.append(seconds, 0)
    band = QAreaSeries(upper, lower)
    upper.setParent(band)                                   # QAreaSeries does not own its edges; Python would free them
    lower.setParent(band)
    soft = QColor(C['range_band'])
    soft.setAlpha(120)                                      # the band is context, the line is the content
    band.setBrush(QBrush(soft))
    band.setPen(QPen(Qt.PenStyle.NoPen))
    line.setPen(QPen(QColor(C['accent']), 1.6))
    marks.setMarkerShape(QScatterSeries.MarkerShape.MarkerShapeTriangle)
    marks.setMarkerSize(9)
    marks.setColor(QColor(S['warning']['fg']))
    marks.setBorderColor(QColor(S['warning']['fg']))

    chart = QChart()
    chart.setBackgroundVisible(False)
    chart.setMargins(QMargins(0, 4, 18, 0))           # room for the last time label
    chart.layout().setContentsMargins(0, 0, 0, 0)
    chart.legend().hide()
    for series in (band, line, marks):
        chart.addSeries(series)
    axis_font = T.ui_font('small', tabular=True)
    x = QCategoryAxis()
    x.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
    for i, minute in enumerate(range(22, 33, 2)):
        x.append(f'14:{minute}', i * 120)
    x.setRange(0, seconds)
    y = QValueAxis()
    y.setRange(0, 160)
    y.setTickCount(5)
    y.setLabelFormat('%d ms')
    for axis, side in ((x, Qt.AlignmentFlag.AlignBottom), (y, Qt.AlignmentFlag.AlignLeft)):
        axis.setLabelsFont(axis_font)
        axis.setLabelsColor(QColor(C['ink_muted']))
        axis.setGridLineColor(QColor(C['rule']))
        axis.setLinePen(QPen(QColor(C['rule_strong']), 1))
        chart.addAxis(axis, side)
        for series in (band, line, marks):
            series.attachAxis(axis)
    x.setGridLineVisible(False)
    view = QChartView(chart)
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    view.setStyleSheet('background: transparent;')
    view.setFixedHeight(168)

    box = QWidget()
    col = QVBoxLayout(box)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(T.SPACE[2])
    top = QHBoxLayout()
    top.addWidget(label(t['chart'], 'section'))
    top.addStretch(1)
    for kind, text in zip(('line', 'mark', 'band'), t['legend']):
        top.addWidget(LegendKey(kind))
        top.addWidget(label(text, 'small'))
        top.addSpacing(T.SPACE[3])
    col.addLayout(top)
    col.addWidget(view)
    return box


def overview_page(t: dict) -> QWidget:
    page = QWidget()
    page.setObjectName('Page')
    page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    m = T.SIZE['page_margin']
    col = QVBoxLayout(page)
    col.setContentsMargins(m, 28, m, 24)
    col.setSpacing(0)

    head = QHBoxLayout()
    head.setSpacing(T.SPACE[5])
    words = QVBoxLayout()
    words.setSpacing(T.SPACE[1])
    line1 = QHBoxLayout()
    line1.setSpacing(T.SPACE[3])
    line1.addWidget(icon_label('octagon-x', S['critical']['fg'], T.SIZE['icon_verdict']))
    verdict = label(t['verdict'], 'verdict')
    verdict.setProperty('verdict', 'critical')
    line1.addWidget(verdict, 1)
    words.addLayout(line1)
    summary = label(t['summary'], 'body')
    summary.setContentsMargins(T.SIZE['icon_verdict'] + T.SPACE[3], 0, 0, 0)
    words.addWidget(summary)
    meta = label(t['meta'], 'small', tabular=True)
    meta.setContentsMargins(T.SIZE['icon_verdict'] + T.SPACE[3], T.SPACE[1], 0, 0)
    words.addWidget(meta)
    head.addLayout(words, 1)
    buttons = QHBoxLayout()
    buttons.setSpacing(T.SPACE[2])
    buttons.addWidget(button(t['secondary'], icon='copy'))
    buttons.addWidget(button(t['primary'], 'primary', icon='folder-tree'))
    head.addLayout(buttons)
    head.setAlignment(buttons, Qt.AlignmentFlag.AlignTop)
    col.addLayout(head)
    col.addSpacing(T.SPACE[5])
    col.addWidget(report_table(t))
    col.addSpacing(T.SPACE[3])
    col.addWidget(limited_note(t))
    col.addSpacing(T.SPACE[5])
    col.addWidget(latency_chart(t))
    col.addStretch(1)
    return page


def app_window(t: dict) -> QFrame:
    window = QFrame()
    window.setObjectName('Window')
    window.setFixedSize(WINDOW)
    window.setStyleSheet(f'QFrame#Window {{ background: {C["paper"]}; border: 1px solid {C["outline"]}; }}')
    row = QHBoxLayout(window)
    row.setContentsMargins(1, 1, 1, 1)
    row.setSpacing(0)
    row.addWidget(sidebar(t))
    row.addWidget(overview_page(t), 1)
    return window


# ---------------------------------------------------------------- the specimen strip (not part of the app)

def demo_qss(qss: str) -> str:
    """The app's own rules with :hover / :focus / :pressed turned into a ``demo`` property, so one static picture can
    show every state with exactly the same values."""
    for state in ('hover', 'focus', 'pressed'):
        qss = re.sub(rf':{state}\b', f'[demo="{state}"]', qss)
    return qss


def focus_ring(widget: QWidget) -> QFrame:
    """How the implementation's proxy style will draw keyboard focus: a ring outside the button, with a gap."""
    ring = QFrame()
    ring.setObjectName('Ring')
    r = T.FOCUS_RING
    ring.setStyleSheet(f'QFrame#Ring {{ border: {r["width"]}px solid {C[r["colour"]]}; '
                       f'border-radius: {r["radius"]}px; }}')
    lay = QHBoxLayout(ring)
    gap = r['gap']                                          # the frame's own border is already outside this
    lay.setContentsMargins(gap, gap, gap, gap)
    widget.setFixedSize(widget.sizeHint())
    lay.addWidget(widget)
    ring.setFixedSize(widget.sizeHint() + QSize(2 * (gap + r['width']), 2 * (gap + r['width'])))
    return ring


def specimen(t: dict, qss: str) -> QFrame:
    sheet = QFrame()
    sheet.setObjectName('Specimen')
    sheet.setFixedWidth(WINDOW.width())
    sheet.setStyleSheet(demo_qss(qss) + f'\nQFrame#Specimen {{ background: {C["sheet"]}; '
                                        f'border: 1px solid {C["outline"]}; }}')
    outer = QVBoxLayout(sheet)
    outer.setContentsMargins(T.SPACE[5], T.SPACE[4], T.SPACE[5], T.SPACE[5])
    outer.setSpacing(T.SPACE[4])
    outer.addWidget(label(t['spec_title'].format(mode=t['modes'][T.MODE]), 'head'))
    row = QHBoxLayout()
    row.setSpacing(T.SPACE[6])
    outer.addLayout(row)

    def column(title, width):
        box = QWidget()
        box.setFixedWidth(width)
        col = QVBoxLayout(box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(T.SPACE[2])
        col.addWidget(label(title, 'section'))
        col.addWidget(rule())
        row.addWidget(box, 0, Qt.AlignmentFlag.AlignTop)
        return col

    types = column(t['spec_heads'][0], 446)
    grid = QGridLayout()
    grid.setHorizontalSpacing(T.SPACE[4])
    grid.setVerticalSpacing(T.SPACE[2])
    for i, (caption, role, sample) in enumerate(t['type_rows']):
        grid.addWidget(label(caption, 'small'), i, 0, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(label(sample, role, tabular=role == 'cell'), i, 1)
    grid.setColumnStretch(1, 1)
    types.addLayout(grid)

    buttons = column(t['spec_heads'][1], 292)
    grid = QGridLayout()
    grid.setHorizontalSpacing(T.SPACE[3])
    grid.setVerticalSpacing(T.SPACE[2])
    for i, state in enumerate(t['states']):
        grid.addWidget(label(state, 'small'), i, 0)
        for j, role in enumerate(('primary', None)):
            demo = {1: 'hover', 3: 'pressed'}.get(i)
            b = button(t['btn'][j], role, demo=demo)
            b.setEnabled(i != 4)
            grid.addWidget(focus_ring(b) if i == 2 else b, i, j + 1)
    buttons.addLayout(grid)

    status = column(t['spec_heads'][2], 150)
    for key in ('good', 'warning', 'critical', 'limited'):
        status.addWidget(Badge(key, t['words'][key]), 0, Qt.AlignmentFlag.AlignLeft)
    status.addWidget(label(t['checking'], 'small'))
    status.addWidget(RangeStrip(0, 200, 0, 80, 24, 'good'))
    status.addWidget(RangeStrip(0, 100, 10, 100, 2, 'critical'))

    palette = column(t['spec_heads'][3], 150)
    for key, name in t['swatches']:
        line = QHBoxLayout()
        line.setSpacing(T.SPACE[2])
        chip = QFrame()
        chip.setFixedSize(18, 18)
        chip.setStyleSheet(f'background: {C[key]}; border: 1px solid {C["rule_strong"]}; border-radius: 3px;')
        line.addWidget(chip)
        line.addWidget(label(f'{name}  {C[key].upper()}', 'small'), 1)
        palette.addLayout(line)
    row.addStretch(1)
    return sheet


# ---------------------------------------------------------------- the setup window's appearance step

SETUP = {
    'title': 'Set up Health Multitool',
    'heading': 'Choose how it looks',
    'choices': [('system', 'System', 'Follows your Windows setting (now Light).'),
                ('light', 'Light', 'Light pages, dark sidebar.'),
                ('dark', 'Dark', 'Dark pages and sidebar.')],
    'later': 'You can change this later in Settings.',
    'step': 'Step 2 of 3',
    'back': 'Back', 'continue': 'Continue',
}


class MiniPreview(QWidget):
    """A tiny drawing of the app in a mode (System = half light, half dark). Pure painting, no screenshot."""

    def __init__(self, kind: str):
        super().__init__()
        self.kind = kind
        self.setFixedSize(132, 76)

    def _draw(self, p: QPainter, mode: str, clip: QRectF):
        c, s = T.PALETTES[mode]['colours'], T.PALETTES[mode]['status']
        p.save()
        p.setClipRect(clip)
        w, h = self.width(), self.height()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c['paper']))
        p.drawRect(QRectF(0, 0, w, h))
        p.setBrush(QColor(c['rail']))
        p.drawRect(QRectF(0, 0, 30, h))
        p.setBrush(QColor(c['paper']))
        p.drawRoundedRect(QRectF(5, 14, 30, 7), 2, 2)          # the selected "paper tab"
        p.setBrush(QColor(c['ink']))
        p.drawRoundedRect(QRectF(40, 10, 58, 6), 2, 2)         # the verdict line
        p.setBrush(QColor(c['accent']))
        p.drawRoundedRect(QRectF(104, 9, 22, 8), 2, 2)         # the primary button
        for row, key in enumerate(('critical', 'good', 'good', 'limited')):
            y = 26 + row * 11
            p.setBrush(QColor(s[key]['tint']))
            p.drawRoundedRect(QRectF(40, y, 16, 6), 2, 2)
            p.setBrush(QColor(c['ink_muted']))
            p.drawRect(QRectF(62, y + 2, 40, 2))
            p.setBrush(QColor(c['rule']))
            p.drawRect(QRectF(40, y + 8.5, 86, 1))
        p.restore()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        if self.kind == 'system':
            self._draw(p, 'light', QRectF(0, 0, w / 2, h))
            self._draw(p, 'dark', QRectF(w / 2, 0, w / 2, h))
        else:
            self._draw(p, self.kind, QRectF(0, 0, w, h))
        p.setPen(QPen(QColor(C['rule_strong']), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 3, 3)
        p.end()


def appearance_card(key: str, name: str, text: str, checked: bool) -> QPushButton:
    card = QPushButton()
    card.setProperty('choice', True)
    card.setCheckable(True)
    card.setChecked(checked)
    card.setAccessibleName(f'{name}. {text}')
    col = QVBoxLayout(card)
    col.setContentsMargins(T.SPACE[3], T.SPACE[3], T.SPACE[3], T.SPACE[3])
    col.setSpacing(T.SPACE[2])
    col.addWidget(MiniPreview(key), 0, Qt.AlignmentFlag.AlignHCenter)
    top = QHBoxLayout()
    top.setSpacing(T.SPACE[2])
    title = label(name, 'section')
    top.addWidget(title, 1)
    if checked:                                             # selected = border + tint + a check shape, not colour alone
        top.addWidget(icon_label('circle-check', C['accent']))
    col.addLayout(top)
    words = label(text, 'small', wrap=True)
    col.addWidget(words)
    col.addStretch(1)
    for child in card.findChildren(QWidget):                # clicks go to the card
        child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    card.setFixedSize(164, 182)
    return card


def setup_step(selected: str) -> QFrame:
    t = SETUP
    window = QFrame()
    window.setObjectName('Window')
    window.setStyleSheet(f'QFrame#Window {{ background: {C["paper"]}; border: 1px solid {C["outline"]}; }}')
    window.setFixedSize(600, 372)
    col = QVBoxLayout(window)
    col.setContentsMargins(28, 24, 28, 20)
    col.setSpacing(T.SPACE[4])
    col.addWidget(label(t['heading'], 'title'))
    row = QHBoxLayout()
    row.setSpacing(T.SPACE[3])
    for key, name, text in t['choices']:
        row.addWidget(appearance_card(key, name, text, key == selected))
    row.addStretch(1)
    col.addLayout(row)
    col.addWidget(label(t['later'], 'small'))
    col.addStretch(1)
    foot = QHBoxLayout()
    foot.addWidget(label(t['step'], 'small'))
    foot.addStretch(1)
    foot.addWidget(button(t['back']))
    foot.addWidget(button(t['continue'], 'primary'))
    col.addLayout(foot)
    return window


def grab_setup(mode: str, selected: str):
    T.set_mode(mode)
    QApplication.instance().setStyleSheet(T.build_qss())
    widget = setup_step(selected)
    widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    widget.show()
    widget.setFocus()
    for _ in range(3):
        QApplication.processEvents()
    picture = widget.grab()
    widget.close()
    return picture


def render_setup() -> Path:
    """Two setup windows side by side: as it opens (System chosen, the OS is light) and after clicking Dark (the
    window itself re-styles at once: the live preview)."""
    left, right = grab_setup('light', 'system'), grab_setup('dark', 'dark')
    r = ratio()
    gap = 24
    out = QPixmap(round((left.width() / r + right.width() / r + 3 * gap) * r), round((left.height() / r + 2 * gap) * r))
    out.setDevicePixelRatio(r)
    out.fill(QColor(T.LIGHT_COLOURS['canvas']))
    p = QPainter(out)
    p.drawPixmap(QPointF(gap, gap), left)
    p.drawPixmap(QPointF(2 * gap + left.width() / r, gap), right)
    p.end()
    path = OUT / 'style-tile-setup.png'
    if not out.save(str(path)):
        raise SystemExit(f'Could not save {path}')
    return path


# ---------------------------------------------------------------- render

def render(lang: str, mode: str = 'light') -> Path:
    T.set_mode(mode)                                        # refills C / S in place; everything below reads them
    t = TEXTS[lang]
    qss = T.build_qss()
    QApplication.instance().setStyleSheet(qss)
    canvas = QWidget()
    canvas.setObjectName('Canvas')
    canvas.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    canvas.setStyleSheet(f'QWidget#Canvas {{ background: {C["canvas"]}; }}')
    col = QVBoxLayout(canvas)
    col.setContentsMargins(T.SPACE[5], T.SPACE[5], T.SPACE[5], T.SPACE[5])
    col.setSpacing(T.SPACE[5])
    col.addWidget(app_window(t))
    col.addWidget(specimen(t, qss))
    canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    canvas.show()                                           # offscreen platform: nothing appears on the desktop
    canvas.setFocus()
    canvas.adjustSize()
    for _ in range(3):
        QApplication.processEvents()
    name = 'style-tile' + ('-dark' if mode == 'dark' else '') + ('' if lang == 'en' else f'-{lang}')
    path = OUT / f'{name}.png'
    if not canvas.grab().save(str(path)):
        raise SystemExit(f'Could not save {path}')
    canvas.close()
    return path


def main(argv: list[str]) -> int:
    app = QApplication(sys.argv[:1])
    missing = T.load_fonts(ASSETS / 'fonts')
    if missing:
        print('Fonts that did not load:', ', '.join(missing))
        return 1
    app.setFont(T.ui_font('body'))
    if argv == ['setup'] or not argv:
        print('Saved', render_setup().relative_to(ROOT))
        if argv:
            return 0
    modes = [a for a in argv if a in T.PALETTES] or list(T.PALETTES)
    langs = [a for a in argv if a in TEXTS] or list(TEXTS)
    for mode in modes:
        for lang in langs:
            print('Saved', render(lang, mode).relative_to(ROOT))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
