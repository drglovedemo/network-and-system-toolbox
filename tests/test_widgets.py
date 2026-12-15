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
