"""Doing without a sentence nothing could read: only when chosen, and with a word of warning."""

import time

import pytest

from cellab.nlp import parse, questions
from cellab.nlp.leave_out import LABEL, LABEL_ANYWAY, NOTE

LIFE = "Cells are dead or alive."
RULE = "Dead cells become alive."


def without(text):
    """The offers to leave a sentence out, one per unread sentence that has one."""
    return [q.leave_out for q in questions(parse(text)) if q.leave_out]


@pytest.mark.parametrize(
    ("text", "left"),
    [
        (f"Something pretty happens. {LIFE} {RULE}", f"{LIFE} {RULE}"),
        (f"{LIFE} Something pretty happens! {RULE}", f"{LIFE} {RULE}"),
        (f"{LIFE} {RULE} Something pretty happens.", f"{LIFE} {RULE}"),
        (f"{LIFE}\nSomething pretty happens\n{RULE}\n", f"{LIFE}\n{RULE}\n"),
        (f"{LIFE}\n{RULE}\nSomething pretty happens", f"{LIFE}\n{RULE}"),
        (f"{LIFE}\n\nSomething pretty happens.\n\n{RULE}", f"{LIFE}\n\n\n{RULE}"),
        (f"{LIFE}\n- Something pretty happens\n- {RULE}", f"{LIFE}\n- {RULE}"),
        (f"{LIFE}\n1. Something pretty happens\n2. {RULE}", f"{LIFE}\n2. {RULE}"),
        (f"{LIFE}\n- Something pretty happens. {RULE}", f"{LIFE}\n- {RULE}"),
        (f"{LIFE} Something pretty\nhappens here. {RULE}", f"{LIFE} {RULE}"),
        (f"{LIFE}\r\nSomething pretty happens.\r\n{RULE}", f"{LIFE}\r\n{RULE}"),
        (
            f"{LIFE}\nStart with this odd thing:\n.#.\n###\n{RULE}",
            f"{LIFE}\n{RULE}",
        ),
        (
            "Rule 110, 150 cells wide, starting with one black cell at the right end.",
            "Rule 110, 150 cells wide.",
        ),
    ],
)
def test_the_rest_of_the_text_stays_as_typed(text, left):
    (answer,) = without(text)
    assert answer.text == left
    assert parse(left).ok


FOREST = "Cells are empty, tree or fire. Fire becomes empty. "


@pytest.mark.parametrize(
    "sentence",
    [
        "Something pretty happens.",
        "I want to simulate a fire in a forest.",  # "fire" is a cell type here
        "This is a model of our town.",
    ],
)
def test_an_introduction_is_left_out_without_a_warning(sentence):
    (answer,) = without(FOREST + sentence)
    assert (answer.label, answer.note) == (LABEL, "")


@pytest.mark.parametrize(
    "sentence",
    [
        "Imagine a 20x20 field of grass.",
        "Trees fear fire.",
        "If it rains, everything gets wet.",
        "The edges are made of stone.",
        "Simulate a fire that spreads until everything is gone.",
        "Make a tree explode, then rest.",
        "Start with something nice.",
        "Things sometimes happen.",
    ],
)
def test_what_may_be_a_rule_or_a_setting_has_a_warning(sentence):
    (answer,) = without(FOREST + sentence)
    assert (answer.label, answer.note) == (LABEL_ANYWAY, NOTE)


@pytest.mark.parametrize(
    "after", ["Otherwise it dies.", "It becomes dead.", "And they become dead.", "If it is, bye."]
)
def test_a_sentence_the_next_one_depends_on_is_kept(after):
    first = "An alive cell explodes with joy."
    assert not any(first in q.message and q.leave_out for q in _asked(f"{LIFE} {first} {after}"))


def test_other_sentences_never_run_together():
    text = f"{LIFE}\nThe grid is 20 by 20\nOdd things; and the edges wrap."
    assert not any("Odd things" in q.message and q.leave_out for q in _asked(text))


def test_it_is_not_called_a_wrong_cell_type():
    (error, _) = parse(f"{LIFE} An alive cell explodes. Otherwise it dies.").errors
    assert "explodes" in error.message
    assert not any('"it"' in e.message for e in parse(f"{LIFE} Otherwise it dies.").errors)


def _asked(text):
    return questions(parse(text))


def test_not_offered_when_the_cell_types_are_missing():
    assert without("Cells might possibly be red or blue ones. Red cells dance.") == []


def test_corrections_come_before_leaving_out():
    (question,) = _asked(f"{LIFE} A liv cell dies.")
    assert [a.label for a in question.answers] == ['Change "liv" to "live"']
    assert question.leave_out.label == LABEL_ANYWAY


def test_several_sentences_are_left_out_one_at_a_time():
    text = f"Nice colours. {LIFE} Something pretty happens. {RULE}"
    first, second = without(text)
    assert first.text == f"{LIFE} Something pretty happens. {RULE}"
    assert second.text == f"Nice colours. {LIFE} {RULE}"
    assert len(parse(first.text).errors) == 1


def test_nothing_is_left_out_by_itself():
    result = parse(f"{LIFE} Something pretty happens. {RULE}")
    assert result.automaton is None and len(result.errors) == 1


def test_many_unread_sentences_do_not_take_long():
    result = parse(LIFE + "\n".join(f"Odd thing {i} happens to the cells." for i in range(14)))
    start = time.perf_counter()
    assert questions(result)
    assert time.perf_counter() - start < 2
