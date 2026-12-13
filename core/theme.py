"""The look of the whole app: the ONE palette, the style sheet and the app icon.

Direction (ARCHITECTURE.md section 7): a calm diagnostic instrument. Cool graphite, one muted steel-blue accent for
the main button, selection and the sidebar marker. The four status colours only ever mean status and are always shown
with a symbol and a word (``core.widgets.StatusBadge``). No gradients, glow, glass or shadows.
"""
from __future__ import annotations

import struct
import sys

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap

IS_MAC = sys.platform == 'darwin'

PALETTE = {
    'background': '#121417',    # cool graphite
    'surface': '#1b1e22',       # sidebar, panels
    'raised': '#23272c',        # buttons, inputs
    'hover': '#2c3137',
    'line': '#2c3036',          # separators only
    'text': '#e6e8eb',          # 15.0:1 on the background
    'dim': '#9aa1aa',           # dim text, control outlines (7.1:1)
    'faint': '#5d636b',         # disabled text
    'accent': '#6f9fd8',        # muted steel blue (6.7:1)
    'accent_hover': '#8db3e2',
    'meter': '#5b6470',         # the fill of usage meters: neutral, status is the badge's job
}
STATUS_COLOURS = {
    'good': '#5fb878',          # 7.6:1
    'warning': '#e0a83a',       # 8.6:1
    'critical': '#e5675a',      # 5.6:1
    'limited': '#8a919a',       # 5.8:1
}

# Native fonts: Segoe UI on Windows; the system font on a Mac (Qt counts a point as 1/72 inch there, so sizes scale).
FONT = '' if IS_MAC else "font-family: 'Segoe UI Variable Text', 'Segoe UI'; "
SCALE = 4 / 3 if IS_MAC else 1.0


def pt(size: float) -> str:
    return f'{size * SCALE:.1f}pt'


def mix(a: str, b: str, amount: float) -> str:
    """Colour a moved ``amount`` (0-1) of the way towards b."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * amount),
                  round(ca.green() + (cb.green() - ca.green()) * amount),
                  round(ca.blue() + (cb.blue() - ca.blue()) * amount)).name()


def _hover_steps(p: dict) -> str:
    """The in-between looks while a button's hover colour fades in or out over 100 ms (owner's button rule):
    ``core.widgets`` sets the ``hin`` property 1, 2 as the mouse comes and ``hout`` 2, 1 as it goes."""
    kinds = [
        ('QPushButton', {'background': (p['raised'], p['hover']), 'border-color': (p['line'], p['dim'])}),
        ('QPushButton[role="primary"]', {'background': (p['accent'], p['accent_hover']),
                                         'border-color': (p['accent'], p['accent_hover'])}),
        ('QPushButton[nav="true"]', {'background': (p['surface'], p['raised']), 'color': (p['dim'], p['text'])}),
    ]
    rules = []
    for selector, colours in kinds:
        for step in (1, 2):
            body = ' '.join(f'{name}: {mix(rest, hover, step / 3)};' for name, (rest, hover) in colours.items())
            rules.append(f'{selector}[hin="{step}"]:hover, {selector}[hout="{step}"] {{ {body} }}')
    return '\n'.join(rules)


def build_qss(p: dict = PALETTE, s: dict = STATUS_COLOURS) -> str:
    status_rules = '\n'.join(
        f'QLabel[status="{name}"] {{ color: {colour}; border: 1px solid {colour}; }}' for name, colour in s.items())
    verdict_rules = '\n'.join(
        f'QLabel[verdict="{name}"] {{ color: {colour}; }}' for name, colour in s.items())
    return f"""
* {{ {FONT}font-size: {pt(10)}; color: {p['text']}; }}
QMainWindow, QDialog, QWidget#Page, QStackedWidget {{ background: {p['background']}; }}
QWidget {{ background: transparent; }}
QDialog {{ background: {p['background']}; }}
QToolTip {{ background: {p['raised']}; color: {p['text']}; border: 1px solid {p['line']}; padding: 6px 8px; }}

QLabel[role="title"] {{ font-size: {pt(15)}; font-weight: 600; }}
QLabel[role="verdict"] {{ font-size: {pt(17)}; font-weight: 600; }}
QLabel[role="section"] {{ color: {p['dim']}; font-weight: 600; padding-top: 10px; }}
QLabel[role="dim"] {{ color: {p['dim']}; }}
QLabel[role="error"] {{ color: {s['critical']}; }}
QLabel[status] {{ border-radius: 4px; padding: 1px 7px; font-weight: 600; }}
{status_rules}
{verdict_rules}

QFrame#Sidebar {{ background: {p['surface']}; border-right: 1px solid {p['line']}; }}
QLabel#AppName {{ color: {p['dim']}; font-weight: 600; padding: 14px 16px 10px 16px; }}
QFrame[role="line"] {{ background: {p['line']}; border: none; max-height: 1px; min-height: 1px; }}

QPushButton {{ background: {p['raised']}; border: 1px solid {p['line']}; border-radius: 6px; padding: 6px 14px;
    min-height: 20px; }}
QPushButton:hover {{ background: {p['hover']}; border-color: {p['dim']}; }}
QPushButton:pressed {{ background: {mix(p['raised'], p['background'], 0.5)}; }}
QPushButton:focus {{ border-color: {p['accent']}; }}
QPushButton:disabled {{ color: {p['faint']}; background: {p['surface']}; border-color: {p['line']}; }}
QPushButton[role="primary"] {{ background: {p['accent']}; border-color: {p['accent']}; color: {p['background']};
    font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: {p['accent_hover']}; border-color: {p['accent_hover']}; }}
QPushButton[role="primary"]:pressed {{ background: {mix(p['accent'], p['background'], 0.25)}; }}
QPushButton[role="primary"]:focus {{ border-color: {p['text']}; }}
QPushButton[role="primary"]:disabled {{ background: {p['raised']}; color: {p['faint']}; border-color: {p['line']}; }}
QPushButton[nav="true"] {{ background: {p['surface']}; color: {p['dim']}; border: none; border-left: 3px solid transparent;
    border-radius: 0; text-align: left; padding: 8px 16px 8px 13px; }}
QPushButton[nav="true"]:hover {{ background: {p['raised']}; color: {p['text']}; }}
QPushButton[nav="true"]:checked {{ background: {mix(p['surface'], p['accent'], 0.12)}; color: {p['text']};
    border-left-color: {p['accent']}; }}
QPushButton[nav="true"]:focus {{ color: {p['text']}; }}
QPushButton[choice="true"] {{ text-align: left; padding: 10px 14px; }}
QPushButton[choice="true"]:checked {{ border-color: {p['accent']}; background: {mix(p['raised'], p['accent'], 0.14)}; }}
{_hover_steps(p)}

QComboBox {{ background: {p['raised']}; border: 1px solid {p['dim']}; border-radius: 6px; padding: 5px 10px;
    min-height: 20px; }}
QComboBox:hover {{ border-color: {p['text']}; }}
QComboBox:focus {{ border-color: {p['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {p['raised']}; border: 1px solid {p['line']};
    selection-background-color: {p['hover']}; outline: none; }}

QLineEdit {{ background: {p['raised']}; border: 1px solid {p['dim']}; border-radius: 6px; padding: 5px 10px;
    min-height: 20px; selection-background-color: {p['accent']}; selection-color: {p['background']}; }}
QLineEdit:hover {{ border-color: {p['text']}; }}
QLineEdit:focus {{ border-color: {p['accent']}; }}
QLineEdit:disabled {{ color: {p['faint']}; border-color: {p['line']}; }}

QTableView {{ background: transparent; border: none; gridline-color: transparent; outline: none;
    selection-background-color: {p['hover']}; selection-color: {p['text']}; }}
QTableView::item {{ padding: 3px 8px; border: none; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {p['dim']}; border: none; border-bottom: 1px solid {p['line']};
    padding: 4px 8px; text-align: left; }}
QTableCornerButton::section {{ background: transparent; border: none; }}

QProgressBar {{ background: {p['raised']}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {p['meter']}; border-radius: 3px; }}
QProgressBar[role="progress"] {{ max-height: 8px; min-height: 8px; }}
QProgressBar[role="progress"]::chunk {{ background: {p['accent']}; }}

QScrollArea {{ border: none; background: {p['background']}; }}
QScrollArea > QWidget > QWidget {{ background: {p['background']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {p['hover']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QPlainTextEdit {{ background: {p['surface']}; border: 1px solid {p['line']}; border-radius: 6px;
    font-family: {'Menlo' if IS_MAC else 'Consolas'}; }}
"""


QSS = build_qss()


# ---------- the app icon: a pulse line on graphite, drawn (no image files to ship) ----------

def icon_image(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size / 64
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(PALETTE['surface']))
    painter.drawRoundedRect(QRectF(2 * scale, 2 * scale, 60 * scale, 60 * scale), 13 * scale, 13 * scale)
    path = QPainterPath(QPointF(10 * scale, 34 * scale))
    for x, y in ((22, 34), (27, 22), (34, 46), (40, 28), (44, 34), (54, 34)):
        path.lineTo(QPointF(x * scale, y * scale))
    pen = QPen(QColor(PALETTE['accent']), max(1.5, 4.5 * scale))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    painter.end()
    return image


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(icon_image(size)))
    return icon


def _png(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, 'PNG')
    buffer.close()
    return bytes(data)


def save_ico(path) -> None:
    """Write a Windows .ico (PNG images inside, 16-256 px) for the desktop shortcut."""
    sizes = (16, 24, 32, 48, 64, 128, 256)
    images = [_png(icon_image(size)) for size in sizes]
    header = struct.pack('<HHH', 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b''
    for size, data in zip(sizes, images):
        entries += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, 'wb') as handle:
        handle.write(header + entries + b''.join(images))
