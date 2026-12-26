import time

import pytest

from cellab.nlp import parse
from cellab.nlp.suggest import EXAMPLES, _examples

LIFE = "Cells are dead or alive. "


def errors(text):
    result = parse(text)
    assert not result.ok
    return [str(i) for i in result.errors]


@pytest.mark.parametrize("example", _examples(["dead", "alive"]), ids=EXAMPLES)
def test_every_example_we_suggest_can_be_read(example):
    assert parse(LIFE + example).unread == []


@pytest.mark.parametrize(
    ("typed", "meant"),
    [
        (
            "A dead cell becomes alvie if 3 neighbours are alive",
            "A dead cell becomes alive if 3 neighbours are alive",
        ),
        (
            "A dead cel becoms alive with 3 alvie nieghbours",
            "A dead cell becomes alive with 3 alive neighbours",
        ),
        ("The gird is 40\u00d730", "The grid is 40\u00d730"),
        ("The edges warp around", "The edges wrap around"),
        ("Use the Moore neigbourhood", "Use the Moore neighbourhood"),
    ],
)
def test_did_you_mean(typed, meant):
    assert errors(f"{LIFE}{typed}.") == [f'Not understood: "{typed}". Did you mean "{meant}"?']
    assert parse(f"{LIFE}{meant}.").unread == []


def test_typo_in_a_sentence_that_needs_the_one_before():
    text = LIFE + "A live cell survives with 2 or 3 live neighbours. Othrwise it dies."
    assert 'Did you mean "Otherwise it dies"?' in errors(text)[0]
    assert parse(text).warnings == []  # not "nothing says what happens": the user did say it


def test_typo_in_the_cell_types():
    assert 'Did you mean "Cells are dead or alive"?' in errors("Cels are dead or alive.")[0]


@pytest.mark.parametrize(
    ("sentence", "word"),
    [
        ("A dead cell becomes burning if it has 3 alive neighbours", "burning"),
        ("A Purple cell becomes alive if 3 neighbours are alive", "Purple"),
        ("A dead cell becomes alive if it has 3 purple neighbours", "purple"),
        ("Everything outside the grid is purple", "purple"),
    ],
)
def test_a_cell_type_that_does_not_exist(sentence, word):
    (message,) = errors(LIFE + sentence)
    assert message == f'"{word}" in "{sentence}" is not one of the cell types: dead, alive.'


@pytest.mark.parametrize(
    ("sentence", "reason"),
    [
        ("A dead cell moves to the right", "can not move"),
        ("A dead cell becomes alive if the cell above it is alive", "directions"),
        ("A dead cell loses energy", "nothing but its state"),
        ("A dead cell sometimes becomes alive", "how likely"),
        ("Elementary rule 300", "0 to 255"),
        ("The rule is B2/S/C3", "like B3/S23"),
        ("A cell becomes the most common state around it when lucky", "can not be compared"),
    ],
)
def test_out_of_scope(sentence, reason):
    assert reason in errors(LIFE + sentence)[0]


def test_elementary_rule_without_cell_types():
    assert "0 to 255" in errors("Elementary rule 300 on a row of 81 cells.")[0]


def test_the_closest_example_uses_the_users_cell_types():
    (message,) = errors("Cells are empty or sand. Sand cells become empty when lucky.")
    assert 'Try a sentence like "' in message and "sand" in message.split("like")[1].lower()


def test_which_neighbours():
    (message,) = errors(LIFE + "Only adjacent cells count as neighbours.")
    assert "8 surrounding" in message and "4 orthogonal" in message


def test_missing_cell_types_are_reported_once():
    text = "A dead cell becomes alive if it has 3 alive neighbours. A live cell dies."
    assert len(errors(text)) == 1 and "cell types are missing" in errors(text)[0]
    assert len(parse(text).unread) == 2


@pytest.mark.parametrize(
    ("quantity", "problem"),
    [("exactly 9", "can never apply"), ("between 4 and 2", "smaller number first")],
)
def test_validator_messages_quote_the_user(quantity, problem):
    sentence = f"A dead cell becomes alive if it has {quantity} alive neighbours"
    (message,) = errors(f"{LIFE}{sentence}.")
    assert message.startswith(f'"{sentence}"') and problem in message


def test_unread_rules_are_not_also_called_missing():
    assert parse(LIFE + "Dead cells do something odd.").warnings == []


def test_a_very_long_sentence():
    (message,) = errors(LIFE + "A dead cell becomes alive " + "and so on " * 40)
    assert "splitting it" in message and len(message) < 150


def test_many_bad_sentences_are_explained_quickly():
    text = LIFE + "A dead cell perhaps becomes somewhat alive when lucky and happy. " * 200
    start = time.perf_counter()
    assert not parse(text).ok
    assert time.perf_counter() - start < 3


@pytest.mark.parametrize(
    "condition",
    [
        "it has 3 alive neighbours and 1 dead neighbour or 5 alive neighbours",
        "it has 3 alive neighbours or 5 alive neighbours and 1 dead neighbour",
        "it has 1 dead neighbour, or 3 alive neighbours and 5 dead neighbours",
    ],
)
def test_and_with_or_is_named_as_the_problem(condition):
    (message,) = errors(LIFE + f"A dead cell becomes alive if {condition}.")
    assert 'both "and" and "or"' in message and "each case" in message


@pytest.mark.parametrize(
    "sentence",
    [
        "A dead or alive cell becomes alive if it has 3 alive neighbours and good luck",
        "A dead cell becomes alive if it has 2 or 3 alive neighbours and good luck",
    ],
)
def test_and_with_or_is_not_blamed_for_something_else(sentence):
    (message,) = errors(f"{LIFE}{sentence}.")
    assert "both" not in message


@pytest.mark.parametrize(
    "sentence",
    [
        "An alive cell older than 3 generations dies",
        "An alive cell dies if it has been alive for 3 generations",
        "A cell that is 5 steps old dies",
    ],
)
def test_the_age_of_a_cell(sentence):
    (message,) = errors(f"{LIFE}{sentence}.")
    assert "how long it has been in its state" in message
