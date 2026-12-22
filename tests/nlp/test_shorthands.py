"""Rule notations, families of automata, "majority", "the next state" and names."""

import numpy as np
import pytest

from cellab.engine import step
from cellab.nlp import PROBLEM, parse


def read(text):
    result = parse(text)
    assert result.ok, [str(i) for i in result.issues]
    assert result.warnings == [], [str(i) for i in result.warnings]
    return result.automaton


def problems(text):
    result = parse(text)
    return [i.message for i in result.issues if i.level != "info"]


def notices(text):
    return " ".join(i.message for i in parse(text).notices)


def neighbours(world, state):
    """How many of the 8 cells around each cell have `state`, on a grid that wraps."""
    is_state = (world == state).astype(int)
    shifts = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if (y, x) != (0, 0)]
    return sum(np.roll(is_state, shift, (0, 1)) for shift in shifts)


def random_world(automaton, seed=3):
    shape = (automaton.grid.height, automaton.grid.width)
    return np.random.default_rng(seed).integers(len(automaton.states), size=shape, dtype=np.uint8)


# --- Life-like rules ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "birth", "survival"),
    [
        ("B36/S23", {3, 6}, {2, 3}),
        ("Life-like automaton with rule B36/S23.", {3, 6}, {2, 3}),
        ("The rule is b36s23", {3, 6}, {2, 3}),
        ("Rule string: S23/B36", {3, 6}, {2, 3}),
        ("HighLife", {3, 6}, {2, 3}),
        ("Cells are dead or alive. The rule is B2/S.", {2}, set()),
        ("B0123/S01234", {0, 1, 2, 3}, {0, 1, 2, 3, 4}),
        ("Life without death", {3}, set(range(9))),
        ("B/S23", set(), {2, 3}),
    ],
)
def test_life_like_rules(text, birth, survival):
    automaton = read(text)
    world = random_world(automaton)
    count = neighbours(world, 1)
    expected = np.where(world == 1, np.isin(count, [*survival]), np.isin(count, [*birth]))
    assert np.array_equal(step(automaton, world), expected.astype(np.uint8))


@pytest.mark.parametrize(
    ("text", "words"),
    [("B9/S23", "B9/S23"), ("Rule 30. The grid is 40 by 1. A 50 by 1 grid", "50 by 1")],
)
def test_what_makes_no_sense_is_marked(text, words):
    result = parse(text)
    assert {result.quote(s) for s in result.spans if s.kind == PROBLEM} == {words}


def test_the_rule_of_life_is_the_known_automaton():
    assert read("B3/S23").name == "Game of Life"
    assert problems("Conway's Game of Life (B3/S23)") == []


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("B9/S23", "at most 8 neighbours"),
        ("Game of Life with rule B36/S23", "contradicts"),
        ("B3/S23. The rule is B36/S23.", "contradicts"),
        ("Cells are dead or alive. The rule is B2/S/C3.", "like B3/S23"),
        ("Cells are red, green or blue. B3/S23.", "has the states dead, alive"),
    ],
)
def test_life_like_nonsense(text, message):
    found = problems(text)
    assert len(found) == 1 and message in found[0]


def test_states_can_look_like_a_rule_string():
    assert read("States: a/b/s. A cells always become b.").state_names == ("a", "b", "s")


# --- Elementary rules -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Rule 110",
        "Elementary cellular automaton rule 110 on a row of 81 cells.",
        "Wolfram's rule 110",
        "Elementary automaton 110.",
        "A 1D cellular automaton following rule 110",
        "Cells are white or black. Rule 110.",
    ],
)
def test_elementary_rules(text):
    automaton = read(text)
    world = random_world(automaton)
    left, centre, right = (np.pad(world[0], 1)[i : i + 81].astype(int) for i in range(3))
    expected = (110 >> (4 * left + 2 * centre + right)) & 1
    assert np.array_equal(step(automaton, world)[0], expected)


@pytest.mark.parametrize("code", [0, 1, 255])
def test_every_code_has_a_name(code):
    assert read(f"Rule {code} on a row of 50 cells").name == f"Rule {code}"


def test_rule_256_does_not_exist():
    assert len(problems("Rule 256")) == 1 and "0 to 255" in problems("Rule 256")[0]


def test_numbered_rules_are_not_elementary_rules():
    automaton = read(
        "Cells are dead or alive.\n"
        "Rule 1: A live cell survives with 2 or 3 live neighbours, otherwise it dies.\n"
        "Rule 2: A dead cell with 3 live neighbours becomes alive."
    )
    assert automaton.neighborhood.type == "moore" and len(automaton.rules) == 2


# --- Cyclic automata ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "count", "threshold"),
    [
        ("Cyclic automaton with 5 states and threshold 3", 5, 3),
        ("A cyclic cellular automaton with three states and a threshold of 1.", 3, 1),
        ("12-state cyclic automaton. The threshold is one.", 12, 1),
        ("Cyclic automaton with 3 states: rock, paper, scissors. Threshold 3.", 3, 3),
        ("Cells are rock, paper or scissors. A cyclic automaton with threshold 3.", 3, 3),
        ("Cyclic automaton with 20 states", 20, 2),
        ("Cyclic automaton with 5 colours", 5, 2),
    ],
)
def test_cyclic(text, count, threshold):
    automaton = read(text)
    assert len(automaton.states) == count
    world = random_world(automaton)
    after = (world + 1) % count
    ready = [neighbours(world, s) >= threshold for s in range(count)]
    expected = np.where(np.choose(after, ready), after, world)
    assert np.array_equal(step(automaton, world), expected)
    assert len({s.color for s in automaton.states}) == len({s.symbol for s in automaton.states})
    assert len({s.color for s in automaton.states}) == count


def test_cyclic_threshold_is_a_reported_default():
    assert "No threshold given" in notices("Cyclic automaton with 5 states")
    assert "No threshold given" not in notices("Cyclic automaton with 5 states, threshold 2")


def test_renamed_states_are_reported():
    assert "white counts as 0 and black as 1" in notices("Cells are white or black. Rule 90.")
    assert "red counts as dead" in notices("Cells are red or blue. B36/S23.")
    assert "rock, paper, scissors, rock" in notices(
        "Cells are rock, paper or scissors. Cyclic automaton."
    )


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("A cyclic automaton.", "how many states"),
        ("Cyclic automaton with 1 states", "2 to 20 states"),
        ("Cyclic automaton with 50 states", "2 to 20 states"),
        ("Cyclic automaton with 5 states and threshold 9", '"threshold 9"'),
        ("Game of Life with threshold 3", "only cyclic automata"),
    ],
)
def test_cyclic_nonsense(text, message):
    found = problems(text)
    assert found and all(message in m for m in found)


# --- Majority -------------------------------------------------------------------------------

VOTE = "Cells are A or B. "


@pytest.mark.parametrize(
    "sentence",
    [
        "A cell takes the opinion held by the majority of its 8 neighbours.",
        "Each cell becomes the majority state of its neighbours, and on a tie it keeps its own.",
        "Every cell adopts the state of most of its neighbours. Ties change nothing.",
        "Each cell takes the most common state among its neighbours; in a tie it does not change.",
        "At each step, each cell takes the majority opinion.",
        "Each cell copies the majority.",
        "Majority rule.",
        "An A cell becomes B if most of its neighbours are B. A B cell becomes A if the majority "
        "of its neighbours are A.",
        "A becomes B if more than half of its 8 neighbours are B, and B becomes A if more than "
        "half of its neighbours are A.",
    ],
)
def test_majority(sentence):
    automaton = read(VOTE + sentence)
    world = random_world(automaton)
    b = neighbours(world, 1)
    expected = np.where(b > 4, 1, np.where(b < 4, 0, world))
    assert np.array_equal(step(automaton, world), expected)


def test_majority_of_three_states_is_more_than_half():
    automaton = read("Cells are red, green or blue. A cell takes the majority state.")
    world = random_world(automaton)
    expected = world.copy()
    for state in range(3):
        expected[neighbours(world, state) > 4] = state
    assert np.array_equal(step(automaton, world), expected)


def test_majority_of_four_neighbours():
    text = VOTE + "Each cell takes the state of the majority of its four neighbours."
    assert read(text).neighborhood.type == "von_neumann"
    assert "at least 3 of the 4 neighbours" in notices(text)


def test_a_tie_that_was_described_is_not_reported():
    text = VOTE + "A cell takes the majority state."
    assert "without one" in notices(text)
    assert "without one" not in notices(text + " On a tie it keeps its state.")


@pytest.mark.parametrize(
    "text",
    [
        "Cells are A, B or C. Each cell takes the most common state among its neighbours.",
        VOTE + "On a tie it keeps its own.",
        VOTE + "Each cell takes the majority state. On a 3 to 3 tie it keeps its own.",
        VOTE + "Each cell takes the majority state. On a tie it becomes A.",
    ],
)
def test_majority_not_understood(text):
    assert len(parse(text).errors) == 1


# --- The next state -------------------------------------------------------------------------

THREE = "Cells are red, green or blue. "


@pytest.mark.parametrize(
    "sentence",
    [
        "Each cell advances to the next state when at least 2 neighbours have that state.",
        "A cell becomes the next colour if two or more of its neighbours already have it.",
        "Every cell moves on to the next state in the cycle red, green, blue, red if it has at "
        "least 2 neighbours in that next state.",
        "Each cell goes to the next state in the order: red -> green -> blue when 2 or more "
        "neighbours are in the next state.",
    ],
)
def test_next_state(sentence):
    automaton = read(THREE + sentence)
    world = random_world(automaton)
    after = (world + 1) % 3
    enough = np.choose(after, [neighbours(world, s) >= 2 for s in range(3)])
    assert np.array_equal(step(automaton, world), np.where(enough, after, world))


def test_next_state_without_a_condition_or_in_another_order():
    automaton = read(THREE + "Each cell advances to the next state in the cycle blue, green, red.")
    assert {r.from_states[0]: r.to for r in automaton.rules} == {
        "blue": "green",
        "green": "red",
        "red": "blue",
    }


def test_the_assumed_order_is_reported():
    assert "red, green, blue, red" in notices(THREE + "Each cell advances to the next state.")


@pytest.mark.parametrize("cycle", ["red, green", "red, green, purple", "red, green, red, blue"])
def test_a_cycle_must_name_every_state_once(cycle):
    text = f"{THREE}Each cell advances to the next state in the cycle {cycle}."
    assert len(parse(text).errors) == 1


# --- Names ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "name"),
    [
        ("Call it Night Sky.", "Night Sky"),
        ('Name this automaton "Rule 30, dead or alive".', "Rule 30, dead or alive"),
        (
            "The automaton is called \u201cD\u0103nu\u021b\u2019s Life\u201d",
            "D\u0103nu\u021b\u2019s Life",
        ),
        ("Name: Vote 2", "Vote 2"),
    ],
)
def test_names(sentence, name):
    automaton = read(f"{sentence}\nB36/S23.")
    assert automaton.name == name and len(automaton.states) == 2


def test_two_names_are_an_error():
    assert "contradicts" in problems("Rule 30. Call it One. Call it Two.")[0]


def test_a_misspelt_shorthand_gets_a_suggestion():
    (message,) = problems("Cyclc automaton with 5 states")[:1]
    assert "Did you mean" in message
