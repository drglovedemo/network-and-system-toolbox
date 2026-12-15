"""PROPOSAL (redesign style tile, not used by the app yet): the tokens and style sheet for the "lab report" direction.

DESIGN.md explains the choices; this file holds the values. Nothing imports it except ``tools/style_tile.py``.
When the owner approves the tile, the implementation session replaces ``core/theme.py`` with this file (see DESIGN.md,
"Implementation order"). Until then ``core/theme.py`` is the live theme and must not change.

Rules that stay from today: one palette in one place, status always colour + shape + word, the owner's 100 ms hover
fade for buttons, no gradients, glow, glass or shadows. Sizes are in px (not pt), so the Mac needs no x 4/3 scaling.

Two modes, one structure: ``PALETTES['light']`` and ``PALETTES['dark']`` have identical keys. ``COLOURS`` and
``STATUS`` are the ACTIVE palette; ``set_mode()`` refills them in place, so code must read them when it styles or
paints (``COLOURS['ink']`` inside paintEvent / refresh), never copy a value into a constant at import time.
``resolve_mode(choice, os_scheme)`` turns the Settings choice (system / light / dark) into light or dark.
"""
from __future__ import annotations

from pathlib import Path

# ---------- colour roles (light "report paper" ground, deep ink rail; one petrol accent) ----------
LIGHT_COLOURS = {
    'paper': '#F6F5F1',         # page ground: report paper, a hair warm so white controls read as raised
    'sheet': '#FFFFFF',         # buttons, inputs, the specimen sheet
    'rule': '#DEDBD3',          # separators between rows (decorative, not a control edge)
    'rule_strong': '#C3BFB5',   # table header underline
    'outline': '#8C887F',       # control edges (3.2:1 on paper, meets the 3:1 rule for controls)
    'ink': '#1B2329',           # text, 14.6:1 on paper
    'ink_muted': '#59636A',     # secondary text, 5.6:1 on paper, 6.1:1 on sheet
    'ink_faint': '#9AA0A4',     # disabled text only (exempt from contrast rules)
    'hover': '#E9E6DF',         # secondary button / table row under the mouse
    'pressed': '#D9D5CB',
    'outline_hover': '#59636A', # secondary button edge: rest outline -> hover darker -> pressed ink (3 clear steps)
    'outline_pressed': '#1B2329',
    'rail': '#1E2D35',          # sidebar: deep ink-petrol, the committed colour of the shell
    'rail_hover': '#2A3C45',
    'rail_text': '#C5D0D5',     # 9.0:1 on the rail
    'rail_muted': '#8FA0A8',    # group labels on the rail, 5.2:1
    'rail_strong': '#FFFFFF',
    'rail_selected': '#334C57', # selected tool: an accent tint on the rail (white text 9.1:1) ...
    'rail_accent': '#7DBBCE',   # ... plus a 3px marker bar in light petrol (6.7:1 on the rail). Same rule in dark.
    'accent': '#1F5E73',        # petrol: main button, focus, selection, links. White on it 7.2:1; on paper 6.6:1
    'accent_hover': '#184C5E',
    'accent_pressed': '#123B49',
    'accent_tint': '#DDE9ED',   # selected table row
    'on_accent': '#FFFFFF',
    'focus': '#1F5E73',         # the focus ring (6.6:1 on paper): 2px, 2px outside every button (FOCUS_RING)
    'range_track': '#E4E1DA',   # the lab-range strip: the whole scale
    'range_band': '#CADDCF',    # the healthy part of the scale (it IS the "good" range, so it borrows good's hue)
    'canvas': '#CFCCC5',        # only around the style tile, never in the app
}

# Status: text/icon colour + a light tint behind the badge. Each pairing is 5.1-5.5:1. Status colours only ever
# mean status; the accent is never green or amber. Shapes differ too: circle, triangle, octagon, dashed circle.
LIGHT_STATUS = {
    'good': {'fg': '#2D6A3E', 'tint': '#E2EEE4', 'icon': 'circle-check'},
    'warning': {'fg': '#8A5300', 'tint': '#F6EAD2', 'icon': 'triangle-alert'},
    'critical': {'fg': '#A3302A', 'tint': '#F7E0DC', 'icon': 'octagon-x'},
    'limited': {'fg': '#56616A', 'tint': '#E6E8E9', 'icon': 'circle-dashed'},
}

# Dark: the same report, read at night. Graphite ground (from today's palette), a darker petrol rail so the shell keeps
# its colour, a lighter petrol accent with dark text on it (the old app's primary-button rule). Contrast on paper:
# ink 14.3, ink_muted 7.5, outline 3.8, accent 6.5; dark text on the accent 6.6; status on its tint 5.3-6.7.
DARK_COLOURS = {
    'paper': '#161A1D',         # graphite page
    'sheet': '#1F2428',         # buttons, inputs (one step up from the page)
    'rule': '#2C3237',
    'rule_strong': '#3A4148',
    'outline': '#6E777F',       # control edges, 3.8:1 on paper
    'ink': '#E6E8EA',           # 14.3:1
    'ink_muted': '#A3ABB2',     # 7.5:1 on paper, 6.7:1 on sheet
    'ink_faint': '#5E666D',     # disabled only
    'hover': '#2C3339',
    'pressed': '#3A434A',
    'outline_hover': '#A3ABB2',
    'outline_pressed': '#E6E8EA',
    'rail': '#16303A',          # deep petrol, clearly not the page: the shell keeps its colour
    'rail_hover': '#1F3B46',
    'rail_text': '#B9C5CB',     # 7.9:1
    'rail_muted': '#8A9CA5',    # 4.9:1
    'rail_strong': '#FFFFFF',
    'rail_selected': '#2D4F5B', # white text 8.8:1
    'rail_accent': '#7DBBCE',   # 6.5:1 on the rail
    'accent': '#5FA8BF',        # light petrol; dark text on it 6.6:1; as text on paper 6.5:1
    'accent_hover': '#7DBBCE',  # hover gets LIGHTER on dark (dark text on it 8.3:1)
    'accent_pressed': '#4B92A8',
    'accent_tint': '#1D3640',
    'on_accent': '#0D1A1F',
    'focus': '#5FA8BF',         # 6.5:1 on paper; the ring sits outside the button with a gap, so it reads on primary too
    'range_track': '#2A3035',
    'range_band': '#2A4632',    # the healthy band, a dark green that stays quiet next to the status colours
    'canvas': '#0B0D0F',        # only around the style tile
}
DARK_STATUS = {
    'good': {'fg': '#6CC487', 'tint': '#1C3324', 'icon': 'circle-check'},
    'warning': {'fg': '#E5B04A', 'tint': '#3A2E14', 'icon': 'triangle-alert'},
    'critical': {'fg': '#F0786B', 'tint': '#3F1F1C', 'icon': 'octagon-x'},
    'limited': {'fg': '#A7B0B8', 'tint': '#2A3036', 'icon': 'circle-dashed'},
}

PALETTES = {'light': {'colours': LIGHT_COLOURS, 'status': LIGHT_STATUS},
            'dark': {'colours': DARK_COLOURS, 'status': DARK_STATUS}}
APPEARANCE_CHOICES = ('system', 'light', 'dark')     # Settings -> Appearance; 'system' is the default
FALLBACK_MODE = 'light'                               # when the OS scheme is unknown

# The ACTIVE palette (refilled in place by set_mode; start light).
COLOURS: dict = dict(LIGHT_COLOURS)
STATUS: dict = {k: dict(v) for k, v in LIGHT_STATUS.items()}
MODE = 'light'


def resolve_mode(choice: str, os_scheme: str | None) -> str:
    """Settings choice + what the OS says ('light', 'dark' or None/'unknown') -> 'light' or 'dark'.
    An unknown choice counts as 'system'; an unknown OS scheme falls back to light."""
    if choice in ('light', 'dark'):
        return choice
    return os_scheme if os_scheme in ('light', 'dark') else FALLBACK_MODE


def os_scheme(app=None) -> str | None:
    """What Windows / macOS currently use, through Qt (6.5+). None when Qt can't tell (then: light)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    hints = (app or QGuiApplication.instance()).styleHints()
    return {Qt.ColorScheme.Light: 'light', Qt.ColorScheme.Dark: 'dark'}.get(hints.colorScheme())


def set_mode(mode: str) -> None:
    """Make 'light' or 'dark' the active palette. Refills COLOURS / STATUS in place (same dict objects)."""
    global MODE
    palette = PALETTES[mode]
    COLOURS.clear()
    COLOURS.update(palette['colours'])
    STATUS.clear()
    STATUS.update({k: dict(v) for k, v in palette['status'].items()})
    MODE = mode

# ---------- type (IBM Plex Sans for everything; IBM Plex Mono only for addresses, hostnames and paths) ----------
FONT_UI = 'IBM Plex Sans'
FONT_DATA = 'IBM Plex Mono'
FONT_FILES = ('IBMPlexSans-Regular.ttf', 'IBMPlexSans-Medium.ttf', 'IBMPlexSans-SemiBold.ttf',
              'IBMPlexMono-Regular.ttf')
TYPE = {                        # px, weight
    'verdict': (26, 600),       # the one focal line, top left
    'title': (18, 600),         # dialog / page titles where a page needs one
    'section': (15, 600),       # "Latency, last 10 minutes"
    'body': (14, 400),
    'table': (13, 400),         # dense rows; numbers use tabular figures (set in code: QFont.setFeature 'tnum')
    'small': (12, 400),         # table headers, reasons under a row, meta lines
    'label': (12, 500),         # sidebar group labels, badge words
}
WEIGHTS = {'regular': 400, 'medium': 500, 'semibold': 600}

# ---------- space, size, radius, motion ----------
SPACE = {1: 4, 2: 8, 3: 12, 4: 16, 5: 24, 6: 32, 7: 48}
SIZE = {
    'sidebar': 228,             # rail width
    'nav_row': 28,              # 16 rows + header + 2 groups fit a 720 px tall window without scrolling
    'control': 32,              # button / input height
    'row': 36,                  # one table row (two lines when it has a reason)
    'badge': 22,
    'icon': 16,                 # icons in nav, buttons, badges
    'icon_verdict': 26,
    'range': 184,               # width of the lab-range strip (with its scale labels)
    'page_margin': 32,
}
RADIUS = {'control': 5, 'badge': 4}
# Buttons: the ring is drawn OUTSIDE the button, 2px wide with a 2px gap (like a browser outline), by a QProxyStyle
# (PE_FrameFocusRect) in the implementation; QSS cannot draw outside a widget. Inputs just thicken their own edge.
FOCUS_RING = {'width': 2, 'gap': 2, 'colour': 'focus', 'radius': RADIUS['control'] + 4}
STROKE = 1.75                   # one stroke weight for every Lucide icon
MOTION = {'hover_ms': 100, 'hover_steps': 3, 'verdict_ms': 180}   # verdict change: 180 ms cross-fade, ease-out


def mix(a: str, b: str, amount: float) -> str:
    """Colour moved ``amount`` (0-1) of the way towards b (used for the hover-fade steps)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x + (y - x) * amount):02x}' for x, y in zip(ca, cb))


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two #rrggbb colours (for the token test the implementation should add)."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# Pairs that must stay readable: (text, ground, minimum). The implementation's test checks every one.
CONTRAST_RULES = [
    ('ink', 'paper', 4.5), ('ink_muted', 'paper', 4.5), ('ink_muted', 'sheet', 4.5), ('outline', 'paper', 3.0),
    ('on_accent', 'accent', 4.5), ('accent', 'paper', 4.5), ('rail_text', 'rail', 4.5), ('rail_muted', 'rail', 4.5),
    ('focus', 'paper', 3.0), ('ink', 'sheet', 4.5), ('rail_strong', 'rail_selected', 4.5),
    ('rail_accent', 'rail', 3.0), ('outline_hover', 'paper', 3.0), ('ink', 'pressed', 4.5),
] + [(f'status.{k}', f'tint.{k}', 4.5) for k in STATUS] + [(f'status.{k}', 'paper', 4.5) for k in STATUS]


def contrast_failures(mode: str) -> list[str]:
    """Every CONTRAST_RULES pair that is too weak in the given mode (empty list = all fine). For the test."""
    before = MODE
    set_mode(mode)
    try:
        return [f'{mode}: {a} on {b} is {contrast(colour(a), colour(b)):.2f}, needs {need}'
                for a, b, need in CONTRAST_RULES if contrast(colour(a), colour(b)) < need]
    finally:
        set_mode(before)


def colour(name: str) -> str:
    if name.startswith('status.'):
        return STATUS[name[7:]]['fg']
    if name.startswith('tint.'):
        return STATUS[name[5:]]['tint']
    return COLOURS[name]


# ---------- fonts and icons ----------

def load_fonts(folder: Path) -> list[str]:
    """Register the bundled fonts with Qt. Returns the files that failed (empty list = all loaded)."""
    from PySide6.QtGui import QFontDatabase
    return [name for name in FONT_FILES if QFontDatabase.addApplicationFont(str(folder / name)) < 0]


def ui_font(role: str = 'body', *, tabular: bool = False, mono: bool = False):
    from PySide6.QtGui import QFont
    size, weight = TYPE[role]
    font = QFont(FONT_DATA if mono else FONT_UI)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    if tabular:
        font.setFeature(QFont.Tag('tnum'), 1)
    return font


def icon_pixmap(folder: Path, name: str, colour_hex: str, size: int = SIZE['icon'], ratio: float = 1.0):
    """A Lucide icon drawn in one colour and the one stroke weight (no image files are recoloured by hand)."""
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    svg = (folder / f'{name}.svg').read_text(encoding='utf-8')
    svg = svg.replace('currentColor', colour_hex).replace('stroke-width="2"', f'stroke-width="{STROKE}"')
    pixmap = QPixmap(round(size * ratio), round(size * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, size, size))   # logical size, not pixels
    painter.end()
    return pixmap


# ---------- the style sheet ----------

def _hover_steps(c: dict) -> str:
    """The owner's 100 ms hover fade in three steps (same mechanism as today: ``hin`` / ``hout`` properties)."""
    kinds = [
        ('QPushButton', {'background': (c['sheet'], c['hover']), 'border-color': (c['outline'], c['outline_hover'])}),
        ('QPushButton[role="primary"]', {'background': (c['accent'], c['accent_hover']),
                                         'border-color': (c['accent'], c['accent_hover'])}),
        ('QPushButton[nav="true"]', {'background': (c['rail'], c['rail_hover'])}),
    ]
    rules = []
    for selector, colours in kinds:
        for step in (1, 2):
            body = ' '.join(f'{name}: {mix(rest, hover, step / 3)};' for name, (rest, hover) in colours.items())
            rules.append(f'{selector}[hin="{step}"]:hover, {selector}[hout="{step}"] {{ {body} }}')
    return '\n'.join(rules)


def build_qss(c: dict | None = None, s: dict | None = None) -> str:
    """The style sheet for the active palette (or the given one). Call again after set_mode()."""
    c = COLOURS if c is None else c
    s = STATUS if s is None else s
    t = TYPE
    status_rules = '\n'.join(
        f'QFrame[status="{k}"] {{ background: {v["tint"]}; border-radius: {RADIUS["badge"]}px; }}\n'
        f'QFrame[status="{k}"] QLabel {{ color: {v["fg"]}; }}\n'
        f'QLabel[verdict="{k}"] {{ color: {c["ink"]}; }}\n'
        f'QLabel[tone="{k}"] {{ color: {v["fg"]}; }}' for k, v in s.items())
    return f"""
* {{ font-family: '{FONT_UI}'; font-size: {t['body'][0]}px; color: {c['ink']}; }}
QMainWindow, QDialog, QWidget#Page, QStackedWidget {{ background: {c['paper']}; }}
QWidget {{ background: transparent; }}
QToolTip {{ background: {c['ink']}; color: {c['paper']}; border: none; padding: 6px 8px; }}

QLabel[role="verdict"] {{ font-size: {t['verdict'][0]}px; font-weight: {t['verdict'][1]}; }}
QLabel[role="title"] {{ font-size: {t['title'][0]}px; font-weight: {t['title'][1]}; }}
QLabel[role="section"] {{ font-size: {t['section'][0]}px; font-weight: {t['section'][1]}; }}
QLabel[role="dim"] {{ color: {c['ink_muted']}; }}
QLabel[role="small"] {{ color: {c['ink_muted']}; font-size: {t['small'][0]}px; }}
QLabel[role="head"] {{ color: {c['ink_muted']}; font-size: {t['small'][0]}px; font-weight: 500; }}
QLabel[role="cell"] {{ font-size: {t['table'][0]}px; }}
QLabel[role="data"] {{ font-family: '{FONT_DATA}'; font-size: {t['table'][0]}px; }}
QLabel[role="badge"] {{ font-size: {t['label'][0]}px; font-weight: {t['label'][1]}; }}
QLabel[role="error"] {{ color: {s['critical']['fg']}; }}
{status_rules}

QFrame[role="rule"] {{ background: {c['rule']}; border: none; max-height: 1px; min-height: 1px; }}
QFrame[role="rule-strong"] {{ background: {c['rule_strong']}; border: none; max-height: 1px; min-height: 1px; }}

QFrame#Sidebar {{ background: {c['rail']}; }}
QLabel#AppName {{ color: {c['rail_strong']}; font-size: {t['body'][0]}px; font-weight: 600; }}
QLabel[role="group"] {{ color: {c['rail_muted']}; font-size: {t['label'][0]}px; font-weight: {t['label'][1]}; }}
QPushButton[nav="true"] {{ background: {c['rail']}; color: {c['rail_text']}; border: none;
    border-left: 3px solid transparent; border-radius: 0; text-align: left; padding: 0 10px 0 9px;
    min-height: {SIZE['nav_row']}px; max-height: {SIZE['nav_row']}px; font-weight: 400; }}
QPushButton[nav="true"]:hover {{ background: {c['rail_hover']}; color: {c['rail_strong']}; }}
QPushButton[nav="true"]:checked {{ background: {c['rail_selected']}; color: {c['rail_strong']};
    border-left: 3px solid {c['rail_accent']}; font-weight: 600; }}
QPushButton[nav="true"]:focus {{ border: 2px solid {c['rail_strong']}; }}   /* nav rows: inset ring, on the rail */

QPushButton {{ background: {c['sheet']}; color: {c['ink']}; border: 1px solid {c['outline']};
    border-radius: {RADIUS['control']}px; padding: 0 14px; min-height: {SIZE['control'] - 2}px;
    max-height: {SIZE['control'] - 2}px; font-weight: 500; }}
QPushButton:hover {{ background: {c['hover']}; border-color: {c['outline_hover']}; }}
QPushButton:pressed {{ background: {c['pressed']}; border-color: {c['outline_pressed']}; }}
QPushButton:disabled {{ color: {c['ink_faint']}; background: {c['paper']}; border: 1px solid {c['rule_strong']}; }}
QPushButton[role="primary"] {{ background: {c['accent']}; border: 1px solid {c['accent']}; color: {c['on_accent']};
    font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: {c['accent_hover']}; border-color: {c['accent_hover']}; }}
QPushButton[role="primary"]:pressed {{ background: {c['accent_pressed']}; border-color: {c['accent_pressed']}; }}
QPushButton[role="primary"]:disabled {{ background: {c['pressed']}; color: {c['ink_faint']};
    border: 1px solid {c['pressed']}; }}
QPushButton[choice="true"] {{ text-align: left; padding: 10px 14px; min-height: 40px; max-height: 400px;
    border-radius: {RADIUS['control'] + 2}px; font-weight: 400; }}
QPushButton[choice="true"]:checked {{ background: {c['accent_tint']}; border: 2px solid {c['accent']}; }}
{_hover_steps(c)}

QLineEdit, QComboBox {{ background: {c['sheet']}; border: 1px solid {c['outline']}; border-radius: {RADIUS['control']}px;
    padding: 0 10px; min-height: {SIZE['control'] - 2}px; selection-background-color: {c['accent']};
    selection-color: {c['on_accent']}; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {c['focus']}; padding: 0 9px; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {c['ink_faint']}; border-color: {c['rule_strong']}; }}

QTableView {{ background: transparent; border: none; gridline-color: {c['rule']}; outline: none;
    font-size: {t['table'][0]}px; selection-background-color: {c['accent_tint']}; selection-color: {c['ink']}; }}
QTableView::item {{ padding: 0 8px; border-bottom: 1px solid {c['rule']}; }}
QTableView::item:hover {{ background: {c['hover']}; }}
QHeaderView::section {{ background: transparent; color: {c['ink_muted']}; border: none;
    border-bottom: 1px solid {c['rule_strong']}; padding: 6px 8px; font-size: {t['small'][0]}px; font-weight: 500; }}

QProgressBar {{ background: {c['range_track']}; border: none; border-radius: 2px; max-height: 4px; min-height: 4px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 2px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['rule_strong']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QPlainTextEdit {{ background: {c['sheet']}; border: 1px solid {c['rule_strong']}; border-radius: {RADIUS['control']}px;
    font-family: '{FONT_DATA}'; font-size: {t['table'][0]}px; }}
"""
