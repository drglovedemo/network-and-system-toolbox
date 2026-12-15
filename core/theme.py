"""The look of the whole app: the ONE tokens file (both palettes, type, spacing, sizes), the style sheet, the bundled
fonts and icons, and the drawn app icon. DESIGN.md explains every choice; this file holds the values.

Direction: a calm "lab report". Light mode = warm report paper + a deep petrol sidebar; dark mode = graphite paper + a
petrol sidebar; one petrol accent in both. The four status colours only ever mean status and are always shown with a
shape and a word (``core.widgets.StatusBadge``). No gradients, glow, glass or shadows. Sizes are px.

Two modes, one structure: ``PALETTES['light']`` and ``PALETTES['dark']`` have identical keys. ``COLOURS`` and
``STATUS`` are the ACTIVE palette; ``set_mode()`` refills them in place (``core.appearance`` calls it). HARD RULE (DESIGN.md):
never cache a colour. Widgets get colour from the style sheet through role properties; custom painting reads
``COLOURS[...]`` / ``STATUS[...]`` inside ``paintEvent``; anything Qt bakes (chart pens) is rebuilt on
``theme_changed``.
"""
from __future__ import annotations

import struct

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap

from . import paths

# ---------- colour roles (light: report paper ground, deep ink-petrol rail; one petrol accent) ----------
LIGHT_COLOURS = {
    'paper': '#F6F5F1',         # page ground: report paper, a hair warm so white controls read as raised
    'sheet': '#FFFFFF',         # buttons, inputs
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
    'accent_tint': '#DDE9ED',   # selected table row, chosen setup card
    'on_accent': '#FFFFFF',
    'focus': '#1F5E73',         # the focus ring (6.6:1 on paper): 2px, 2px outside every button (FOCUS_RING)
    'range_track': '#E4E1DA',   # the lab-range strip: the whole scale
    'range_band': '#5A8A67',    # the healthy part of the scale (it IS the "good" range, so it borrows good's hue);
                                # 3.1:1 against the track: it carries meaning, so it must be seen
    'chart_band': '#CADDCF',    # the same healthy range as a soft area behind a chart line (decorative)
    'canvas': '#CFCCC5',        # only around the style tile pictures, never in the app
}

# Status: text/icon colour + a light tint behind the badge. Each pairing is 5.1-5.5:1. Shapes differ too.
LIGHT_STATUS = {
    'good': {'fg': '#2D6A3E', 'tint': '#E2EEE4', 'icon': 'circle-check'},
    'warning': {'fg': '#8A5300', 'tint': '#F6EAD2', 'icon': 'triangle-alert'},
    'critical': {'fg': '#A3302A', 'tint': '#F7E0DC', 'icon': 'octagon-x'},
    'limited': {'fg': '#56616A', 'tint': '#E6E8E9', 'icon': 'circle-dashed'},
}

# Dark: the same report, read at night. Contrast on paper: ink 14.3, ink_muted 7.5, outline 3.8, accent 6.5; dark text
# on the accent 6.6; status on its tint 5.3-6.7. The primary button has DARK text on a light petrol fill on purpose.
DARK_COLOURS = {
    'paper': '#161A1D',
    'sheet': '#1F2428',
    'rule': '#2C3237',
    'rule_strong': '#3A4148',
    'outline': '#6E777F',
    'ink': '#E6E8EA',
    'ink_muted': '#A3ABB2',
    'ink_faint': '#5E666D',
    'hover': '#2C3339',
    'pressed': '#3A434A',
    'outline_hover': '#A3ABB2',
    'outline_pressed': '#E6E8EA',
    'rail': '#16303A',
    'rail_hover': '#1F3B46',
    'rail_text': '#B9C5CB',
    'rail_muted': '#8A9CA5',
    'rail_strong': '#FFFFFF',
    'rail_selected': '#2D4F5B',
    'rail_accent': '#7DBBCE',
    'accent': '#5FA8BF',
    'accent_hover': '#7DBBCE',  # hover gets LIGHTER on dark
    'accent_pressed': '#4B92A8',
    'accent_tint': '#1D3640',
    'on_accent': '#0D1A1F',
    'focus': '#5FA8BF',
    'range_track': '#2A3035',
    'range_band': '#4F8A5F',    # 3.3:1 against the track
    'chart_band': '#2A4632',
    'canvas': '#0B0D0F',
}
DARK_STATUS = {
    'good': {'fg': '#6CC487', 'tint': '#1C3324', 'icon': 'circle-check'},
    'warning': {'fg': '#E5B04A', 'tint': '#3A2E14', 'icon': 'triangle-alert'},
    'critical': {'fg': '#F0786B', 'tint': '#3F1F1C', 'icon': 'octagon-x'},
    'limited': {'fg': '#A7B0B8', 'tint': '#2A3036', 'icon': 'circle-dashed'},
}

PALETTES = {'light': {'colours': LIGHT_COLOURS, 'status': LIGHT_STATUS},
            'dark': {'colours': DARK_COLOURS, 'status': DARK_STATUS}}
MODES = ('light', 'dark')
FALLBACK_MODE = 'light'                               # when the OS scheme is unknown

# The ACTIVE palette (refilled in place by set_mode; starts light).
COLOURS: dict = dict(LIGHT_COLOURS)
STATUS: dict = {k: dict(v) for k, v in LIGHT_STATUS.items()}
MODE = 'light'

# Old names the tool pages still use until each page is restyled (v.0.10.0 page phase). Same dict objects for the
# whole run, refilled by set_mode(), so a page that reads them at refresh time follows the mode.
_LEGACY = {'background': 'paper', 'surface': 'sheet', 'raised': 'sheet', 'hover': 'hover', 'line': 'rule',
           'text': 'ink', 'dim': 'ink_muted', 'faint': 'ink_faint', 'accent': 'accent', 'accent_hover': 'accent_hover',
           'meter': 'outline'}
PALETTE: dict = {}
STATUS_COLOURS: dict = {}


def _fill_legacy() -> None:
    PALETTE.clear()
    PALETTE.update({old: COLOURS[new].lower() for old, new in _LEGACY.items()})    # lower case, like QColor.name()
    STATUS_COLOURS.clear()
    STATUS_COLOURS.update({k: v['fg'].lower() for k, v in STATUS.items()})


_fill_legacy()


def resolve_mode(choice: str, os_scheme: str | None) -> str:
    """Settings choice + what the OS says ('light', 'dark' or None) -> 'light' or 'dark'.
    An unknown choice counts as 'system'; an unknown OS scheme falls back to light."""
    if choice in MODES:
        return choice
    return os_scheme if os_scheme in MODES else FALLBACK_MODE


def set_mode(mode: str) -> None:
    """Make 'light' or 'dark' the active palette. Refills COLOURS / STATUS (and the old names) in place."""
    global MODE
    palette = PALETTES[mode if mode in MODES else FALLBACK_MODE]
    COLOURS.clear()
    COLOURS.update(palette['colours'])
    STATUS.clear()
    STATUS.update({k: dict(v) for k, v in palette['status'].items()})
    _fill_legacy()
    MODE = mode if mode in MODES else FALLBACK_MODE


def colour(name: str) -> str:
    """A role of the active palette: 'ink', 'status.good' (status colour) or 'tint.good' (badge background)."""
    if name.startswith('status.'):
        return STATUS[name[7:]]['fg']
    if name.startswith('tint.'):
        return STATUS[name[5:]]['tint']
    return COLOURS[name]


# ---------- type (IBM Plex Sans for everything; IBM Plex Mono only for addresses, hostnames and paths) ----------
FONT_UI = 'IBM Plex Sans'
FONT_DATA = 'IBM Plex Mono'
FONT_FILES = ('IBMPlexSans-Regular.ttf', 'IBMPlexSans-Medium.ttf', 'IBMPlexSans-SemiBold.ttf',
              'IBMPlexMono-Regular.ttf')
TYPE = {                        # px, weight
    'verdict': (26, 600),       # the one focal line, top left
    'title': (18, 600),
    'section': (15, 600),
    'body': (14, 400),
    'table': (13, 400),         # dense rows; numbers use tabular figures (QFont feature 'tnum', see widgets.tabular)
    'small': (12, 400),         # table headers, reasons under a row, meta lines
    'label': (12, 500),         # sidebar group labels, badge words
    'axis': (12, 400),          # chart axis labels and titles (core.widgets.chart_font; px, so the same on a Mac)
}

# ---------- space, size, radius, motion ----------
SPACE = {1: 4, 2: 8, 3: 12, 4: 16, 5: 24, 6: 32, 7: 48}
SIZE = {
    'sidebar': 228,             # rail width
    'nav_row': 28,              # all tools + Settings fit a 720 px tall window without scrolling
    'control': 32,              # button / input height
    'row': 36,                  # one table row (two lines when it has a reason)
    'badge': 22,
    'icon': 16,                 # icons in nav, buttons
    'icon_badge': 14,
    'icon_verdict': 26,
    'range': 184,               # the lab-range strip (with its scale labels): width ...
    'range_height': 44,         # ... and height
    'page_margin': 32,
    'page_margin_y': 24,
}
RADIUS = {'control': 5, 'badge': 4}
# The keyboard focus ring sits OUTSIDE the button: 2px wide with a 2px gap (core.widgets.FocusRing + AppStyle).
FOCUS_RING = {'width': 2, 'gap': 2, 'colour': 'focus', 'radius': RADIUS['control'] + 4}
STROKE = 1.75                   # one stroke weight for every Lucide icon
MOTION = {'hover_ms': 100, 'hover_steps': 3, 'verdict_ms': 180}


def mix(a: str, b: str, amount: float) -> str:
    """Colour moved ``amount`` (0-1) of the way towards b (used for the hover-fade steps)."""
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join(f'{round(x + (y - x) * amount):02x}' for x, y in zip(ca, cb))


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two #rrggbb colours."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# Pairs that must stay readable in BOTH modes: (text, ground, minimum). tests/test_theme.py checks every one.
CONTRAST_RULES = [
    ('ink', 'paper', 4.5), ('ink_muted', 'paper', 4.5), ('ink_muted', 'sheet', 4.5), ('outline', 'paper', 3.0),
    ('on_accent', 'accent', 4.5), ('accent', 'paper', 4.5), ('rail_text', 'rail', 4.5), ('rail_muted', 'rail', 4.5),
    ('focus', 'paper', 3.0), ('ink', 'sheet', 4.5), ('rail_strong', 'rail_selected', 4.5),
    ('rail_accent', 'rail', 3.0), ('outline_hover', 'paper', 3.0), ('ink', 'pressed', 4.5),
    ('on_accent', 'accent_hover', 4.5), ('on_accent', 'accent_pressed', 4.5), ('ink', 'accent_tint', 4.5),
    ('range_band', 'range_track', 3.0),
] + [(f'status.{k}', f'tint.{k}', 4.5) for k in LIGHT_STATUS] + [(f'status.{k}', 'paper', 4.5) for k in LIGHT_STATUS]


def contrast_failures(mode: str) -> list[str]:
    """Every CONTRAST_RULES pair that is too weak in the given mode (empty list = all fine)."""
    before = MODE
    set_mode(mode)
    try:
        return [f'{mode}: {a} on {b} is {contrast(colour(a), colour(b)):.2f}, needs {need}'
                for a, b, need in CONTRAST_RULES if contrast(colour(a), colour(b)) < need]
    finally:
        set_mode(before)


# ---------- fonts ----------
_ui_family = ''                 # '' until the bundled fonts load: then the style sheet names no family (system font)


def fonts_dir():
    return paths.assets_dir() / 'fonts'


def icons_dir():
    return paths.assets_dir() / 'icons'


def load_fonts(folder=None) -> list[str]:
    """Register the bundled fonts with Qt (needs a QGuiApplication). Returns the files that failed (empty = all
    loaded). If the main face fails, the app keeps the system font: never a crash."""
    global _ui_family
    from PySide6.QtGui import QFontDatabase
    folder = fonts_dir() if folder is None else folder
    failed = []
    for name in FONT_FILES:
        try:
            if QFontDatabase.addApplicationFont(str(folder / name)) < 0:
                failed.append(name)
        except Exception:
            failed.append(name)
    _ui_family = FONT_UI if FONT_UI in QFontDatabase.families() else ''
    return failed


def fonts_loaded() -> bool:
    return bool(_ui_family)


def ui_font(role: str = 'body', *, tabular: bool = False, mono: bool = False):
    """A QFont for custom painting (style sheets set the fonts of ordinary widgets)."""
    from PySide6.QtGui import QFont, QFontDatabase
    size, weight = TYPE[role]
    font = QFont(FONT_DATA if mono else (_ui_family or QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
                                         .family()))
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(weight))
    if tabular:
        font.setFeature(QFont.Tag('tnum'), 1)
    return font


# ---------- icons (Lucide SVGs, drawn in one colour at the moment they are painted) ----------
_svg_text: dict[str, str] = {}
_renderers: dict[tuple[str, str], object] = {}


def _svg(name: str) -> str:
    if name not in _svg_text:
        try:
            _svg_text[name] = (icons_dir() / f'{name}.svg').read_text(encoding='utf-8')
        except OSError:
            _svg_text[name] = ''                    # a missing icon draws nothing; the word next to it still says it
    return _svg_text[name]


def svg_renderer(name: str, colour_hex: str):
    """A QSvgRenderer for the icon in that colour (kept per name AND colour, so a mode switch picks a new one), or
    None when the icon file is missing."""
    key = (name, colour_hex)
    if key not in _renderers:
        from PySide6.QtSvg import QSvgRenderer
        text = _svg(name)
        if not text:
            return None
        text = text.replace('currentColor', colour_hex).replace('stroke-width="2"', f'stroke-width="{STROKE}"')
        _renderers[key] = QSvgRenderer(QByteArray(text.encode()))
    return _renderers[key]


def paint_icon(painter, rect: QRectF, name: str, colour_hex: str) -> None:
    renderer = svg_renderer(name, colour_hex)
    if renderer is not None:
        renderer.render(painter, rect)


def icon_pixmap(name: str, colour_hex: str, size: int = SIZE['icon'], ratio: float = 1.0) -> QPixmap:
    """The icon as a pixmap (for pictures and tests; widgets use ``core.widgets.Icon`` / ``themed_icon``)."""
    pixmap = QPixmap(round(size * ratio), round(size * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_icon(painter, QRectF(0, 0, size, size), name, colour_hex)
    painter.end()
    return pixmap


# ---------- the style sheet ----------

def _hover_steps(c: dict) -> str:
    """The owner's 100 ms hover fade in three steps: ``core.widgets.HoverFade`` sets ``hin`` 1, 2 as the mouse comes
    and ``hout`` 2, 1 as it goes. Secondary buttons step fill AND edge."""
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


CHEVRON = ('<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" '
           'stroke="{colour}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
           '<path d="m6 9 6 6 6-6"/></svg>')       # Lucide's chevron-down shape (ISC), drawn in one colour


def arrow_file(colour: str) -> str:
    """A drop-down arrow in ``colour`` for the style sheet (Qt's style sheets cannot tint an image), written once to
    the cache folder (written again when its content is not the expected one); '' when it can't be written or its path
    can't go into the style sheet (Qt then draws its own arrow)."""
    name = colour.lstrip('#').lower()
    target = paths.cache_dir() / f'chevron-down-{name}.svg'
    wanted = CHEVRON.format(colour='#' + name)
    try:
        if not target.is_file() or target.read_text(encoding='utf-8') != wanted:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(wanted, encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return ''
    path = target.as_posix()
    return '' if '"' in path or '\\' in path else path


def _arrow_rules(c: dict) -> str:
    """The flat drop-down button and its chevron; nothing at all when the chevron file is missing, so Qt keeps its
    own button and arrow (a flat button without an image would show no arrow)."""
    normal, faint = arrow_file(c['ink_muted']), arrow_file(c['ink_faint'])
    if not normal:
        return ''
    rules = ('QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 28px; '
             'border: none; background: transparent; }\n'
             f'QComboBox::down-arrow {{ image: url("{normal}"); width: 12px; height: 12px; }}\n')
    if faint:
        rules += f'QComboBox::down-arrow:disabled {{ image: url("{faint}"); }}\n'
    return rules


def build_qss(c: dict | None = None, s: dict | None = None) -> str:
    """The style sheet for the active palette (or the given one). ``core.appearance`` sets it again after a switch."""
    c = COLOURS if c is None else c
    s = STATUS if s is None else s
    t = TYPE
    family = f"font-family: '{_ui_family}'; " if _ui_family else ''
    status_rules = '\n'.join(
        f'QFrame[status="{k}"] {{ background: {v["tint"]}; border-radius: {RADIUS["badge"]}px; }}\n'
        f'QFrame[status="{k}"] QLabel {{ color: {v["fg"]}; background: transparent; }}\n'
        f'QLabel[verdict="{k}"] {{ color: {v["fg"]}; }}\n'          # old pages: the status word above the verdict
        f'QLabel[tone="{k}"] {{ color: {v["fg"]}; }}' for k, v in s.items())
    return f"""
* {{ {family}font-size: {t['body'][0]}px; color: {c['ink']}; }}
QWidget {{ background: transparent; }}
QMainWindow, QDialog, QWidget#Page, QStackedWidget {{ background: {c['paper']}; }}
QToolTip {{ background: {c['ink']}; color: {c['paper']}; border: none; padding: 6px 8px; }}
QMessageBox {{ background: {c['paper']}; }}

QLabel[role="verdict"] {{ font-size: {t['verdict'][0]}px; font-weight: {t['verdict'][1]}; }}
QLabel[role="title"] {{ font-size: {t['title'][0]}px; font-weight: {t['title'][1]}; }}
QLabel[role="section"] {{ font-size: {t['section'][0]}px; font-weight: {t['section'][1]}; padding-top: 8px;
    qproperty-indent: 0; }}
QLabel[role="dim"] {{ color: {c['ink_muted']}; }}
QLabel[role="small"] {{ color: {c['ink_muted']}; font-size: {t['small'][0]}px; }}
QLabel[role="head"] {{ color: {c['ink_muted']}; font-size: {t['small'][0]}px; font-weight: 500; }}
QLabel[role="cell"] {{ font-size: {t['table'][0]}px; }}
QLabel[role="result"] {{ font-size: {t['table'][0]}px; font-weight: 500; }}
QLabel[role="result-muted"] {{ font-size: {t['table'][0]}px; color: {c['ink_muted']}; }}
QLabel[role="data"] {{ font-family: '{FONT_DATA}'; font-size: {t['table'][0]}px; }}
QLabel[role="badge"] {{ font-size: {t['label'][0]}px; font-weight: {t['label'][1]}; }}
QLabel[role="error"] {{ color: {s['critical']['fg']}; }}
QLabel[role="note-word"] {{ color: {s['limited']['fg']}; font-weight: 600; }}
QLabel[role="hint"] {{ color: {c['ink_muted']}; font-size: {t['small'][0]}px; }}
{status_rules}

QFrame[role="rule"], QFrame[role="line"] {{ background: {c['rule']}; border: none; max-height: 1px; min-height: 1px; }}
QFrame[role="rule-strong"] {{ background: {c['rule_strong']}; border: none; max-height: 1px; min-height: 1px; }}

QFrame#Sidebar, QScrollArea#SidebarScroll, QWidget#SidebarBody {{ background: {c['rail']}; border: none; }}
QLabel#AppName {{ color: {c['rail_strong']}; font-size: {t['body'][0]}px; font-weight: 600; }}
QLabel[role="group"] {{ color: {c['rail_muted']}; font-size: {t['label'][0]}px; font-weight: {t['label'][1]}; }}
QPushButton[nav="true"] {{ background: {c['rail']}; color: {c['rail_text']}; border: none;
    border-left: 3px solid transparent; border-radius: 0; text-align: left; padding: 0 10px 0 9px;
    min-height: {SIZE['nav_row']}px; max-height: {SIZE['nav_row']}px; font-weight: 400; }}
QPushButton[nav="true"]:hover {{ background: {c['rail_hover']}; color: {c['rail_strong']}; }}
QPushButton[nav="true"]:checked {{ background: {c['rail_selected']}; color: {c['rail_strong']};
    border-left: 3px solid {c['rail_accent']}; font-weight: 600; }}
QPushButton[nav="true"]:focus {{ border: 2px solid {c['rail_strong']}; padding-left: 10px; }}
QPushButton[nav="true"]:checked:focus {{ border: 2px solid {c['rail_strong']};
    border-left: 3px solid {c['rail_accent']}; padding-left: 9px; }}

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
QLineEdit:hover, QComboBox:hover {{ border-color: {c['outline_hover']}; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {c['focus']}; padding: 0 9px; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {c['ink_faint']}; border-color: {c['rule_strong']}; }}
{_arrow_rules(c)}QComboBox QAbstractItemView {{ background: {c['sheet']}; border: 1px solid {c['rule_strong']}; outline: none;
    selection-background-color: {c['accent_tint']}; selection-color: {c['ink']}; }}

QTableView {{ background: transparent; border: none; gridline-color: {c['rule']}; outline: none;
    font-size: {t['table'][0]}px; selection-background-color: {c['accent_tint']}; selection-color: {c['ink']}; }}
QTableView::item {{ padding: 0 8px; border-bottom: 1px solid {c['rule']}; }}
QTableView::item:hover {{ background: {c['hover']}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; color: {c['ink_muted']}; border: none;
    border-bottom: 1px solid {c['rule_strong']}; padding: 6px 8px; font-size: {t['small'][0]}px; font-weight: 500; }}
QTableCornerButton::section {{ background: transparent; border: none; }}

QProgressBar {{ background: {c['range_track']}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {c['outline']}; border-radius: 3px; }}
QProgressBar[role="progress"] {{ border-radius: 2px; max-height: 4px; min-height: 4px; }}
QProgressBar[role="progress"]::chunk {{ background: {c['accent']}; border-radius: 2px; }}

QScrollArea {{ border: none; background: {c['paper']}; }}
QScrollArea > QWidget > QWidget {{ background: {c['paper']}; }}
QScrollArea#SidebarScroll > QWidget > QWidget {{ background: {c['rail']}; }}
QScrollArea#SidebarScroll QScrollBar:vertical {{ background: {c['rail']}; }}
QScrollArea#SidebarScroll QScrollBar::handle:vertical {{ background: {c['rail_selected']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['rule_strong']}; border-radius: 4px; min-height: 30px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {c['rule_strong']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QPlainTextEdit {{ background: {c['sheet']}; border: 1px solid {c['rule_strong']}; border-radius: {RADIUS['control']}px;
    font-family: '{FONT_DATA}'; font-size: {t['table'][0]}px; }}
"""


# ---------- the app icon: a pulse line on a petrol square, drawn (no image files to ship) ----------
# The desktop / taskbar icon is the light-mode version in both modes (the OS shows it outside the app).

def icon_image(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint_mark(painter, size, LIGHT_COLOURS['accent'], LIGHT_COLOURS['on_accent'], inset=size / 32)
    painter.end()
    return image


def paint_mark(painter, size: float, ground: str, line: str, inset: float = 0.0) -> None:
    """The app mark: a pulse line on a rounded square. The sidebar paints it with the ACTIVE colours at paint time."""
    k = size / 64
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ground))
    side = size - 2 * inset
    painter.drawRoundedRect(QRectF(inset, inset, side, side), 13 * k, 13 * k)
    path = QPainterPath(QPointF(10 * k, 34 * k))
    for x, y in ((22, 34), (27, 20), (34, 46), (40, 27), (44, 34), (54, 34)):
        path.lineTo(QPointF(x * k, y * k))
    pen = QPen(QColor(line), max(1.5, 5 * k))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)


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
