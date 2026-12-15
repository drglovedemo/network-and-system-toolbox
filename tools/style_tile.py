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
                               QProgressBar, QSizePolicy, QVBoxLayout, QWidget)

from core import theme_next as T  # noqa: E402

ASSETS = ROOT / 'docs' / 'design' / 'assets'
ICONS = ASSETS / 'icons'
OUT = ROOT / 'docs' / 'design'
C, S = T.COLOURS, T.STATUS
WINDOW = QSize(1200, 960)
COLS = (112, 214, 164, 160, T.SIZE['range'])          # status | check | result | healthy range | range strip

AFTER_LAYOUT: list = []                                 # things that need final positions (chart run labels)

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
            ('critical', 'System drive (C:)', '9 GB free of 476 GB', 'at least 10 % free', (0, 100, 10, 100, 2, '0 %', '100 % free'),
             'Only 2 % is free. Windows needs room for updates and its swap file.'),
            ('warning', 'Lost pings, last 10 min', '3.2 %', 'under 1 %', (0, 5, 0, 1, 3.2, '0 %', '5 %'),
             '19 of 600 pings got no answer. Calls and games may stutter.'),
            ('good', 'Internet latency', '24 ms', 'under 80 ms', (0, 200, 0, 80, 24, '0 ms', '200 ms'), ''),
            ('good', 'Wi-Fi signal', '−61 dBm', 'stronger than −70 dBm', (-90, -30, -70, -30, -61, '−90 dBm', '−30 dBm'), ''),
            ('good', 'Memory in use', '11.2 of 16 GB', 'under 85 %', (0, 100, 0, 85, 70, '0 %', '100 %'), ''),
            ('good', 'Processor busy', '12 %', 'under 85 %', (0, 100, 0, 85, 12, '0 %', '100 %'), ''),
            ('limited', 'GPU temperature', 'Not available', 'under 83 °C', None,
             'Needs NVIDIA’s nvidia-smi tool, which comes with the graphics driver.'),
            ('limited', 'Disk health', 'OK by Windows’ own flag', 'no warnings', None,
             'Install smartmontools to read the drive’s full health report.'),
        ],
        'note': ('Limited:', '2 checks can’t see everything here. Install the helper programs to see them.'),
        'healthy': 'healthy',
        'lost': '{n} lost',
        'states_title': 'Page states (same tokens in both modes)',
        'state_heads': ('Loading', 'Empty', 'Error'),
        'loading': ('Checking your computer…', 'Reading 3 of 8 checks', 'Checking…',
                    ('Internet latency', 'Memory in use', 'GPU temperature')),
        'empty': ('Nothing scanned yet', 'Scan a drive to see which folders take up the most space.', 'Scan drive C:'),
        'error': ('The speed test couldn’t start.',
                  'None of the test servers answered. Check that you’re online, then try again.', 'Try again'),
        'note_button': 'Install helpers',
        'chart': 'Latency, last 10 minutes',
        'legend': ('Latency', 'Lost pings (count)', 'Healthy (under 80 ms)'),
        'spec_title': 'Style tile (proposal): lab-report direction, {mode} mode · IBM Plex Sans + Plex Mono · '
                      'Lucide icons',
        'modes': {'light': 'light', 'dark': 'dark'},
        'spec_heads': ('Type', 'Buttons', 'Status', 'Palette'),
        'type_rows': [('Verdict 26/600', 'verdict', 'Drive almost full.'),
                      ('Section 15/600', 'section', 'Latency, last 10 minutes'),
                      ('Body 14/400', 'body', 'The internet works but drops pings.'),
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
            ('critical', 'Unidad del sistema (C:)', '9 GB libres de 476 GB', 'al menos 10 % libre', (0, 100, 10, 100, 2, '0 %', '100 % libre'),
             'Solo queda 2 % libre. Windows necesita espacio para actualizaciones y su archivo de intercambio.'),
            ('warning', 'Pings perdidos, últimos 10 min', '3.2 %', 'menos de 1 %', (0, 5, 0, 1, 3.2, '0 %', '5 %'),
             '19 de 600 pings no tuvieron respuesta. Las llamadas y los juegos pueden trabarse.'),
            ('good', 'Latencia de internet', '24 ms', 'menos de 80 ms', (0, 200, 0, 80, 24, '0 ms', '200 ms'), ''),
            ('good', 'Señal Wi-Fi', '−61 dBm', 'más fuerte que −70 dBm', (-90, -30, -70, -30, -61, '−90 dBm', '−30 dBm'), ''),
            ('good', 'Memoria en uso', '11.2 de 16 GB', 'menos de 85 %', (0, 100, 0, 85, 70, '0 %', '100 %'), ''),
            ('good', 'Procesador ocupado', '12 %', 'menos de 85 %', (0, 100, 0, 85, 12, '0 %', '100 %'), ''),
            ('limited', 'Temperatura de la GPU', 'No disponible', 'menos de 83 °C', None,
             'Necesita la herramienta nvidia-smi de NVIDIA, que viene con el controlador de video.'),
            ('limited', 'Salud del disco', 'Bien según Windows', 'sin avisos', None,
             'Instala smartmontools para leer el reporte completo de la unidad.'),
        ],
        'note': ('Limitado:', '2 revisiones no pueden ver todo aquí. Instala los programas auxiliares para verlas.'),
        'healthy': 'sano',
        'lost': '{n} perdidos',
        'states_title': 'Estados de una página (los mismos tokens en ambos modos)',
        'state_heads': ('Cargando', 'Vacío', 'Error'),
        'loading': ('Revisando tu computadora…', 'Leyendo 3 de 8 revisiones', 'Revisando…',
                    ('Latencia de internet', 'Memoria en uso', 'Temperatura de la GPU')),
        'empty': ('Todavía no hay nada escaneado', 'Escanea una unidad para ver qué carpetas ocupan más espacio.',
                  'Escanear unidad C:'),
        'error': ('La prueba de velocidad no pudo empezar.',
                  'Ningún servidor de prueba respondió. Revisa que tengas internet y vuelve a intentarlo.',
                  'Reintentar'),
        'note_button': 'Instalar auxiliares',
        'chart': 'Latencia, últimos 10 minutos',
        'legend': ('Latencia', 'Pings perdidos (cantidad)', 'Sano (menos de 80 ms)'),
        'modes': {'light': 'claro', 'dark': 'oscuro'},
        'spec_title': 'Style tile (propuesta): reporte de laboratorio, modo {mode} · IBM Plex Sans + Plex Mono · '
                      'íconos Lucide',
        'spec_heads': ('Tipografía', 'Botones', 'Estado', 'Paleta'),
        'type_rows': [('Veredicto 26/600', 'verdict', 'Unidad casi llena.'),
                      ('Sección 15/600', 'section', 'Latencia, últimos 10 minutos'),
                      ('Texto 14/400', 'body', 'Internet funciona, pero pierde pings.'),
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
    Top: the word "healthy" over the healthy END of the scale (so lower-is-better and higher-is-better read without
    colour). Middle: the neutral scale, the healthy band on it, a tick for the value in the row's status colour.
    Bottom: the two ends of the scale with units."""

    def __init__(self, lo, hi, band_lo, band_hi, value, lo_text, hi_text, status, healthy):
        super().__init__()
        self.args = (lo, hi, band_lo, band_hi, value, lo_text, hi_text, status, healthy)
        self.setFixedSize(T.SIZE['range'], 44)

    def paintEvent(self, _event):
        lo, hi, blo, bhi, value, lo_text, hi_text, status, healthy = self.args
        w = self.width()
        x = lambda v: 1 + (w - 2) * (min(max(v, lo), hi) - lo) / (hi - lo)   # noqa: E731
        track_y = 18
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(T.ui_font('small', tabular=True))
        p.setPen(QColor(C['ink_muted']))
        left = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        p.drawText(QRectF(0, 28, w, 16), left, lo_text)
        p.drawText(QRectF(0, 28, w, 16), right, hi_text)
        word = T.ui_font('small')
        word.setWeight(QFont.Weight.Medium)
        p.setFont(word)
        p.setPen(QColor(C['ink']))
        if blo <= lo:                                       # healthy at the low end (lower is better)
            p.drawText(QRectF(x(blo), 0, w, 15), left, healthy)
        elif bhi >= hi:                                     # healthy at the high end (higher is better)
            p.drawText(QRectF(0, 0, x(bhi), 15), right, healthy)
        else:
            p.drawText(QRectF(x(blo), 0, x(bhi) - x(blo), 15), Qt.AlignmentFlag.AlignCenter, healthy)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(C['range_track']))
        p.drawRoundedRect(QRectF(0, track_y, w, 6), 3, 3)
        p.setBrush(QColor(C['range_band']))
        p.drawRoundedRect(QRectF(x(blo), track_y, x(bhi) - x(blo), 6), 3, 3)
        p.setBrush(QColor(S[status]['fg']))
        p.drawRoundedRect(QRectF(x(value) - 1.5, track_y - 5, 3, 16), 1.5, 1.5)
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
    qicon.addPixmap(T.icon_pixmap(ICONS, icon, C['rail_strong'], T.SIZE['icon'], ratio()), QIcon.Mode.Normal,
                    QIcon.State.On)
    widget.setIcon(qicon)
    widget.setIconSize(QSize(T.SIZE['icon'], T.SIZE['icon']))
    widget.setAccessibleName(title)
    return widget


def sidebar(t: dict) -> QFrame:
    bar = QFrame()
    bar.setObjectName('Sidebar')
    bar.setFixedWidth(T.SIZE['sidebar'])
    col = QVBoxLayout(bar)
    col.setContentsMargins(T.SPACE[2], T.SPACE[4], T.SPACE[2], T.SPACE[3])
    col.setSpacing(1)
    head = QHBoxLayout()
    head.setContentsMargins(8, 0, 0, T.SPACE[3])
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
        g = label(group, 'group')                           # small caps, dim, not collapsible
        font = T.ui_font('label')
        font.setCapitalization(QFont.Capitalization.SmallCaps)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.6)
        g.setFont(font)
        g.setContentsMargins(12, 0, 0, 2)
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
        grid = QGridLayout(row)                             # the reason runs under check..range, beside the strip
        grid.setContentsMargins(0, T.SPACE[2], 0, T.SPACE[2])
        grid.setHorizontalSpacing(T.SPACE[4])
        grid.setVerticalSpacing(2)
        for i, width in enumerate(COLS):
            grid.setColumnMinimumWidth(i, width)
        grid.setColumnStretch(len(COLS), 1)
        limited = status == 'limited'
        result_label = label(result, 'dim' if limited else 'cell', tabular=True)
        if not limited:
            result_label.setStyleSheet('font-weight: 500;')
        top = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        cells_ = [Badge(status, t['words'][status]), label(name, 'cell'), result_label,
                  label(healthy, 'small', tabular=True)]
        for i, widget in enumerate(cells_):
            if isinstance(widget, QLabel):
                widget.setMinimumHeight(T.SIZE['badge'])
            grid.addWidget(widget, 0, i, top)
        if rng:
            grid.addWidget(RangeStrip(*rng, status, t['healthy']), 0, 4, 2, 1, top)
        if reason:
            why = label(reason, 'small')                    # one line across check..healthy range (fits ES too)
            why.setFixedWidth(COLS[1] + COLS[2] + COLS[3] + 2 * T.SPACE[4])
            grid.addWidget(why, 1, 1, 1, 3, top)
        col.addWidget(row)
        col.addWidget(rule())
    return table


def limited_note(t: dict) -> QWidget:
    """An inline row, not a box: limited shape + bold "Limited:" + what is missing and how to get it."""
    note = QWidget()
    row = QHBoxLayout(note)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(T.SPACE[2])
    row.addWidget(icon_label('circle-dashed', S['limited']['fg']))
    word, reason = t['note']
    text = label(f'<span style="font-weight:600; color:{S["limited"]["fg"]}">{word}</span> {reason}', 'body', wrap=True)
    text.setTextFormat(Qt.TextFormat.RichText)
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
    runs = [(61, 1), (150, 3), (230, 6), (300, 2), (370, 3), (440, 2), (500, 1), (560, 1)]   # (start, length): 19
    lost = {start + i for start, length in runs for i in range(length)}
    line, marks = QLineSeries(), QScatterSeries()
    for start, length in runs:                              # one marker per run of consecutive lost pings
        marks.append(start + (length - 1) / 2, 172)
    for s in range(seconds):
        if s in lost:
            continue
        base = 22 + rnd.gauss(0, 2.5)
        if 200 <= s <= 320:
            base += 70 * (1 - abs(s - 234) / 30) if abs(s - 234) < 30 else 12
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
    y.setRange(0, 200)
    y.setTickCount(6)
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
    view.setFixedHeight(176)

    def run_labels():                                       # "3 lost" over each run longer than one ping
        for start, length in runs:
            if length < 2:
                continue
            item = chart.scene().addSimpleText(t['lost'].format(n=length), T.ui_font('small', tabular=True))
            item.setBrush(QColor(C['ink_muted']))
            at = chart.mapToPosition(QPointF(start + (length - 1) / 2, 172), marks)
            box = item.boundingRect()
            item.setPos(at.x() + 7, at.y() - box.height() / 2)
    AFTER_LAYOUT.append(run_labels)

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

    types = column(t['spec_heads'][0], 430)
    grid = QGridLayout()
    grid.setHorizontalSpacing(T.SPACE[4])
    grid.setVerticalSpacing(T.SPACE[2])
    for i, (caption, role, sample) in enumerate(t['type_rows']):
        grid.addWidget(label(caption, 'small'), i, 0, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(label(sample, role, tabular=role == 'cell'), i, 1)
    grid.setColumnStretch(1, 1)
    types.addLayout(grid)

    buttons = column(t['spec_heads'][1], 280)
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

    status = column(t['spec_heads'][2], T.SIZE['range'] + 4)
    for key in ('good', 'warning', 'critical', 'limited'):
        status.addWidget(Badge(key, t['words'][key]), 0, Qt.AlignmentFlag.AlignLeft)
    status.addWidget(label(t['checking'], 'small'))
    status.addWidget(RangeStrip(0, 200, 0, 80, 24, '0 ms', '200 ms', 'good', t['healthy']))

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


# ---------------------------------------------------------------- page states (loading, empty, error)

def state_panel(head: str, body: QWidget) -> QWidget:
    box = QWidget()
    col = QVBoxLayout(box)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(T.SPACE[2])
    col.addWidget(label(head, 'section'))
    frame = QFrame()
    frame.setObjectName('StatePage')
    frame.setStyleSheet(f'QFrame#StatePage {{ background: {C["paper"]}; border: 1px solid {C["rule_strong"]}; }}')
    frame.setFixedHeight(196)
    inner = QVBoxLayout(frame)
    inner.setContentsMargins(T.SPACE[5], T.SPACE[4], T.SPACE[5], T.SPACE[4])
    inner.addWidget(body)
    col.addWidget(frame)
    return box


def states_sheet(t: dict) -> QFrame:
    sheet = QFrame()
    sheet.setObjectName('States')
    sheet.setFixedWidth(WINDOW.width())
    sheet.setStyleSheet(f'QFrame#States {{ background: {C["sheet"]}; border: 1px solid {C["outline"]}; }}')
    outer = QVBoxLayout(sheet)
    outer.setContentsMargins(T.SPACE[5], T.SPACE[4], T.SPACE[5], T.SPACE[5])
    outer.setSpacing(T.SPACE[3])
    outer.addWidget(label(t['states_title'], 'head'))
    row = QHBoxLayout()
    row.setSpacing(T.SPACE[5])
    outer.addLayout(row)

    title, progress_text, checking, names = t['loading']
    body = QWidget()
    col = QVBoxLayout(body)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(T.SPACE[2])
    col.addWidget(label(title, 'title'))
    bar = QProgressBar()
    bar.setRange(0, 8)
    bar.setValue(3)
    bar.setTextVisible(False)
    col.addWidget(bar)
    col.addWidget(label(progress_text, 'small', tabular=True))
    for name in names:
        line = QHBoxLayout()
        line.setSpacing(T.SPACE[4])
        state = label(checking, 'small')
        state.setFixedWidth(84)
        line.addWidget(state)
        line.addWidget(label(name, 'cell'), 1)
        col.addLayout(line)
    col.addStretch(1)
    row.addWidget(state_panel(t['state_heads'][0], body), 1)

    title, text, action = t['empty']
    body = QWidget()
    col = QVBoxLayout(body)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(T.SPACE[2])
    col.addWidget(label(title, 'title'))
    col.addWidget(label(text, 'body', wrap=True))
    col.addSpacing(T.SPACE[2])
    col.addWidget(button(action, 'primary', icon='folder-tree'), 0, Qt.AlignmentFlag.AlignLeft)
    col.addStretch(1)
    row.addWidget(state_panel(t['state_heads'][1], body), 1)

    title, text, action = t['error']
    body = QWidget()
    col = QVBoxLayout(body)
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(T.SPACE[2])
    top = QHBoxLayout()
    top.setSpacing(T.SPACE[2])
    top.addWidget(icon_label('octagon-x', S['critical']['fg'], 20), 0, Qt.AlignmentFlag.AlignTop)
    top.addWidget(label(title, 'title', wrap=True), 1)
    col.addLayout(top)
    col.addWidget(label(text, 'body', wrap=True))
    col.addSpacing(T.SPACE[2])
    col.addWidget(button(action, 'primary'), 0, Qt.AlignmentFlag.AlignLeft)
    col.addStretch(1)
    row.addWidget(state_panel(t['state_heads'][2], body), 1)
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
        p.setBrush(QColor(c['rail_selected']))
        p.drawRect(QRectF(2, 14, 26, 7))                        # the selected tool: tint + marker bar
        p.setBrush(QColor(c['rail_accent']))
        p.drawRect(QRectF(2, 14, 2, 7))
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
    col.addWidget(states_sheet(t))
    canvas.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    canvas.show()                                           # offscreen platform: nothing appears on the desktop
    canvas.setFocus()
    canvas.adjustSize()
    for _ in range(3):
        QApplication.processEvents()
    while AFTER_LAYOUT:
        AFTER_LAYOUT.pop()()
    QApplication.processEvents()
    name = 'style-tile' + ('-dark' if mode == 'dark' else '') + ('' if lang == 'en' else f'-{lang}')
    path = OUT / f'{name}.png'
    side = canvas.findChild(QFrame, 'Sidebar')
    print(f'  sidebar needs {side.minimumSizeHint().height()} px (window minimum height is 480, target 720)')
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
