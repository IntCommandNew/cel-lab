"""Sentences about the starting world."""

import time

import pytest

from cellab.engine import world_from_text, world_to_text
from cellab.nlp import PROBLEM, parse

LIFE = "Cells are dead or alive. A dead cell with 3 live neighbours becomes alive. "
FIRE = "Cells are empty, tree or fire. Fire always becomes empty. "


def start(text):
    result = parse(text)
    assert result.ok and not result.warnings, [str(i) for i in result.issues]
    world = result.automaton.initial_world
    return world and world.to_dict()


def errors(text):
    return [i.message for i in parse(text).errors]


def notices(text):
    return " ".join(i.message for i in parse(text).notices)


def random(seed=1, **shares):
    return {"kind": "random", "probabilities": shares, "seed": seed}


# --- Random starts --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sentence",
    [
        "Start with 20% alive cells at random.",
        "Start with 20 percent live cells.",
        "Twenty percent of the cells are alive at the start, chosen at random.",
        "Initially 20% of cells are alive.",
        "Initially, each cell is alive with probability 0.2.",
        "The initial world is random, with a density of 0.2 alive.",
        "One in five cells starts alive.",
        "Start with 80% dead cells.",
        "Start with 20% alive cells and 80% dead cells.",
        "The first generation has 20% live cells, the rest are dead.",
        "Start with 20% live cells. Everything else is dead.",
        "Fill the grid randomly with 20% live cells.",
        "Start with a 20% share of alive.",
    ],
)
def test_ways_to_say_a_share(sentence):
    assert start(LIFE + sentence) == random(alive=0.2)


@pytest.mark.parametrize(
    ("sentence", "shares"),
    [
        ("Start with 55% trees and 0.5% fire at random.", {"tree": 0.55, "fire": 0.005}),
        ("Start with half trees and a quarter fire.", {"tree": 0.5, "fire": 0.25}),
        ("Start with 1% fire and the rest trees.", {"fire": 0.01, "tree": 0.99}),
        ("Start with 20% empty cells and 70% trees.", {"tree": 0.7, "fire": 0.1}),
        ("Start with equal shares of trees and fire.", {"tree": 0.5, "fire": 0.5}),
        ("All cells start as trees.", {"tree": 1.0}),
        ("Start with an empty grid.", {}),
        ("Initially every cell is empty.", {}),
        ("Start with a random mix of trees and fire.", {"tree": 0.15, "fire": 0.15}),
        ("Start with trees at random.", {"tree": 0.3}),
        ("Start with an empty grid with trees at random.", {"tree": 0.3}),
        ("Start with 20% trees and empty cells at random.", {"tree": 0.2}),
        ("Start randomly.", {"tree": 0.15, "fire": 0.15}),
        ("Initially, each cell is empty, tree or fire at random.", {"tree": 0.15, "fire": 0.15}),
    ],
)
def test_shares_of_three_states(sentence, shares):
    assert start(FIRE + sentence) == random(**shares)


def test_what_was_not_said_is_reported():
    assert "using 30% alive" in notices(LIFE + "Start randomly.")
    assert "The other cells start dead" in notices(LIFE + "Start with 20% live cells.")
    assert "other cells start" not in notices(LIFE + "Start with 20% live and 80% dead cells.")


def test_seed():
    assert start(LIFE + "Start with 20% live cells, seed 7.") == random(7, alive=0.2)
    assert start(LIFE + "Start with 20% live cells. Use seed 7.") == random(7, alive=0.2)
    assert start("Voter model with seed 9.") == random(9, b=0.5)


def test_no_start_stays_unsaid():
    assert start(LIFE) is None
    assert start("Voter model") == random(b=0.5)


# --- One cell in the centre -----------------------------------------------------------------


@pytest.mark.parametrize(
    "sentence",
    [
        "Start with a single live cell in the centre.",
        "Initially there is one alive cell in the middle of the grid.",
        "Only the centre cell is alive at the start.",
        "Start with one live cell at the center; all other cells are dead.",
        "Start from a single live cell.",
    ],
)
def test_centre_cell(sentence):
    assert start(LIFE + sentence) == {"kind": "centre", "state": "alive"}


def test_the_start_can_follow_in_the_same_sentence():
    text = "Rule 110 on a row of 101 cells, starting from a single live cell in the middle."
    result = parse(text)
    assert result.automaton.grid.width == 101
    assert start(text) == {"kind": "centre", "state": "alive"}
    assert "placed in the centre" in notices(LIFE + "Start from a single live cell.")


# --- Drawn patterns -------------------------------------------------------------------------


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize(
    "rows",
    [
        [".#.", "..#", "###"],
        [". # .", ". . #", "# # #"],
        ["010", "001", "111"],
        ["DAD", "DDA", "AAA"],
    ],
)
def test_a_drawn_pattern(rows, newline):
    text = newline.join([LIFE, "Start with this pattern:", *rows, "The grid is 7 by 5."])
    automaton = parse(text).automaton
    assert (automaton.grid.width, automaton.grid.height) == (7, 5)
    world = world_from_text(automaton, automaton.initial_world.text)
    shown = world_to_text(automaton, world, sep="").split("\n")
    names = {s.symbol: "#" if s.name == "alive" else "." for s in automaton.states}
    drawn = ["".join(names[c] for c in row) for row in shown]
    assert drawn == [".......", "...#...", "....#..", "..###..", "......."]


def test_patterns_of_known_automata_and_on_one_line():
    glider = "B3/S23. Initial pattern:\n.#.\n..#\n###"
    assert start(glider) == {"kind": "text", "text": ".#.\n..#\n###"}
    assert start("Rule 90. Start with this pattern: #.#")["text"] == "101"
    three = FIRE + "Start with this pattern:\ntft\n.t."
    text = "\n".join(["tft", "ete"])
    assert start(three) == {"kind": "text", "text": text}


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ("#x#", "The pattern uses x, which is no cell type. Use . for dead, # for alive."),
        ("##\n#", "same number of cells"),
        ("#" * 50, "50 x 1 cells but the grid is only 40 x 30"),
    ],
)
def test_patterns_that_make_no_sense(rows, message):
    (error,) = errors(LIFE + "Start with this pattern:\n" + rows)
    assert message in error


# --- Not possible ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "message"),
    [
        ("Start with 12 live cells at random.", 'On a 40 x 30 grid write "1% alive cells"'),
        ("Start with one live cell at random.", "only start in the centre"),
        ("Start with 80% live and 40% dead cells.", "add up to 120%"),
        ("Start with 20% live cells. Start with 30% live cells.", "contradicts"),
        ("Start with 20% live cells. Start with a live cell in the centre.", "contradicts"),
        ("Start with one dead cell in the centre, the rest are alive.", "the default state"),
        ("Start with 20% purple cells.", '"purple"'),
        ("Start with live cells.", "Not understood"),
        ("Start with lots of live cells at random.", "Say how many cells"),
        ("Strat with 20% live cells at random.", 'Did you mean "Start with 20%'),
    ],
)
def test_nonsense(sentence, message):
    (error,) = errors(LIFE + sentence)
    assert message in error


def test_too_little_said_about_three_states():
    (error,) = errors(FIRE + "Start with 20% empty cells.")
    assert "Say what the rest are" in error


@pytest.mark.parametrize(
    ("sentence", "words", "message"),
    [
        ("Start with 20% trees and fire at random.", "fire", "fire has no share"),
        ("Start with 20% trees. Start with fire at random.", "fire", "fire has no share"),
        ("Start with fire at random. Start with 20% trees.", "fire", "fire has no share"),
        ("Start with 20% trees, equal shares.", "equal shares", "do not go with"),
        ("Start with an empty grid, equal shares.", "equal shares", "do not go with"),
    ],
)
def test_no_phrase_is_dropped(sentence, words, message):
    result = parse(FIRE + sentence)
    (error,) = result.errors
    assert message in error.message
    assert [result.quote(s) for s in result.spans if s.kind == PROBLEM] == [words]


def test_spans():
    text = LIFE + "Start with 20% live cells. Start with 30% live cells."
    result = parse(text)
    assert [result.quote(s) for s in result.spans if s.kind == PROBLEM] == ["30% live cells"]
    result = parse(LIFE + "Start with 12 live cells at random.")
    assert [result.quote(s) for s in result.spans if s.kind == PROBLEM] == ["12 live cells"]
    text = LIFE + "Start with this pattern:\n#.#"
    result = parse(text)
    assert [result.quote(s) for s in result.spans if s.kind == "start"] == ["#.#"]


def test_rules_are_not_taken_for_a_start():
    text = "Cells are tree or fire. A tree starts burning if at least 1 neighbour is burning."
    result = parse(text)
    assert result.ok and result.automaton.initial_world is None and len(result.automaton.rules) == 1


@pytest.mark.parametrize(
    "part", ["start with ", "20% live cells, ", "a live cell in the ", "dead or alive or ", "#.\n"]
)
def test_long_nonsense_is_read_quickly(part):
    began = time.perf_counter()
    parse(LIFE + "Start with this pattern:\n" + part * (4500 // len(part)))
    assert time.perf_counter() - began < 5
