import pytest

from cellab.model import Issue, validate
from cellab.nlp import UNREAD, ParseResult, Span

TEXT = "Cells are dead or alive. Make it pretty."
DEFAULT = Issue("info", "grid", "No size given: using 40 x 30.")


@pytest.fixture
def automaton(base_definition):
    return validate(base_definition).automaton


def test_applied_defaults_are_notices_not_problems(automaton):
    result = ParseResult(automaton, [DEFAULT], TEXT)
    assert result.ok
    assert result.notices == [DEFAULT]
    assert result.errors == [] and result.warnings == []


def test_warnings_keep_the_automaton(automaton):
    result = ParseResult(automaton, [Issue("warning", "rules", "Odd.")], TEXT)
    assert result.ok and result.notices == []


def test_any_error_means_no_automaton(automaton):
    result = ParseResult(automaton, [DEFAULT, Issue("error", "", "Not understood.")], TEXT)
    assert not result.ok and result.automaton is None


def test_spans_quote_the_original_text():
    states, unread = Span(0, 24, "states"), Span(25, 40, UNREAD)
    result = ParseResult(None, [], TEXT, [states, unread])
    assert result.quote(states) == "Cells are dead or alive."
    assert [result.quote(s) for s in result.unread] == ["Make it pretty."]


@pytest.mark.parametrize(("start", "end"), [(-1, 3), (3, 3), (5, 2), (0, len(TEXT) + 1)])
def test_spans_outside_the_text_are_rejected(start, end):
    with pytest.raises(ValueError, match="outside the text"):
        ParseResult(None, [], TEXT, [Span(start, end, "state")])


def test_results_do_not_share_lists():
    ParseResult(None).spans.append(Span(0, 1, "state"))
    assert ParseResult(None).spans == []
