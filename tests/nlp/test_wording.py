"""Freer wording than the guide's: whole descriptions written without looking at what the parser
reads, each with a plain description of the same automaton, and lookalikes that stay refused."""

import json
from pathlib import Path

import pytest
from test_corpus import behaviour

from cellab.model import to_english
from cellab.nlp import parse

LIFE = (
    "Cells are dead or alive. A live cell survives with 2 or 3 live neighbours, otherwise it dies. "
    "A dead cell becomes alive if it has exactly 3 alive neighbours. "
)
BRAIN = (
    "Cells are off, firing or dying. Firing cells always become dying. Dying cells always become "
    "off. An off cell becomes firing if it has exactly 2 firing neighbours. "
)
FIRE = (
    "Cells are empty, tree or fire. Fire cells always become empty. "
    "A tree cell becomes fire if it has at least 1 fire neighbour. "
)
SIR = (
    "Cells are susceptible, infected or recovered. Infected cells always become recovered. "
    "A susceptible cell becomes infected if it has at least 2 infected neighbours. "
)
WIKIPEDIA = (
    "The world is a 40x40 grid of square cells, each of which is alive or dead. Any live cell with "
    "fewer than two live neighbours dies, as if by underpopulation. Any live cell with two or "
    "three live neighbours lives on to the next generation. Any live cell with more than three "
    "live neighbours dies, as if by overpopulation. Any dead cell with exactly three live "
    "neighbours becomes a live cell, as if by reproduction."
)

SAME = [  # (as people write it, the plain way)
    (
        "I want a 20 by 20 board. Each cell can be dead or alive. A living cell survives when it "
        "has two or three living neighbours, otherwise it dies. A dead cell comes to life if it "
        "has exactly three living neighbours.",
        LIFE + "The grid is 20 x 20.",
    ),
    (
        "World 30x30, cells: alive, dead. alive -> dead if fewer than 2 or more than 3 alive "
        "neighbours. dead -> alive if exactly 3 alive neighbours.",
        LIFE + "The grid is 30 x 30.",
    ),
    (WIKIPEDIA, LIFE + "The grid is 40 x 40."),
    (
        "Name: My Life\nGrid: 25 x 25\nStates: dead, alive\nNeighborhood: Moore\nBoundary: periodic"
        "\nRules:\n- alive with 2 or 3 alive neighbors stays alive\n- dead with 3 alive neighbors "
        "becomes alive\n- otherwise dead",
        LIFE + "The grid is 25 x 25.",
    ),
    (
        "Conway's Game of Life on a 64x64 grid with 30% of the cells alive",
        LIFE + "The grid is 64 x 64. Start with 30% alive cells at random.",
    ),
    (
        "Create a 50x50 world with three cell types: OFF, FIRING and DYING. A firing cell becomes "
        "dying. A dying cell becomes off. An off cell becomes firing if exactly two neighbours are "
        "firing.",
        BRAIN + "The grid is 50 x 50.",
    ),
    (
        "States: OFF, FIRING, DYING. FIRING -> DYING, DYING -> OFF, OFF -> FIRING if exactly 2 "
        "FIRING neighbours. Grid 40x40.",
        BRAIN + "The grid is 40 x 40.",
    ),
    (
        "The forest is 50 cells wide and 50 cells tall. Cells are empty, tree or fire. A burning "
        "tree becomes empty. A tree catches fire if at least one neighbour is on fire.",
        FIRE + "The grid is 50 x 50.",
    ),
    (
        "Cells are empty, tree or burning. A tree starts burning if at least one of its neighbours "
        "is burning. A burning cell becomes empty.",
        FIRE.replace("fire", "burning").replace("Fire", "Burning"),
    ),
    (
        "Model an epidemic on a 40x40 grid. People are susceptible, infected or recovered. A "
        "susceptible person becomes infected if at least 2 neighbours are infected. An infected "
        "person recovers after one step. Recovered people stay recovered.",
        SIR + "The grid is 40 x 40.",
    ),
    (
        "Two parties, A and B, on a 30x30 grid. Each cell takes the state of the majority of its "
        "neighbours. In case of a tie it stays the same.",
        "Cells are a or b. The grid is 30 x 30. An a cell becomes b if it has at least 5 b "
        "neighbours. A b cell becomes a if it has at least 5 a neighbours.",
    ),
    (
        "A 41x41 grid of empty and crystal cells. An empty cell turns into crystal if exactly one "
        "of its neighbours is crystal. Crystals never change. Start with a single crystal in the "
        "middle.",
        "Cells are empty or crystal. The grid is 41 x 41. An empty cell becomes crystal if it has "
        "exactly 1 crystal neighbour. Start with one crystal cell in the centre.",
    ),
    (
        "One-dimensional world of 101 cells following Rule 30, starting with a single 1 in the "
        "center.",
        "Rule 30. The grid is 101 wide. Start with one alive cell in the centre.",
    ),
    ("Rule 110 with 200 cells.", "Rule 110. The grid is 200 wide."),
    (
        "A one-dimensional automaton that follows rule 90, 81 cells wide.",
        "Rule 90. The grid is 81 wide.",
    ),
    (
        "Rock, paper and scissors live on a 50x50 grid. Rock becomes paper if it has at least 3 "
        "paper neighbours. Paper becomes rock if there is no paper around it.",
        "Cells are rock, paper or scissors. The grid is 50 x 50. A rock cell becomes paper if it "
        "has at least 3 paper neighbours. A paper cell becomes rock if it has no paper neighbours.",
    ),
    (
        "20x20 grid, cells are plant, water or soil. Soil becomes plant if it has at least 1 water "
        "neighbour and at least 2 plant neighbours. A plant without water neighbours becomes soil.",
        "Cells are plant, water or soil. The grid is 20 x 20. A soil cell becomes plant if it has "
        "at least 1 water neighbour and at least 2 plant neighbours. A plant cell becomes soil if "
        "it has no water neighbours.",
    ),
    (
        "Create a grid of 40 by 40 cells. Cells are dead or alive. A dead cell becomes alive if it "
        "has 3 alive neighbours. A live cell dies if it has less than 2 or more than 3 alive "
        "neighbours.",
        LIFE + "The grid is 40 x 40.",
    ),
]


def settings(automaton):
    start = automaton.initial_world
    return set(automaton.state_names), automaton.default_state, automaton.grid, start


@pytest.mark.parametrize(("free", "plain"), SAME, ids=range(len(SAME)))
def test_free_wording_means_the_same_as_plain_wording(free, plain):
    a, b = parse(free), parse(plain)
    assert a.ok and b.ok, (a.errors, b.errors)
    assert settings(a.automaton) == settings(b.automaton)
    assert behaviour(a.automaton) == behaviour(b.automaton)


def test_the_states_of_a_known_automaton_in_other_words():
    text = "Simulate a forest fire on a 50x50 grid. There are empty cells, trees and fires. "
    automaton = parse(text + "Fire turns into empty.").automaton
    assert automaton.state_names == ("empty", "tree", "fire") and automaton.grid.width == 50


# Descriptions written before the wording in them was supported; each reading was checked by hand.
READINGS = json.loads(Path(__file__).with_name("readings.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("known", READINGS, ids=range(len(READINGS)))
def test_readings_checked_by_hand(known):
    result = parse(known["text"])
    assert result.ok, result.errors
    assert to_english(result.automaton).split("\n") == known["read"]


STATES = [
    "Cells: dead, alive.",
    "There are dead cells and alive cells.",
    "Every cell has two possible states, dead or alive.",
    "The cells have 2 colours: dead, alive.",
    "Dead and alive are the states.",
    "Each cell can be in one of two states: dead or alive.",
    "The world is a 20x20 grid of cells that are dead or alive.",
    "A 20x20 grid with dead and alive cells.",
    "A 20x20 world with dead cells and alive cells, and the edges wrap around.",
    "20x20 grid, dead and alive cells",
]


@pytest.mark.parametrize("text", STATES)
def test_ways_to_list_the_cell_types(text):
    result = parse(text)
    assert result.ok and set(result.automaton.state_names) == {"dead", "alive"}


GRIDS = [
    "I want a 20 by 20 board.",
    "I would like to simulate a 20x20 world.",
    "Please create a 20x20 grid.",
    "Simulate this on a 20x20 grid.",
    "It is played on a 20x20 board.",
    "Make a grid of 20 by 20 square cells.",
]


@pytest.mark.parametrize("text", GRIDS)
def test_ways_to_ask_for_a_grid(text):
    grid = parse("Cells are dead or alive. " + text).automaton.grid
    assert (grid.width, grid.height) == (20, 20)


TREES = "Cells are empty, tree or fire. "
RULES = [
    ("Fire -> empty", "Fire always becomes empty."),
    ("Fire\u2192empty, tree\u2192fire", "Fire always becomes empty. Trees always become fire."),
    ("Trees on fire become empty.", "Fire always becomes empty."),
    (
        "A tree burns if a neighbour is burning.",
        "A tree becomes fire if it has any fire neighbour.",
    ),
    ("Trees next to fire become fire.", "A tree becomes fire if it has any fire neighbour."),
    ("A tree becomes fire if there is fire around it.", "Trees with a fire neighbour become fire."),
    (
        "A tree becomes fire if one or more of its neighbours is a fire.",
        "A tree becomes fire if it has any fire neighbour.",
    ),
    (
        "Trees grow on empty cells with probability 1%.",
        "An empty cell becomes tree with probability 0.01.",
    ),
    (
        "If a cell is a tree and has 2 fire neighbours, it becomes fire.",
        "A tree becomes fire if it has exactly 2 fire neighbours.",
    ),
    ("If a cell is on fire, it becomes empty.", "Fire always becomes empty."),
    (
        "A tree becomes empty without any tree neighbours.",
        "A tree becomes empty if it has no tree neighbours.",
    ),
    (
        "A tree with 3 tree neighbours stays a tree. Fire stays fire. Everything else becomes "
        "empty.",
        "A tree stays a tree if it has exactly 3 tree neighbours, otherwise it becomes empty.",
    ),
    (
        "A tree with 3 tree neighbours stays a tree, otherwise empty.",
        "A tree stays a tree if it has exactly 3 tree neighbours, otherwise it becomes empty.",
    ),
    ("Fire becomes empty. Empty cells never change.", "Fire always becomes empty."),
]


@pytest.mark.parametrize(("free", "plain"), RULES)
def test_ways_to_say_a_rule(free, plain):
    a, b = parse(TREES + free), parse(TREES + plain)
    assert a.ok and b.ok, (a.errors, b.errors)
    assert behaviour(a.automaton) == behaviour(b.automaton)


REFUSED = [
    "Rule 110 with 200 alive cells.",
    "Create a forest. Cells are dead or alive.",
    "Cells are dead or alive. Make something nice.",
    "Cells are dead or alive. The grid is 40 wide and square.",
    "Cells are dead or alive. A dead cell surrounded by dead and alive cells becomes alive.",
    "Cells are dead or alive. A dead cell becomes alive, as if by magic.",
    "Cells are dead or alive. A dead cell -> alive -> dead.",
    "A grid with dead and alive cells around each other.",
    "The world is a grid with torus and wrap.",
    "A grid with rows and columns.",
    "There are 5 trees and 3 rocks.",
    TREES + "A tree without neighbours becomes fire.",
    TREES + "A tree without a doubt becomes fire.",
    TREES + "Trees surrounded by fire become fire.",
    TREES + "Trees grow near empty cells.",
    TREES + "If a tree, it becomes fire.",
    TREES + "A tree burns down.",
    TREES + "A tree becomes fire if any of its 8 orthogonal neighbours is fire.",
]


def test_a_type_that_always_stays_is_not_one_of_the_others():
    text = TREES + "Trees with 3 tree neighbours stay trees. Fire stays fire. "
    (rule,) = parse(text + "All other cells become empty.").automaton.rules
    assert rule.from_states == ("tree",)


def test_names_in_the_plural_and_with_called():
    automaton = parse("There are 2 states called zombies and humans. A zombie dies.").automaton
    assert automaton is None  # there is no cell type "dead"
    text = "There are 2 states called zombies and humans. A human becomes a zombie."
    assert parse(text).automaton.state_names == ("zombies", "humans")


@pytest.mark.parametrize("text", REFUSED)
def test_lookalikes_are_not_guessed(text):
    assert parse(text).errors


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("Cells might possibly be red or blue ones.", 'If "Cells might possibly be red or blue'),
        ("Cells are dead or alive. The grid is infinite.", "The grid needs a size"),
        ("Cells are dead or alive. Run it for 100 generations.", "next to the Run button"),
        (
            "Cells are on or off. Off cells become on if 3 of their orthogonal neighbours are on.",
            "Only the 4 orthogonal neighbours count",
        ),
    ],
)
def test_messages(text, says):
    assert any(says in issue.message for issue in parse(text).errors)
