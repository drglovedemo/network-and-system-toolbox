"""Shared page widgets: the verdict header at the smallest window, the verdict splitter, page states (and the report
table). Made-up texts only."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QWidget

from core import appearance, language, widgets
from core.verdict import Status


@pytest.fixture
def app(qapp):
    appearance.manager().start(qapp, None)
    yield qapp


def _page(width: int = 492):
    """A tool page as wide as the page area of the 720 x 480 minimum window."""
    page = QWidget()
    page.setObjectName('Page')
    column = widgets.scrolling_page(page)
    return page, column


def _settle(page, width=492, height=400):
    page.resize(width, height)
    page.show()
    for _ in range(5):
        QApplication.processEvents()


@pytest.mark.parametrize('lang', [language.ENGLISH, language.SPANISH])
def test_verdict_header_never_cuts_a_wrapped_verdict_at_the_smallest_window(app, qtbot, lang):
    language.use(lang)
    page, column = _page()
    qtbot.addWidget(page)
    header = widgets.VerdictHeader()
    header.add_action(widgets.button('Comprobar de nuevo', 'primary'))
    headline, summary = widgets.split_verdict(
        'Parece que no hay ninguna VPN activa y tu proveedor ve las direcciones que visitas. Tu dirección pública es '
        'la de tu proveedor de internet, así que también puede ver qué sitios abres.')
    header.set_verdict(Status.WARNING, headline, summary, 'Revisado 14:32:05')
    column.addWidget(header)
    column.addWidget(widgets.label('Filas'))
    column.addStretch(1)
    _settle(page)
    for text in (header.sentence, header.summary, header.meta):
        assert text.height() >= text.heightForWidth(text.width()), text.text()
    short = widgets.VerdictHeader()
    short.set_verdict(Status.GOOD, 'No VPN seems to be on.')
    column.insertWidget(0, short)
    _settle(page)
    assert short.sentence.height() >= short.sentence.heightForWidth(short.sentence.width())


@pytest.mark.parametrize('text, expected', [
    ('No VPN seems to be on.', ('No VPN seems to be on.', '')),
    ('Your drive is almost full. Only 1.5 GB is free.', ('Your drive is almost full.', 'Only 1.5 GB is free.')),
    ('¿Hay una VPN? No parece. ¡Revisa la conexión!', ('¿Hay una VPN?', 'No parece. ¡Revisa la conexión!')),
    ('Speed 94.2 Mbit/s is fine… Upload is slow.', ('Speed 94.2 Mbit/s is fine…', 'Upload is slow.')),
    ('It says “done.” Then it stops.', ('It says “done.”', 'Then it stops.')),
    ('Version v.0.9.0 works', ('Version v.0.9.0 works', '')),
    ('  Two   spaces.   Here.  ', ('Two spaces.', 'Here.')),
    ('', ('', '')),
])
def test_split_verdict_takes_the_first_sentence(text, expected):
    assert widgets.split_verdict(text) == expected


def test_page_state_shows_loading_empty_and_error(app, qtbot, in_language):
    from core import texts
    page, column = _page()
    qtbot.addWidget(page)
    state = widgets.PageState()
    column.addWidget(state)
    _settle(page)
    assert state.isHidden() and state.kind == ''
    state.loading(detail='Reading 3 of 8 checks')
    assert state.kind == 'loading' and state.title.text() == texts.CHECKING
    assert not state.progress.isHidden() and state.progress.maximum() == 0 and state.icon.isHidden()
    state.loading('Checking your computer…', percent=40)
    assert state.progress.value() == 40
    scan = widgets.button('Scan drive', 'primary')
    state.empty('Nothing scanned yet', 'Scan a drive to see which folders take up the most space.', scan)
    assert state.kind == 'empty' and state.progress.isHidden() and state.action is scan and scan.isVisibleTo(state)
    again = widgets.button('Try again', 'primary')
    state.error('The speed test could not start.', 'None of the test servers answered.', again)
    assert state.kind == 'error' and not state.icon.isHidden() and not scan.isVisibleTo(state)
    assert state.accessibleName().startswith('The speed test could not start.')
    state.clear()
    assert state.isHidden() and state.progress.maximum() == 100


# ---------- the report table ----------

HEADERS = ['Status', 'Check', 'Result', 'Healthy range', 'Where it sits']


def _report():
    from core.verdict import Scale
    table = widgets.ReportTable(HEADERS)
    critical = table.add_row(Status.CRITICAL, 'System drive (C:)', '9 GB free of 476 GB', 'at least 10 % free',
                             ('Only 2 % is free. Windows needs room for updates and its swap file, so it slows down '
                              'and updates fail when the drive is this full.',),
                             Scale(0, 100, 10, 100, '0 %', '100 % free', 2, '2 % free', '%'))
    good = table.add_row(Status.GOOD, 'Internet latency', '24 ms', 'under 80 ms', ('Measured over the last minute.',),
                         Scale(0, 200, 0, 80, '0 ms', '200 ms', 24, '24 ms'))
    plain = table.add_row(None, 'Power cycles', '1,204', '')
    limited = table.add_row(Status.LIMITED, 'GPU temperature', 'Not available', 'under 83 °C',
                            'Needs the graphics driver’s own tool.')
    return table, (critical, good, plain, limited)


def test_report_table_rows_badges_reasons_and_strips(app, qtbot):
    table, (critical, good, plain, limited) = _report()
    qtbot.addWidget(table)
    assert len(table.rows) == 4
    assert critical.badge.status == Status.CRITICAL and critical.strip is not None and critical.why is not None
    assert good.why is not None and good.why.text() == 'Measured over the last minute.'     # a reason on any row
    assert plain.badge is None and plain.strip is None and plain.why is None                 # a plain number
    assert limited.strip is None and limited.result.property('role') == 'result-muted'
    assert critical.result.property('role') == 'result'
    assert '2 % free' in critical.strip.toolTip() and 'at least 10 % free' in critical.strip.toolTip()
    table.clear()
    assert table.rows == []


@pytest.mark.parametrize('width, words, strips', [(980, True, True), (720, False, True), (520, True, False)])
def test_report_table_drops_columns_when_narrow(app, qtbot, width, words, strips):
    table, (critical, *_rest) = _report()
    qtbot.addWidget(table)
    table.resize(width, 600)
    table.show()
    QApplication.processEvents()
    assert abs(table.width() - width) <= 8                     # a tiny minimum width may round it up
    assert critical.healthy.isVisible() == words and critical.strip.isVisible() == strips
    assert table.heads[table.HEALTHY].isVisible() == words and table.heads[table.WHERE].isVisible() == strips


def test_report_table_in_a_scrolling_page_settles_at_every_width_without_a_resize_loop(app, qtbot):
    """No page sets anything: the table takes the width the page offers and picks its columns from it, so crossing a
    column limit never changes that width again (it used to chase itself into a stack overflow)."""
    from core.verdict import Scale
    page, column = _page()
    qtbot.addWidget(page)
    table = widgets.ReportTable(('Estado', 'Revisión del servidor', 'Resultado obtenido', 'Rango ideal recomendado',
                                 'Dónde está'))                       # long Spanish words made it flip for ever
    for number in range(3):
        row = table.add_row(Status.WARNING, f'Servidor DNS de tu proveedor de internet número {number}',
                            '1 234,5 ms (respuestas distintas)', 'menos de 80 ms en promedio',
                            ('La respuesta tardó muchísimo más de lo normal y además cambió entre intentos.',),
                            Scale(0, 200, 0, 80, '0 ms', '200 ms', 150, '150 ms'))
        critical = critical if number else row
    column.addWidget(table)
    column.addStretch(1)
    for width in [*range(400, 1321, 20), *range(560, 960, 3)]:
        _settle(page, width)
        offered = table.parentWidget().width() - 2 * widgets.theme.SIZE['page_margin']
        def level(at):
            return 0 if at >= table.WIDE else 1 if at >= table.MEDIUM else 2
        # columns come back only HYSTERESIS px above a limit, so going wider the table may still be one level behind
        assert table._level in {level(table.width()), level(table.width() - table.HYSTERESIS)}, width
        assert abs(table.width() - offered) <= 2, width                     # all the width the page offers
        assert critical.strip.isVisible() == (table._level < 2), width


def test_report_table_clear_hides_the_old_rows_at_once(app, qtbot):
    table, rows = _report()
    qtbot.addWidget(table)
    table.show()
    QApplication.processEvents()
    old = [rows[0].name, rows[0].badge, rows[0].strip]
    table.clear()
    assert all(not widget.isVisible() for widget in old) and table.rows == []


def test_report_table_gives_wrapped_reasons_their_full_height_at_the_smallest_window(app, qtbot):
    page, column = _page()
    qtbot.addWidget(page)
    table, (critical, *_rest) = _report()
    column.addWidget(table)
    column.addStretch(1)
    _settle(page)
    _settle(page)
    why = critical.why
    assert why.height() >= why.heightForWidth(why.width()) and why.width() > 150


def test_report_table_after_a_switch_looks_like_a_fresh_build(app, qtbot):
    def grab(widget):
        widget.resize(980, 520)
        widget.show()
        QApplication.processEvents()
        return widget.grab().toImage()
    built, _ = _report()
    qtbot.addWidget(built)
    light = grab(built)
    appearance.manager().set_choice('dark')
    try:
        fresh, _ = _report()
        qtbot.addWidget(fresh)
        assert grab(built) == grab(fresh) and grab(built) != light
    finally:
        appearance.manager().set_choice('system')
