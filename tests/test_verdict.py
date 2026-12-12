"""The status scale: colour + symbol + word, worst-first, and "Limited" never makes the verdict worse."""
from __future__ import annotations

from core import theme
from core.language import Plural
from core.verdict import SYMBOL, Status, Verdict, label, overall, problems, word, worst

MORE = Plural('1 more.', '{count} more.')


def test_every_status_has_a_colour_a_symbol_and_a_word(in_language):
    for status in Status:
        assert theme.STATUS_COLOURS[status.value].startswith('#')
        assert SYMBOL[status]
        assert word(status)
        assert label(status) == f'{SYMBOL[status]} {word(status)}'
    assert len(set(SYMBOL.values())) == len(Status)


def test_status_colours_are_not_the_accent():
    assert theme.PALETTE['accent'] not in theme.STATUS_COLOURS.values()


def test_words_in_spanish():
    from core import language
    language.use(language.SPANISH)
    assert [word(s) for s in Status] == ['Bien', 'Atención', 'Crítico', 'Limitado']


def test_worst():
    assert worst([Status.GOOD, Status.WARNING, Status.LIMITED]) == Status.WARNING
    assert worst([Status.WARNING, Status.CRITICAL]) == Status.CRITICAL
    assert worst([]) == Status.GOOD


def test_overall_all_good_ignores_limited_parts():
    verdicts = [Verdict(Status.GOOD, 'a'), Verdict(Status.LIMITED, 'needs admin')]
    assert overall(verdicts, 'All fine.', MORE) == Verdict(Status.GOOD, 'All fine.')


def test_overall_names_the_worst_problem_and_counts_the_rest():
    verdicts = [Verdict(Status.WARNING, 'Memory high.'), Verdict(Status.CRITICAL, 'Drive full.'),
                Verdict(Status.WARNING, 'Hot.'), Verdict(Status.GOOD, 'ok')]
    result = overall(verdicts, 'All fine.', MORE)
    assert result == Verdict(Status.CRITICAL, 'Drive full. 2 more.')
    assert [v.text for v in problems(verdicts)] == ['Drive full.', 'Memory high.', 'Hot.']


def test_overall_when_nothing_could_be_read_is_limited():
    result = overall([Verdict(Status.LIMITED, 'Cannot read.')], 'All fine.', MORE)
    assert result.status == Status.LIMITED
