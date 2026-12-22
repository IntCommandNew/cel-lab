import pytest

from cellab.nlp.conditions import ConditionReader, counts_allowed, negate
from cellab.nlp.words import state_words

STATES = ["dead", "alive", "dying"]
READER = ConditionReader(state_words(STATES), STATES, 8)


@pytest.mark.parametrize(
    ("quantity", "expected"),
    [
        ("exactly 3", {"eq": 3}),
        ("three", {"eq": 3}),
        ("only 1", {"eq": 1}),
        ("at least 2", {"ge": 2}),
        ("two or more", {"ge": 2}),
        ("no fewer than 2", {"ge": 2}),
        (">= 2", {"ge": 2}),
        ("at most 4", {"le": 4}),
        ("4 or fewer", {"le": 4}),
        ("no more than 4", {"le": 4}),
        ("more than three", {"gt": 3}),
        ("fewer than 2", {"lt": 2}),
        ("less than 2", {"lt": 2}),
        ("not 3", {"ne": 3}),
        ("2 or 3", {"in": [2, 3]}),
        ("either 2 or 3", {"in": [2, 3]}),
        ("exactly 2, 3, or 5", {"in": [2, 3, 5]}),
        ("not 2 or 3", {"not_in": [2, 3]}),
        ("between 2 and 4", {"between": [2, 4]}),
        ("2 to 4", {"between": [2, 4]}),
        ("no", {"eq": 0}),
        ("zero", {"eq": 0}),
        ("any", {"ge": 1}),
        ("a", {"ge": 1}),
    ],
)
def test_quantities(quantity, expected):
    condition = {"count": "alive", **expected}
    assert READER.read(f"it has {quantity} live neighbours") == condition
    assert READER.read(f"{quantity} neighbours are alive") == condition


@pytest.mark.parametrize(
    "text",
    [
        "exactly 3 of its neighbours are alive",
        "3 of its 8 neighbours are alive",
        "three of the surrounding cells are alive",
        "it is surrounded by exactly 3 live cells",
        "the number of its alive neighbours is exactly 3",
        "there are 3 alive neighbours",
        "3 neighbours alive",
    ],
)
def test_ways_to_say_three_live_neighbours(text):
    assert READER.read(text) == {"count": "alive", "eq": 3}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("all of its neighbours are dead", {"count": "dead", "eq": 8}),
        ("none of its neighbours are dead", {"count": "dead", "eq": 0}),
        ("2 alive or dying neighbours", {"count": ["alive", "dying"], "eq": 2}),
        ("2 neighbours are not dead", {"count": ["alive", "dying"], "eq": 2}),
        (
            "fewer than 2 or more than 3 alive neighbours",
            {"any": [{"count": "alive", "lt": 2}, {"count": "alive", "gt": 3}]},
        ),
        (
            "it has at least 2 alive neighbours and no dying neighbours",
            {"all": [{"count": "alive", "ge": 2}, {"count": "dying", "eq": 0}]},
        ),
        ("a number of alive neighbours other than 2 or 3", {"count": "alive", "not_in": [2, 3]}),
    ],
)
def test_other_conditions(text, expected):
    assert READER.read(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "it has about 3 alive neighbours",
        "it has 3 neighbours",
        "3 purple neighbours",
        "its neighbours are alive",
        "it has 1 alive neighbour and 2 dead neighbours or 3 dying neighbours",  # two meanings
        "the cell below it is alive",
        "probability 0.5",
        "",
    ],
)
def test_not_understood(text):
    assert READER.read(text) is None


@pytest.mark.parametrize("quantity", ["3", "at least 2", "2 or 3", "between 2 and 4", "not 1"])
def test_negate_is_the_complement(quantity):
    condition = READER.read(f"{quantity} alive neighbours")
    _, yes = counts_allowed(condition, 8)
    _, no = counts_allowed(negate(condition), 8)
    assert yes and no and not yes & no and yes | no == set(range(9))
    assert counts_allowed(negate(negate(condition)), 8) == ("alive", yes)
