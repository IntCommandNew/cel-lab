"""Sentences that were once read as something else, without a warning, and lookalikes that were
right and stay that way."""

import pytest

from cellab.model.describe import describe_neighborhood, describe_rule
from cellab.nlp import in_english, parse

FIRE = "Cells are empty, tree or fire. "
SICK = "Cells are healthy, sick or immune. "
CELLS = "Cells are dead or alive. "
LIFE = "Game of Life. "
BURNS = "A tree cell becomes fire if it has at least 1 fire neighbour."
ILL = "A healthy cell becomes sick if it has at least 1 sick neighbour."
DIES = "An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours."
BORN = "A dead cell becomes alive if it has exactly 3 alive neighbours."
BORN_6 = "A dead cell becomes alive if it has exactly 6 alive neighbours."


def read(text):
    result = parse(text)
    assert result.ok, result.errors
    return result.automaton


def rules(text):
    return [describe_rule(rule) for rule in read(text).rules]


def error(text):
    result = parse(text)
    assert not result.ok, describe_neighborhood(result.automaton)
    return " ".join(issue.message for issue in result.errors)


# --- "and then" is about what the cell has become -------------------------------------------


@pytest.mark.parametrize(
    "words",
    [
        "becomes fire and then becomes empty.",
        "becomes fire and becomes empty.",
        "becomes fire, then empty.",
        "becomes fire and then it becomes empty.",
        "becomes fire and later becomes empty.",
        "becomes fire, and after that becomes empty.",
        "becomes fire. Then it becomes empty.",
        "becomes fire. It then becomes empty.",
        "becomes fire. Then the cell becomes empty.",
    ],
)
def test_then_is_about_what_the_cell_has_become(words):
    assert rules(f"{FIRE}A tree next to fire {words}") == [
        BURNS,
        "A fire cell always becomes empty.",
    ]


def test_then_with_other_verbs_chances_and_longer_chains():
    sick = f"{SICK}A healthy cell with a sick neighbour becomes sick"
    assert rules(f"{sick} and then recovers.") == [ILL, "A sick cell always becomes immune."]
    with_chance = "A sick cell becomes immune with probability 0.1."
    assert rules(f"{sick} and then recovers with probability 0.1.") == [ILL, with_chance]
    chain = "Cells are off, on or dying. An off cell with 2 on neighbours becomes on, then dying, "
    assert rules(f"{chain}then off.")[1:] == [
        "An on cell always becomes dying.",
        "A dying cell always becomes off.",
    ]


def test_what_stays_about_the_cell_as_it_was():
    empty = "A tree cell always becomes empty."
    assert rules(f"{FIRE}A tree next to fire becomes fire, otherwise it becomes empty.") == [
        BURNS,
        empty,
    ]
    assert rules(f"{FIRE}If a tree has a burning neighbour, then it becomes fire.") == [BURNS]
    assert rules(
        f"{FIRE}A tree becomes fire with probability 0.1 and becomes empty with probability 0.2."
    ) == [
        "A tree cell becomes fire with probability 0.1.",
        "A tree cell becomes empty with probability 0.222222.",  # 0.2 of the 0.9 left over
    ]
    assert rules(
        f"{CELLS}A live cell dies with more than 3 live neighbours. "
        "Then it also dies with fewer than 2 live neighbours."
    ) == [
        "An alive cell becomes dead if it has more than 3 alive neighbours.",
        "An alive cell becomes dead if it has fewer than 2 alive neighbours.",
    ]


def test_a_cell_can_not_become_what_it_is():
    text = f"{CELLS}A dead cell with 3 live neighbours is born and dies with 4 or more."
    dies = "An alive cell becomes dead if it has at least 4 alive neighbours."
    assert rules(text) == [BORN, dies]


def test_staying_and_saying_it_twice():
    ice = "Cells are empty, water or ice. Water with 2 ice neighbours becomes ice"
    frozen = ["A water cell becomes ice if it has exactly 2 ice neighbours."]
    assert rules(f"{ice} and stays ice.") == rules(f"{ice} and never changes.") == frozen
    assert rules(f"{FIRE}A tree next to fire burns and becomes fire.") == [BURNS]
    assert rules(
        f"{CELLS}A dead cell with 3 live neighbours becomes alive and survives with 2 or 3, "
        "otherwise it dies."
    ) == [BORN, DIES]


# --- a known automaton and what is different ------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Game of Life, but a dead cell with 6 live neighbours is born.",
        "Game of Life except that a dead cell with 6 live neighbours is born.",
        "Conway's Game of Life, where a dead cell with 6 live neighbours is also born.",
        "It is like the Game of Life, but a cell is also born with 6 live neighbours.",
    ],
)
def test_a_rule_after_but(text):
    assert rules(text) == [BORN_6, DIES, BORN]


@pytest.mark.parametrize(
    "text",
    [
        "Game of Life, but the grid is 50 by 50.",
        "Game of Life but with a 50 by 50 grid.",
        "Game of Life, except the grid is 50 by 50.",
    ],
)
def test_a_setting_after_but(text):
    automaton = read(text)
    assert (automaton.grid.width, automaton.grid.height) == (50, 50)
    assert rules(text) == [DIES, BORN]


def test_a_start_after_but():
    assert read("Game of Life, but start with a glider.").initial_world.kind == "text"


def test_but_between_two_rules_is_not_split():
    text = f"{FIRE}A tree becomes fire if a neighbour is fire, but a fire cell becomes empty."
    assert rules(text) == [BURNS, "A fire cell always becomes empty."]


def test_a_chance_next_to_a_survival_list():
    text = (
        f"{LIFE}A live cell survives with 2 or 3 live neighbours. "
        "A live cell with more than 3 live neighbours dies with probability 0.25."
    )
    some = "An alive cell becomes dead if it has more than 3 alive neighbours, with probability"
    fewer = "An alive cell becomes dead if it has fewer than 2 alive neighbours"
    alone = "An alive cell becomes dead if it has at most 1 alive neighbour."
    assert rules(text) == [f"{some} 0.25.", alone, BORN]
    both = f"{text} A live cell with fewer than 2 live neighbours dies with probability 0.5."
    assert rules(both) == [f"{some} 0.25.", f"{fewer}, with probability 0.5.", BORN]


# --- sizes and numbers ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "words,cells,radius",
    [
        ("Each cell looks at a 3 by 3 neighbourhood.", "moore", 1),
        ("Each cell looks at a 5 by 5 neighbourhood.", "moore", 2),
        ("Use a 5x5 Moore neighbourhood.", "moore", 2),
        ("The neighbourhood is 5 by 5.", "moore", 2),
        ("Each cell looks at the 5 x 5 square around it.", "moore", 2),
        ("Use a 5 by 5 von Neumann neighbourhood.", "von_neumann", 2),
        ("Each cell looks at 24 cells.", "moore", 2),
        ("Each cell has 4 neighbours.", "von_neumann", 1),
    ],
)
def test_the_size_of_the_neighbourhood_is_not_the_grid(words, cells, radius):
    automaton = read(f"{LIFE}The grid is 50 by 40. {words}")
    assert (automaton.grid.width, automaton.grid.height) == (50, 40)
    assert (automaton.neighborhood.type, automaton.neighborhood.radius) == (cells, radius)


@pytest.mark.parametrize("words", ["4 by 4", "5 by 3", "1 by 1"])
def test_a_neighbourhood_without_a_centre(words):
    assert "same odd number" in error(f"{LIFE}Each cell looks at a {words} neighbourhood.")


@pytest.mark.parametrize("words", ["The grid has 12 cells.", "The world has 80 cells."])
def test_a_number_of_cells_is_no_neighbourhood(words):
    assert "needs a width and a height" in error(LIFE + words)


def test_a_number_of_cells_in_one_row_is_its_width():
    assert read("Rule 90. The grid has 50 cells.").grid.width == 50


@pytest.mark.parametrize(
    "words",
    [
        "The grid is -20 by 30.",
        "The grid is 20 by -30.",
        "Start with -20% alive cells.",
        "Start with a glider at row -5, column 5.",
        "A dead cell with -3 live neighbours becomes alive.",
    ],
)
def test_a_minus_sign_is_not_skipped(words):
    assert "can not be negative" in error(LIFE + words)


def test_a_range_is_not_a_negative_number():
    between = ["A dead cell becomes alive if it has between 2 and 3 alive neighbours."]
    for words in ("2-3", "2 - 3"):
        assert rules(f"{CELLS}A dead cell with {words} live neighbours becomes alive.") == between


@pytest.mark.parametrize(
    "words",
    ["The grid is {} by 3.", "Rule {}.", "Start with {}% alive cells.", "The radius is {}."],
)
def test_a_number_with_thousands_of_digits(words):
    assert not parse(LIFE + words.format("9" * 5000)).ok


# --- names ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words,cells,radius,width",
    [
        ("Call it Blinky, use the von Neumann neighbourhood.", "von_neumann", 1, 40),
        ("Call it Blinky, radius 2.", "moore", 2, 40),
        ("Call it Blinky, a torus.", "moore", 1, 40),
        ("Call it Blinky, B3/S23.", "moore", 1, 40),
        ("Call it Blinky and make the grid 50 by 50.", "moore", 1, 50),
    ],
)
def test_a_name_does_not_swallow_settings(words, cells, radius, width):
    automaton = read(LIFE + words)
    assert automaton.name == "Blinky" and automaton.grid.width == width
    assert (automaton.neighborhood.type, automaton.neighborhood.radius) == (cells, radius)


@pytest.mark.parametrize(
    "name",
    ["Fire, Water and Ice", "Salt and Pepper", "Game of Life, but faster", "Mine (3, threshold 2)"],
)
def test_names_that_stay_whole(name):
    assert read(f"{LIFE}Call it {name}.").name == name


def test_a_name_that_needs_quotes_survives_the_round_trip():
    automaton = read(f'{LIFE}Call it "Blinky, radius 2".')
    assert automaton.name == "Blinky, radius 2"
    assert read(in_english(automaton).text).name == automaton.name
