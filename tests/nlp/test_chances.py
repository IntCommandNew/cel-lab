"""Chances in rules, checked by counting what cells do on a large grid."""

import numpy as np
import pytest

from cellab.engine import step
from cellab.model import describe_rule
from cellab.nlp import PROBLEM, parse

TWO = "Cells are off or on, on a 400 by 400 grid. "
THREE = "Cells are red, green or blue, on a 400 by 400 grid. "


def read(text):
    result = parse(text)
    assert result.ok and not result.warnings, [str(i) for i in result.issues]
    return result.automaton


def errors(text):
    return [i.message for i in parse(text).errors]


def shares(text, state=0, seed=5):
    """What cells of one state become in a generation of a world made of them, as shares."""
    automaton = read(text)
    world = np.full((400, 400), state, dtype=np.uint8)
    after = step(automaton, world, np.random.default_rng(seed))
    return np.bincount(after.ravel(), minlength=len(automaton.states)) / after.size


@pytest.mark.parametrize(
    "sentence",
    [
        "An off cell becomes on with probability 0.2.",
        "An off cell becomes on with a probability of 20%.",
        "An off cell becomes on with a 20% chance.",
        "Off becomes on, with probability 1 in 5.",
        "With probability 0.2, an off cell becomes on.",
        "An off cell has a 20% chance of becoming on.",
        "Off cells have a probability of 0.2 to become on in each generation.",
        "There is a 1 in 5 chance that an off cell becomes on.",
        "20% of the off cells become on each generation.",
        "An off cell becomes on 20% of the time.",
        "An off cell with no on neighbours becomes on with probability 0.2.",
        "An off cell becomes on with probability 0.2 if it has 0 on neighbours.",
        "An off cell stays off with probability 0.8, otherwise it becomes on.",
        "An off cell with 3 on neighbours becomes on, otherwise it becomes on with a 20% chance.",
    ],
)
def test_ways_to_say_a_chance(sentence):
    assert shares(TWO + sentence) == pytest.approx([0.8, 0.2], abs=0.01)


@pytest.mark.parametrize(
    ("sentence", "expected"),
    [
        ("Red becomes green with probability 0.3, otherwise blue.", [0, 0.3, 0.7]),
        ("Red becomes green with a 30% chance, otherwise it becomes blue.", [0, 0.3, 0.7]),
        ("A red cell becomes green with 30% and blue with 30%.", [0.4, 0.3, 0.3]),
        ("Red becomes green with probability 0.3 or blue with probability 0.7.", [0, 0.3, 0.7]),
        (
            "Red becomes green with a 10% chance. Red becomes blue with a 50% chance.",
            [0.4, 0.1, 0.5],
        ),
        (
            "A red cell with 8 red neighbours becomes green with probability 0.5 and blue with "
            "probability 0.25.",
            [0.25, 0.5, 0.25],
        ),
    ],
)
def test_several_outcomes_get_the_chances_that_were_written(sentence, expected):
    assert shares(THREE + sentence) == pytest.approx(expected, abs=0.01)


def test_the_stored_chance_is_reported_when_it_differs():
    result = parse(THREE + "Red becomes green with 30% and blue with 30%.")
    assert [r.probability for r in result.automaton.rules] == [0.3, 0.428571]
    assert "0.429 for the red cells left over, which is 30% of all" in result.notices[0].message


def test_majority_with_a_chance():
    automaton = read("Cells are A or B. Each cell takes the majority state with probability 0.9.")
    assert {r.probability for r in automaton.rules} == {0.9}


def test_certain_and_tiny_chances():
    assert read(TWO + "Off becomes on with probability 1.").rules[0].probability is None
    rare = read(TWO + "Off becomes on with a 0.00001% chance.").rules[0]
    assert rare.probability == pytest.approx(1e-7)


def test_our_own_wording_reads_back():
    text = TWO + "An off cell becomes on with probability 0.25 if it has 2 on neighbours. "
    automaton = read(text + "On cells become off with probability 0.5.")
    again = read(TWO + " ".join(describe_rule(r) for r in automaton.rules))
    assert again.rules == automaton.rules


@pytest.mark.parametrize(
    ("sentence", "message"),
    [
        ("Red becomes green with probability 1.5.", "at most 100%"),
        ("Red becomes green with a 0% chance.", "more than 0%"),
        ("Red becomes green with 80% and blue with 30%.", "add up to 110%"),
        (
            "Red becomes green with a 10% chance. Red becomes green with a 20% chance.",
            "contradicts",
        ),
        ("Red stays red with probability 0.8.", "red cells become ... with probability 0.2"),
        (
            "A red cell becomes green with probability 0.5 if it has 2 green neighbours, otherwise "
            "it becomes blue.",
            "when the draw fails",
        ),
        ("Red sometimes becomes green.", "Say how likely"),
        ("Red becomes green with some probability.", "Write a chance like"),
    ],
)
def test_nonsense(sentence, message):
    (error,) = errors(THREE + sentence + " Blue becomes red.")
    assert message in error


def test_a_share_of_neighbours_is_not_a_chance():
    assert errors(TWO + "An off cell becomes on with 30% on neighbours.")


def test_spans():
    text = TWO + "Off becomes on with probability 0.2. On becomes off with probability 7."
    result = parse(text)
    quoted = [(s.kind, result.quote(s)) for s in result.spans if s.kind in ("chance", PROBLEM)]
    assert sorted(quoted) == [
        ("chance", "with probability 0.2"),
        ("chance", "with probability 7"),
        (PROBLEM, "with probability 7"),
    ]
