import time

import pytest

from cellab.model import validate
from cellab.nlp.assemble import build_definition
from cellab.nlp.normalize import sentences
from cellab.nlp.world import KNOWN, read_world
from cellab.presets import preset_ids

LIFE = "Cells are dead or alive."


def read(text):
    return read_world(text, sentences(text))


def build(text):
    world = read(text)
    assert world.issues == [] and world.rest == [], (world.issues, [s.text for s in world.rest])
    definition, issues = build_definition(world, [])
    assert definition is not None, issues
    return definition


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("Cells can be dead or alive.", ["dead", "alive"]),
        ("A cell is either empty or crystal.", ["empty", "crystal"]),
        ("Each cell holds opinion A or B.", ["a", "b"]),
        ("There are three cell types: off, firing and dying.", ["off", "firing", "dying"]),
        ("There are four states: zero, one, two and three.", ["zero", "one", "two", "three"]),
        ("Two kinds of cells: dead and alive", ["dead", "alive"]),
        ("States: off, on fire, burnt out", ["off", "on fire", "burnt out"]),
        ("The states are 0, 1, and 2.", ["0", "1", "2"]),
        ("Cells are black or white or grey.", ["black", "white", "grey"]),
        ("A cell is a tree or a house", ["tree", "house"]),
        ("Cells are on or off and the edges wrap", ["on", "off"]),
        ("Each one is A or B, on a 60 x 45 grid.", ["a", "b"]),
        ("A row of 81 cells, each dead or alive", ["dead", "alive"]),
        ("A torus of healthy, sick and immune cells", ["healthy", "sick", "immune"]),
    ],
)
def test_states(text, names):
    world = read(text)
    assert world.states == names and world.rest == [] and world.issues == []


@pytest.mark.parametrize(
    "text",
    [
        "Infected cells recover after one generation, and recovered cells stay recovered.",
        "Each cell has one or two neighbours.",
        "A cell is alive when the left and right cells are dead or alive-alive.",
        "Each cell sees the cells above, below, left and right of it.",
        "The cells are dead.",
    ],
)
def test_not_a_list_of_states(text):
    assert read(text).states is None


@pytest.mark.parametrize(
    ("text", "width", "height"),
    [
        ("The grid is 60 by 45.", 60, 45),
        ("A 60x45 grid", 60, 45),
        ("a 60 \u00d7 45 world", 60, 45),
        ("A sixty by forty-five grid", 60, 45),
        ("The grid is 60 cells wide and 45 cells high", 60, 45),
        ("The grid has 45 rows and 60 columns", 60, 45),
        ("Width 60, height 45", 60, 45),
        ("A one-dimensional automaton on a single row of 81 cells", 81, 1),
    ],
)
def test_size(text, width, height):
    grid = build(f"{LIFE} {text}")["grid"]
    assert (grid["width"], grid["height"]) == (width, height)


@pytest.mark.parametrize(
    ("text", "boundary"),
    [
        ("The edges wrap around.", "wrap"),
        ("It is a torus.", "wrap"),
        ("Cells outside the grid are alive.", {"fixed": "alive"}),
        ("Everything beyond the border counts as live.", {"fixed": "alive"}),
        ("Beyond the edges everything is always dead.", {"fixed": "dead"}),
        ("A grid with living cells outside its edges.", {"fixed": "alive"}),
        ("The grid does not wrap: everything outside it is alive.", {"fixed": "alive"}),
        ("The grid does not wrap.", {"fixed": "dead"}),
    ],
)
def test_edges(text, boundary):
    assert build(f"{LIFE} {text}")["grid"]["boundary"] == boundary


@pytest.mark.parametrize(
    ("text", "kind", "radius"),
    [
        ("Neighbours are the eight surrounding cells.", "moore", 1),
        ("Each cell looks at the 8 cells around it.", "moore", 1),
        ("Use the Moore neighbourhood.", "moore", 1),
        ("A Moore neighbourhood of radius 2", "moore", 2),
        ("Neighbours are the 24 surrounding cells within distance 2.", "moore", 2),
        ("Only the four orthogonal neighbours count.", "von_neumann", 1),
        ("von Neumann neighborhood", "von_neumann", 1),
        ("Neighbours are the 4 cells above, below, left and right.", "von_neumann", 1),
        ("Each cell sees the cells above, below, left and right of it.", "von_neumann", 1),
        ("Neighbours are the 12 cells above, below, left and right.", "von_neumann", 2),
        ("Each cell looks at its left and right neighbours.", "elementary", 1),
    ],
)
def test_neighbourhood(text, kind, radius):
    assert build(f"{LIFE} {text}")["neighborhood"] == {"type": kind, "radius": radius}


def test_every_known_automaton_has_a_name():
    assert set(KNOWN.values()) <= set(preset_ids())


@pytest.mark.parametrize(
    ("name", "preset_name"),
    [
        ("Conway's Game of Life.", "Game of Life"),
        ("Brian\u2019s Brain", "Brian's Brain"),
        ("Wolfram's rule 30", "Rule 30"),
        ("The cyclic automaton with 4 states", "Cyclic (4 states)"),
    ],
)
def test_known_automata(name, preset_name):
    definition = build(name)
    assert definition["name"] == preset_name and definition["rules"]


def test_a_known_automaton_with_changes():
    definition = build("Game of Life on a 100 by 80 grid with living cells outside the edges.")
    assert definition["grid"] == {"width": 100, "height": 80, "boundary": {"fixed": "alive"}}
    assert len(definition["rules"]) == 2


def test_a_known_automaton_with_other_states():
    definition, issues = build_definition(read("Game of Life. Cells are red or blue."), [])
    assert definition is None and "has the states dead, alive" in issues[0].message


def test_own_rules_replace_the_known_ones():
    rules = [{"from": "dead", "to": "alive"}]
    definition, issues = build_definition(read("Game of Life"), rules)
    assert definition["rules"] == rules
    assert any("replace" in i.message for i in issues)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("The grid is 40 by 30. The grid is 50 by 50.", '"50 by 50" contradicts "40 by 30"'),
        ("Cells are on or off.", "contradicts"),
        ("Three states: dead and alive.", "says three but names 2"),
        ("The edges wrap. The edges do not wrap.", "contradicts"),
        ("The edges wrap. Cells outside the grid are dead.", "has no outside"),
        ("Moore neighbourhood. Von Neumann neighbourhood.", "contradicts"),
        ("The 8 surrounding cells within distance 2", "contradicts"),
        ("Neighbours are the 7 surrounding cells.", "No neighbourhood has 7 cells"),
        ("Neighbours are the 5 orthogonal cells.", "4 orthogonal neighbours, not 5"),
    ],
)
def test_nonsense_is_an_error(text, message):
    issues = read(f"{LIFE} {text}").issues
    assert [i.level for i in issues] == ["error"] and message in issues[0].message


def test_repeating_a_fact_is_fine():
    assert (
        read(f"{LIFE} Cells are alive or dead. A 40 x 30 grid. The grid is 40 by 30.").issues == []
    )


@pytest.mark.parametrize(
    "text",
    [
        "The grid is not 40 by 30.",
        "The grid is 40 by 30 and very pretty.",
        "The grid is about 40.",
        "Only adjacent cells count as neighbours.",
        "Cells outside the grid are purple.",
        "A dead cell becomes alive if exactly 3 of its 8 neighbours are alive.",
        "The world.",
    ],
)
def test_a_sentence_with_words_left_over_is_not_read(text):
    world = read(f"{LIFE} {text}")
    assert [s.text for s in world.rest] == [text.lower()[:-1]]
    assert world.width is None and world.neighbourhood is None and world.outside is None


def test_every_default_is_reported_as_info():
    definition, issues = build_definition(read(LIFE), [])
    assert {i.level for i in issues} == {"info"}
    text = " ".join(i.message for i in issues)
    for part in ("40 x 30", "wrap around", "Moore", "Cells are dead unless"):
        assert part in text
    result = validate(definition)
    assert result.ok and [i.level for i in result.issues] == ["warning"]  # there are no rules


def test_what_was_said_is_not_reported_as_a_default():
    text = f"{LIFE} A 40 by 30 torus with the Moore neighbourhood."
    _, issues = build_definition(read(text), [])
    assert [i.message for i in issues] == ["Cells are dead unless something else is said."]


@pytest.mark.parametrize(
    ("states", "default"),
    [("alive or dead", "dead"), ("tree, empty or fire", "empty"), ("red or blue", "red")],
)
def test_the_background_state(states, default):
    definition = build(f"Cells are {states}.")
    assert definition["default_state"] == definition["states"][0]["name"] == default


def test_without_states_there_is_no_definition():
    definition, issues = build_definition(read("The grid is 40 by 30."), [])
    assert definition is None and issues[0].level == "error"


def test_spans_quote_the_text():
    text = "Cells are DEAD or alive.  The grid is 60\u00d745, edges wrap."
    spans = {s.kind: text[s.start : s.end] for s in read(text).spans}
    assert spans == {"states": "Cells are DEAD or alive", "size": "60\u00d745", "edges": "wrap"}


def test_long_text_is_read_quickly():
    text = "cells are " + "a, " * 2000 + "b. " + "The grid " * 2000 + "is 40 by 30."
    start = time.perf_counter()
    read(text)
    assert time.perf_counter() - start < 5
