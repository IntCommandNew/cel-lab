"""The named patterns do what they are known for, and are found again in a drawing."""

import numpy as np
import pytest

from cellab.engine import simulate, world_from_text
from cellab.model.patterns import CELL, PATTERNS, Piece, centred, pieces_in
from cellab.nlp import parse


def run(name, generations, row=20, column=20, grid="60 x 60"):
    text = f"B3/S23. The grid is {grid}. Start with one {name} at row {row}, column {column}."
    result = parse(text)
    assert result.ok, result.errors
    a = result.automaton
    return simulate(a, world_from_text(a, a.initial_world.text), generations)


def cells(name, state="alive", top=0, left=0):
    return dict.fromkeys(Piece(name, state, top, left).cells(), state)


@pytest.mark.parametrize(
    ("name", "period", "down", "right"),
    [
        ("block", 1, 0, 0),
        ("blinker", 2, 0, 0),
        ("toad", 2, 0, 0),
        ("beacon", 2, 0, 0),
        ("glider", 4, 1, 1),
        ("lightweight spaceship", 4, 0, -2),
    ],
)
def test_patterns_repeat_and_move(name, period, down, right):
    seen = run(name, period).stored
    first = seen[0]
    assert first.sum() == len(PATTERNS[name].cells)
    moved = np.roll(first, (down, right), axis=(0, 1))
    assert np.array_equal(seen[period], moved)
    assert not any(np.array_equal(seen[n], first) for n in range(1, period))


def test_the_r_pentomino_grows_for_a_long_time():
    # it settles after 1103 generations, with 116 cells: true for this drawing, but slow to test
    seen = run("R-pentomino", 300, 60, 60, "120 x 120")
    assert len(set(seen.hashes)) == 301
    assert max(p[1] for p in seen.populations) > 100


def test_the_gun_fires_a_glider_every_30_generations():
    alive = [int(p[1]) for p in run("Gosper glider gun", 150, 5, 5, "120 x 90").populations]
    assert all(alive[n + 30] == alive[n] + 5 for n in range(121))


@pytest.mark.parametrize("name", [*PATTERNS, CELL])
def test_a_pattern_is_found_where_it_was_placed(name):
    placed = cells(name, top=3, left=7)
    assert pieces_in(dict(sorted(placed.items()))) == [Piece(name, "alive", 3, 7)]


def test_patterns_next_to_each_other_are_told_apart():
    both = cells("block", "tree") | cells("glider", "fire", 0, 2)
    assert pieces_in(dict(sorted(both.items()))) == [
        Piece("block", "tree", 0, 0),
        Piece("glider", "fire", 0, 2),
    ]


def test_other_drawings_are_no_list_of_patterns():
    assert pieces_in({(0, 0): "alive", (0, 2): "alive", (4, 4): "alive"}) is None
    many = {}
    for n in range(7):
        many |= cells("block", top=5 * n)
    assert pieces_in(many) is None
    assert pieces_in({}) == []


@pytest.mark.parametrize("size", [5, 6, 30, 41])
@pytest.mark.parametrize("length", [1, 2, 3, 4, 5])
def test_the_centre_is_where_the_engine_puts_a_smaller_world(size, length):
    a = parse(f"B3/S23. The grid is {size} x {size}.").automaton
    world = world_from_text(a, "\n".join([a.states[1].symbol * length] * length))
    assert np.argwhere(world).min() == centred(size, length)
