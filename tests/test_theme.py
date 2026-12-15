"""The redesign groundwork: tokens in both modes, fonts and icons, the live light / dark switch, the shared widgets and
the shell follow a switch (nothing keeps an old colour), every page builds in both modes and both languages."""
from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication, QWidget

from core import appearance, language, platform, theme
from core.context import Context
from core.jobs import JobManager
from core.platform.windows import WindowsPlatform
from core.verdict import Status


@pytest.fixture
def app(qapp):
    """The app as main.py starts it: fonts, the proxy style, the style sheet (offscreen, the OS scheme is unknown)."""
    appearance.manager().start(qapp, None)
    yield qapp
    appearance.manager().settings = None


@pytest.fixture
def ctx(isolated_data, fake_ps, app):
    system = WindowsPlatform(ps=fake_ps, which=lambda name: None, env={'SystemRoot': 'X:\\none'})
    platform.use(system)
    return Context(settings=isolated_data, jobs=JobManager(), platform=system)


def switch(mode: str):
    appearance.manager().set_choice(mode)
    QApplication.processEvents()


# ---------- tokens ----------

def test_both_palettes_have_the_same_roles_and_every_contrast_pair_passes():
    assert set(theme.LIGHT_COLOURS) == set(theme.DARK_COLOURS)
    assert set(theme.LIGHT_STATUS) == set(theme.DARK_STATUS) == {s.value for s in Status}
    for key in theme.LIGHT_STATUS:
        assert theme.LIGHT_STATUS[key]['icon'] == theme.DARK_STATUS[key]['icon']      # same shape in both modes
    assert theme.contrast_failures('light') == []
    assert theme.contrast_failures('dark') == []
    assert theme.MODE == 'light'                                                       # the check left it as it was


def test_resolve_mode_follows_the_choice_then_the_os_then_light():
    assert theme.resolve_mode('dark', 'light') == 'dark'
    assert theme.resolve_mode('light', 'dark') == 'light'
    assert theme.resolve_mode('system', 'dark') == 'dark'
    assert theme.resolve_mode('system', None) == 'light'
    assert theme.resolve_mode('nonsense', None) == 'light'
    assert appearance.clean('nonsense') == 'system' and appearance.clean(None) == 'system'


def test_set_mode_refills_the_same_dicts_including_the_old_names():
    colours, status, palette = theme.COLOURS, theme.STATUS, theme.PALETTE
    theme.set_mode('dark')
    try:
        assert theme.COLOURS is colours and theme.STATUS is status and theme.PALETTE is palette
        assert colours['paper'] == theme.DARK_COLOURS['paper'] and palette['background'] == colours['paper'].lower()
        assert theme.STATUS_COLOURS['good'] == theme.DARK_STATUS['good']['fg'].lower()
        assert theme.PALETTE['accent'] not in theme.STATUS_COLOURS.values()
    finally:
        theme.set_mode('light')
    assert colours['paper'] == theme.LIGHT_COLOURS['paper']


def test_style_sheet_differs_per_mode_and_names_no_font_when_plex_is_missing(app, tmp_path, monkeypatch):
    light, dark = theme.build_qss(), theme.build_qss(theme.DARK_COLOURS, theme.DARK_STATUS)
    assert theme.LIGHT_COLOURS['paper'] in light and theme.DARK_COLOURS['paper'] in dark
    assert f"font-family: '{theme.FONT_UI}'" in light
    with monkeypatch.context() as patch:
        patch.setattr(theme, 'FONT_UI', 'No Such Font Family')
        failed = theme.load_fonts(tmp_path)                 # an empty folder: every file fails, nothing crashes
        assert failed == list(theme.FONT_FILES)
        assert not theme.fonts_loaded()
        assert 'No Such Font Family' not in theme.build_qss() and 'font-family: \'\'' not in theme.build_qss()
        assert theme.ui_font('body').family()                # the system font
    assert theme.load_fonts() == [] and theme.fonts_loaded()


def test_icons_draw_in_the_asked_colour_and_a_missing_icon_draws_nothing(app):
    image = theme.icon_pixmap('circle-check', '#ff0000', 32).toImage()
    reds = [image.pixelColor(x, y) for x in range(32) for y in range(32) if image.pixelColor(x, y).alpha() > 200]
    assert reds and all(c.red() > 200 and c.green() < 60 for c in reds)
    empty = theme.icon_pixmap('no-such-icon', '#ff0000', 16).toImage()
    assert all(empty.pixelColor(x, y).alpha() == 0 for x in range(16) for y in range(16))
    for name in set(theme.LIGHT_STATUS[k]['icon'] for k in theme.LIGHT_STATUS):
        assert (theme.icons_dir() / f'{name}.svg').is_file()


def test_every_sidebar_icon_is_bundled():
    from app import registry
    for name in [*registry.ICONS.values(), registry.DEFAULT_ICON, 'settings']:
        assert (theme.icons_dir() / f'{name}.svg').is_file(), name
    for name in theme.FONT_FILES + ('OFL.txt',):
        assert (theme.fonts_dir() / name).is_file(), name
    assert (theme.icons_dir() / 'LICENSE').is_file()


def test_packaging_ships_the_assets_and_the_notices_name_them():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    assert "'core' / 'assets'" in (root / 'packaging' / 'Health.spec').read_text(encoding='utf-8')
    assert 'BUNDLED_ASSETS' in (root / 'build_app.py').read_text(encoding='utf-8')
    notices = (root / 'THIRD-PARTY-NOTICES.md').read_text(encoding='utf-8')
    assert 'IBM Plex' in notices and 'Open Font License' in notices and 'Lucide' in notices and 'ISC' in notices


# ---------- the theme manager ----------

def test_choice_is_saved_applied_and_announced_once(app, isolated_data):
    seen = []
    manager = appearance.manager()
    manager.theme_changed.connect(seen.append)
    try:
        assert manager.choice() == 'system' and theme.MODE == 'light'     # offscreen the OS can't tell: light
        switch('dark')
        assert isolated_data.get(appearance.SETTING) == 'dark'
        assert theme.MODE == 'dark' and theme.DARK_COLOURS['paper'] in app.styleSheet()
        switch('dark')                                                      # nothing changed: no second signal
        switch('light')
        assert seen == ['dark', 'light']
        isolated_data.set(appearance.SETTING, 'purple')                     # a damaged value counts as System
        assert manager.choice() == 'system'
    finally:
        manager.theme_changed.disconnect(seen.append)


def test_system_choice_follows_the_os_while_open(app, isolated_data, monkeypatch):
    manager = appearance.manager()
    monkeypatch.setattr(appearance, 'os_scheme', lambda app=None: 'dark')
    manager._os_changed()
    assert theme.MODE == 'dark'
    switch('light')                                         # a fixed choice ignores the OS
    manager._os_changed()
    assert theme.MODE == 'light'
    monkeypatch.setattr(appearance, 'os_scheme', lambda app=None: None)
    switch('system')
    assert theme.MODE == 'light'


# ---------- shared widgets and the shell follow a switch (no cached colours) ----------

def _grab(widget):
    widget.resize(widget.sizeHint().expandedTo(widget.minimumSizeHint()))
    QApplication.processEvents()
    return widget.grab().toImage()


def _shared_widgets():
    from core import widgets
    from PySide6.QtWidgets import QVBoxLayout, QWidget
    page = QWidget()
    page.setObjectName('Page')
    page.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    col = QVBoxLayout(page)
    header = widgets.VerdictHeader()
    header.set_verdict(Status.WARNING, 'Your system drive is almost full.', 'Everything else is fine.',
                       'Checked 14:32:05')
    header.add_action(widgets.button('Copy report', icon='copy'))
    header.add_action(widgets.button('Open Storage', 'primary', icon='folder-tree'))
    col.addWidget(header)
    for status in Status:
        col.addWidget(widgets.StatusBadge(status, 'why'))
    strip = widgets.RangeStrip(0, 200, 0, 80, '0 ms', '200 ms')
    strip.set_value(24, Status.GOOD, '24 ms')
    col.addWidget(strip)
    high = widgets.RangeStrip(-90, -30, -70, -30, '−90 dBm', '−30 dBm')
    high.set_value(-61, Status.GOOD)
    col.addWidget(high)
    col.addWidget(widgets.LimitedNote('2 checks can’t see everything here.', widgets.button('Install helpers')))
    meter = widgets.Meter()
    meter.set_percent(40)
    col.addWidget(meter)
    col.addWidget(widgets.rule(strong=True))
    disabled = widgets.button('Run check', 'primary')
    disabled.setEnabled(False)
    col.addWidget(disabled)
    return page


def test_shared_widgets_after_a_switch_look_exactly_like_a_fresh_build(app, qtbot):
    built_light = _shared_widgets()
    qtbot.addWidget(built_light)
    first_light = _grab(built_light)
    switch('dark')
    fresh_dark = _shared_widgets()
    qtbot.addWidget(fresh_dark)
    assert _grab(built_light) == _grab(fresh_dark), 'a shared widget kept a light colour after switching to dark'
    assert _grab(built_light) != first_light
    switch('light')
    assert _grab(built_light) == first_light and _grab(fresh_dark) == first_light


def test_badge_keeps_its_api_for_the_old_pages(in_language):
    from core.widgets import StatusBadge
    from core.verdict import label, word
    badge = StatusBadge(Status.LIMITED, 'Needs a helper program.')
    assert badge.text() == label(Status.LIMITED) and badge.status == Status.LIMITED
    badge.set_status(Status.CRITICAL)
    assert badge.word.text() == word(Status.CRITICAL) and badge.property('status') == 'critical'
    assert badge.accessibleName() == word(Status.CRITICAL)


def test_range_strip_puts_healthy_over_the_healthy_end_and_clamps(app):
    from core.widgets import RangeStrip
    strip = RangeStrip(0, 100, 0, 85, '0 %', '100 %')
    strip.set_value(150, Status.CRITICAL, '150 %')
    assert strip.x(150) == strip.x(100) and strip.x(-5) == strip.x(0)
    assert '150 %' in strip.toolTip()
    with pytest.raises(ValueError):
        RangeStrip(10, 10, 0, 1)


def _pixel(widget, x, y) -> str:
    return QColor(widget.grab().toImage().pixelColor(x, y)).name().upper()


def test_main_window_shell_switches_live(ctx, qtbot):
    from app.window import MainWindow
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.resize(1000, 720)
    sidebar = window.findChild(QWidget, 'SidebarBody')
    assert sidebar is not None
    assert _pixel(sidebar, 5, sidebar.height() - 5) == theme.LIGHT_COLOURS['rail'].upper()
    switch('dark')
    assert _pixel(sidebar, 5, sidebar.height() - 5) == theme.DARK_COLOURS['rail'].upper()
    page = window.stack.currentWidget()
    assert _pixel(window.stack, window.stack.width() - 3, window.stack.height() - 3) == \
        theme.DARK_COLOURS['paper'].upper(), page
    window.close()


def test_sidebar_is_grouped_and_fits_a_720_px_window(ctx, qtbot, in_language):
    from app import registry, texts
    from app.window import SETTINGS_ID, MainWindow
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    assert set(window.group_labels) == {'network', 'computer'}
    assert window.group_labels['network'].text() == texts.GROUPS['network']
    ids = [t.id for t in window.tools]
    assert {t.group for t in window.tools if t.id in ('overview', 'wizard')} == {'top'}
    assert registry.GROUPS['disk_health'] == 'computer' and registry.GROUPS['latency'] == 'network'
    body = window.findChild(QWidget, 'SidebarBody')
    needed = body.sizeHint().height() + window.nav[SETTINGS_ID].sizeHint().height() + 2 * theme.SPACE[3]
    assert needed + 2 * theme.SIZE['nav_row'] <= 720, needed     # room for the two M9 tools too
    assert len(ids) + 1 == len(window.nav)
    window.close()


def test_a_tool_can_name_its_own_group_and_icon():
    from app import registry

    class Module:
        GROUP = 'network'
        ICON = 'wifi'
    assert registry.Tool('x', 'X', 1, Module).group == 'network'
    assert registry.Tool('x', 'X', 1, Module).icon == 'wifi'
    assert registry.Tool('unknown', 'U', 1, None).group == registry.DEFAULT_GROUP
    assert registry.Tool('unknown', 'U', 1, None).icon == registry.DEFAULT_ICON


@pytest.mark.parametrize('mode', ['light', 'dark'])
def test_every_page_builds_in_both_modes_and_languages_and_survives_a_switch(ctx, qtbot, mode, in_language):
    from app.window import SETTINGS_ID, ErrorPage, MainWindow
    switch(mode)
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.resize(1000, 720)
    keys = [tool.id for tool in window.tools] + [SETTINGS_ID]
    for key in keys:
        window.open(key)
        assert not isinstance(window.stack.currentWidget(), ErrorPage), key
        window.grab()
    switch('light' if mode == 'dark' else 'dark')
    for key in keys:
        window.open(key)
        window.grab()
    window.close()


# ---------- Settings → Appearance ----------

def test_appearance_in_settings_saves_and_applies_at_once(ctx, qtbot, in_language):
    from app import texts
    from app.settings_page import SettingsPage
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    assert page.appearance.currentData() == 'system' and not page.appearance_hint.isHidden()
    assert page.appearance.itemText(2) == texts.APPEARANCE_CHOICES['dark']
    page.appearance.setCurrentIndex(page.appearance.findData('dark'))
    assert ctx.settings.get(appearance.SETTING) == 'dark' and theme.MODE == 'dark'
    assert page.appearance_hint.isHidden()
    page.appearance.setCurrentIndex(page.appearance.findData('system'))
    assert theme.MODE == 'light' and not page.appearance_hint.isHidden()


def _key(widget):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier))


def _focus(widget, reason=Qt.FocusReason.TabFocusReason, kind='in'):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QFocusEvent
    event = QEvent.Type.FocusIn if kind == 'in' else QEvent.Type.FocusOut
    QApplication.sendEvent(widget, QFocusEvent(event, reason))


def _click(widget):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    QApplication.sendEvent(widget, QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(2, 2), QPointF(2, 2),
                                               Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                                               Qt.KeyboardModifier.NoModifier))


def test_focus_ring_shows_only_after_a_key_and_survives_its_window_closing(app, qtbot):
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QHBoxLayout
    from core import widgets
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)                           # the button touches its parent's edge
    first, second = widgets.button('One'), widgets.button('Two', 'primary')
    row.addWidget(first)
    row.addWidget(second)
    window = QWidget()
    outer = QHBoxLayout(window)
    outer.addWidget(holder)
    window.show()
    QApplication.processEvents()
    _click(second)                                               # mouse user: no ring, whatever the focus reason
    _focus(first, Qt.FocusReason.OtherFocusReason)
    assert widgets._live_ring() is None or widgets._live_ring().isHidden()
    _key(first)
    _focus(first)
    ring = widgets._live_ring()
    assert ring.target is first and not ring.isHidden()
    assert ring.parentWidget() is window                         # drawn in the window: the holder can't cut it
    out = theme.FOCUS_RING['width'] + theme.FOCUS_RING['gap']
    assert ring.geometry().left() == first.mapTo(window, first.rect().topLeft()).x() - out
    _focus(first, kind='out')
    assert ring.isHidden()
    _focus(second)
    assert ring.target is second
    _click(second)                                               # a click hides it
    assert ring.isHidden()
    _key(second)
    _focus(second)
    window.deleteLater()                                         # the ring lives in this window and goes with it
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    assert widgets._live_ring() is None
    box = QWidget()
    qtbot.addWidget(box)
    other = widgets.button('Three')
    QHBoxLayout(box).addWidget(other)
    box.show()
    _focus(other, kind='out')                                    # no crash
    _key(other)
    _focus(other)
    assert widgets._live_ring().target is other


def test_sidebar_rows_take_focus_by_tab_only(ctx, qtbot):
    from app.window import MainWindow
    window = MainWindow(ctx)
    qtbot.addWidget(window)
    assert all(b.focusPolicy() == Qt.FocusPolicy.TabFocus for b in window.nav.values())
    assert ':checked:focus' in theme.build_qss()                 # focus keeps the selected marker
    window.close()


def test_settings_appearance_follows_a_choice_made_elsewhere(ctx, qtbot):
    from app.settings_page import SettingsPage
    page = SettingsPage(ctx)
    qtbot.addWidget(page)
    seen = []
    ctx.theme.theme_changed.connect(seen.append)
    try:
        ctx.theme.set_choice('light')                            # e.g. Run setup again: same mode, new choice
        assert page.appearance.currentData() == 'light' and page.appearance_hint.isHidden()
        ctx.theme.set_choice('dark')
        assert page.appearance.currentData() == 'dark' and seen == ['dark']
    finally:
        ctx.theme.theme_changed.disconnect(seen.append)


def test_small_shared_details(app, in_language):
    from core import texts, widgets
    strip = widgets.RangeStrip(0, 200, 0, 80, unit='ms')
    strip.set_value(24, Status.GOOD)
    assert '24 ms' in strip.toolTip() and '0 – 80 ms' in strip.toolTip() and '200 ms' in strip.toolTip()
    assert texts.HEALTHY == ('ideal' if in_language == 'es-MX' else 'healthy')
    assert widgets.chart_font().pixelSize() == theme.TYPE['axis'][0] == 12
    icon_button = widgets.button('Copy report', icon='copy')
    assert icon_button.accessibleName() == 'Copy report'
    assert theme.contrast(theme.LIGHT_COLOURS['range_band'], theme.LIGHT_COLOURS['range_track']) >= 3
    assert theme.contrast(theme.DARK_COLOURS['range_band'], theme.DARK_COLOURS['range_track']) >= 3


def test_the_drop_down_arrow_is_drawn_in_each_modes_muted_ink():
    import re
    from pathlib import Path
    before = theme.MODE
    try:
        for mode in ('light', 'dark'):
            theme.set_mode(mode)
            sheet = theme.build_qss()
            found = re.search(r'QComboBox::down-arrow \{ image: url\("([^"]+)"\)', sheet)
            assert found, mode
            drawn = Path(found.group(1)).read_text(encoding='utf-8')
            assert f'stroke="{theme.COLOURS["ink_muted"].lower()}"' in drawn.lower() and '<path' in drawn
    finally:
        theme.set_mode(before)


def test_the_arrow_path_survives_an_apostrophe_in_the_profile_folder(tmp_path, monkeypatch):
    import re
    from core import paths
    monkeypatch.setattr(paths, 'cache_dir', lambda: tmp_path / "O'Brien" / 'cache')
    sheet = theme.build_qss()
    found = re.search(r'QComboBox::down-arrow \{ image: url\("([^"]+)"\)', sheet)
    assert found and "O'Brien" in found.group(1)
    from pathlib import Path
    assert Path(found.group(1)).is_file()


def test_without_a_writable_cache_qt_keeps_its_own_drop_down_arrow(tmp_path, monkeypatch):
    from core import paths
    blocker = tmp_path / 'not-a-folder'
    blocker.write_text('x')
    monkeypatch.setattr(paths, 'cache_dir', lambda: blocker / 'cache')   # a file where the folder should be
    sheet = theme.build_qss()
    assert 'QComboBox::down-arrow' not in sheet and 'QComboBox::drop-down' not in sheet
    assert 'QComboBox' in sheet                                          # the rest of the style is still there


def test_a_damaged_arrow_file_is_written_again(tmp_path, monkeypatch):
    from core import paths
    monkeypatch.setattr(paths, 'cache_dir', lambda: tmp_path)
    path = theme.arrow_file('#123456')
    from pathlib import Path
    Path(path).write_text('<svg>broken', encoding='utf-8')
    assert theme.arrow_file('#123456') == path
    assert Path(path).read_text(encoding='utf-8') == theme.CHEVRON.format(colour='#123456')
