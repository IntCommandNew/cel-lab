"""Sentences people write without having read the guide: negations, halves, fractions, numbers that
go on from the sentence before, missing cell types and well-known automata that do not fit."""

import pytest

from cellab.model.describe import describe_rule
from cellab.nlp import parse, questions

CELLS = "Cells are dead or alive. "
FIRE = "Cells are empty, tree or fire. "
BORN = "A dead cell becomes alive if it has exactly 3 alive neighbours."


def rules(text):
    result = parse(text)
    assert result.ok, result.errors
    return [describe_rule(rule) for rule in result.automaton.rules]


def problems(text):
    result = parse(text)
    assert not result.ok
    return " ".join(issue.message for issue in result.errors)


@pytest.mark.parametrize(
    "stays",
    [
        "Live cells never die.",
        "A live cell does not die.",
        "Live cells don't die.",
        "A live cell can never become dead.",
        "Living cells will not die.",
    ],
)
def test_never_dying_is_staying_alive(stays):
    assert rules(f"{CELLS}{stays} A dead cell with 3 live neighbours is born.") == [BORN]
    assert rules(f"Game of Life. {stays}") == [BORN]


def test_not_dying_under_a_condition():
    told = CELLS + "A live cell does not die if it has 2 or 3 live neighbours, otherwise it dies."
    life = "An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours."
    assert rules(told) == [life]


@pytest.mark.parametrize(
    "told",
    [
        "A live cell never dies unless it has more than 3 live neighbours.",
        "A dead cell becomes alive if it does not have 3 alive neighbours and 2 dead neighbours.",
        "A dead cell becomes alive if it does not have 3 alive neighbours or 2 dead neighbours.",
    ],
)
def test_negations_with_two_meanings_are_refused(told):
    assert "Not understood" in problems(CELLS + told)


def test_a_negation_next_to_a_condition_of_its_own():
    told = "if it does not have any alive neighbours and it has 2 dead neighbours."
    assert len(rules(f"{CELLS}A dead cell becomes alive {told}")) == 1


@pytest.mark.parametrize("told", ["Trees never burn.", "Trees do not become empty."])
def test_never_with_three_cell_types_asks_what_happens(told):
    """Not becoming fire is not staying a tree: it could still become empty."""
    message = problems(FIRE + told)
    assert "Tree cells stay tree" in message and "always become" not in message


@pytest.mark.parametrize(
    ("share", "meaning"),
    [
        ("at least half of its neighbours are alive", "at least 4 alive neighbours"),
        ("half or more of its neighbours are alive", "at least 4 alive neighbours"),
        ("half of its neighbours are alive", "exactly 4 alive neighbours"),
        ("exactly half the neighbours are alive", "exactly 4 alive neighbours"),
        ("at most half of its neighbours are alive", "at most 4 alive neighbours"),
        ("less than half of its neighbours are alive", "fewer than 4 alive neighbours"),
        ("more than half of its neighbours are alive", "at least 5 alive neighbours"),
        ("it has an even number of alive neighbours", "exactly 0, 2, 4, 6 or 8 alive neighbours"),
        ("an odd number of its neighbours are alive", "exactly 1, 3, 5 or 7 alive neighbours"),
        ("it does not have 3 alive neighbours", "a number of alive neighbours other than 3"),
        ("it doesn't have any alive neighbours", "exactly 0 alive neighbours"),
        ("it does not have at least 2 alive neighbours", "fewer than 2 alive neighbours"),
        ("it is not next to an alive cell", "exactly 0 alive neighbours"),
    ],
)
def test_conditions(share, meaning):
    assert rules(f"{CELLS}A dead cell becomes alive if {share}.") == [
        f"A dead cell becomes alive if it has {meaning}."
    ]


def test_does_not_have_before_the_change():
    told = CELLS + "If a dead cell does not have 3 live neighbours, it becomes alive."
    assert rules(told) == [
        "A dead cell becomes alive if it has a number of alive neighbours other than 3."
    ]


def test_half_of_an_odd_number():
    row = CELLS + "Each cell looks at its left and right neighbours. A dead cell becomes alive if "
    assert rules(row + "half of its neighbours are alive.")[0].endswith(
        "exactly 1 alive neighbour."
    )


@pytest.mark.parametrize(("said", "value"), [("1/4", 0.25), ("1 / 8", 0.125), ("3/4", 0.75)])
def test_a_chance_as_a_fraction(said, value):
    for told in (
        f"becomes alive with probability {said}",
        f"has a {said} chance of becoming alive",
    ):
        result = parse(f"{CELLS}A dead cell {told}.")
        assert result.ok and result.automaton.rules[0].probability == value


@pytest.mark.parametrize("said", ["1/0", "5/4", "0/4"])
def test_an_impossible_fraction(said):
    assert "more than 0%" in problems(f"{CELLS}A dead cell becomes alive with probability {said}.")


def test_a_start_with_a_fraction():
    result = parse(CELLS + "Dead cells always become alive. Start with 1/4 live cells at random.")
    assert dict(result.automaton.initial_world.probabilities) == {"alive": 0.25}


@pytest.mark.parametrize(
    "told",
    [
        "If a cell has fewer than 2 live neighbours it dies. If it has more than 3 it dies too.",
        "A live cell with fewer than 2 live neighbours dies. It dies as well with more than 3.",
        "A live cell dies if it has fewer than 2 live neighbours. It also dies with more than 3.",
    ],
)
def test_a_number_goes_on_from_the_sentence_before(told):
    result = parse(CELLS + told)
    assert result.ok and not result.warnings, result.issues
    assert [describe_rule(rule) for rule in result.automaton.rules] == [
        "An alive cell becomes dead if it has fewer than 2 alive neighbours.",
        "An alive cell becomes dead if it has more than 3 alive neighbours.",
    ]
    assert any("is read as more than 3 alive neighbours" in i.message for i in result.issues)


@pytest.mark.parametrize(
    ("told", "answers"),
    [
        (CELLS + "A live cell dies if it has 4 or more neighbours.", ["alive", "dead"]),
        (CELLS + "Dead cells with 3 neighbours become alive.", ["alive", "dead"]),
        (FIRE + "A tree becomes fire if it has 2 neighbours.", ["tree", "fire", "empty"]),
    ],
)
def test_which_neighbours_are_counted(told, answers):
    (question,) = questions(parse(told))
    assert "which cell type" in question.message
    assert [a.label for a in question.answers] == [f"Count {name} neighbours" for name in answers]
    for name, answer in zip(answers, question.answers, strict=True):
        assert f"{name} neighbour" in rules(answer.text)[0]


def test_counts_can_not_be_compared():
    told = CELLS + "A dead cell becomes alive if it has more alive neighbours than dead neighbours."
    assert "can not be compared" in problems(told)


@pytest.mark.parametrize(
    "told",
    [
        "Langton's ant.",
        "I want to simulate Langton's Ant on a 50 by 50 grid.",
        "The abelian sandpile model.",
        "Wa-Tor",
        "Schelling's segregation model.",
        "Lenia",
    ],
)
def test_known_automata_that_do_not_fit(told):
    message = problems(told)
    assert "cell types are missing" not in message
    (question,) = questions(parse(told))
    assert len(question.answers) == 2
    assert all(parse(answer.text).ok for answer in question.answers)
