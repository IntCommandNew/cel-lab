from dataclasses import replace

import numpy as np
import pytest

from cellab.analysis import AnalysisError, find_pattern, match_positions
from cellab.analysis.pattern import parse, variants
from cellab.engine import (
    WILDCARD,
    RunSettings,
    centre_cell,
    empty_world,
    parse_pattern,
    random_world,
    simulate,
    step,
    world_from_text,
    world_to_text,
)
from cellab.presets import load_preset

BLOCK = "##\n##"
BLINKER = "###"
GLIDER = ".#.\n..#\n###"


def brute_force_positions(grid, pattern, wrap):
    """Reference matcher: plain loops, wrap by modulo."""
    height, width = grid.shape
    h, w = pattern.shape
    if (h, w) == (height, width) or not wrap:
        tops, lefts = range(height - h + 1), range(width - w + 1)
    else:
        tops, lefts = range(height), range(width)
    found = set()
    for top in tops:
        for left in lefts:
            if all(
                pattern[i, j] == WILDCARD
                or grid[(top + i) % height, (left + j) % width] == pattern[i, j]
                for i in range(h)
                for j in range(w)
            ):
                found.add((top, left))
    return found


def test_glider_found_where_it_was_placed(life):
    run = simulate(life, world_from_text(life, GLIDER, top=2, left=3), 0)
    answer = find_pattern(run, GLIDER)
    assert answer.status == "confirmed" and answer.generation == 0
    assert (answer.value["top"], answer.value["left"]) == (2, 3)
    assert "row 3, column 4" in answer.text  # people count from 1


def step_twice(run):
    longer = simulate(run.automaton, run.stored[0], 2)
    return [longer.generation(g) for g in range(3)]


def test_search_continues_after_the_run_and_leaves_it_alone(life):
    run = simulate(life, world_from_text(life, BLINKER), 0)
    answer = find_pattern(run, "#\n#\n#")
    assert answer.generation == 1
    assert run.last_generation == 0 and list(run.stored) == [0]
    assert np.array_equal(answer.grid, step_twice(run)[1]), "it can be shown"
    assert find_pattern(run, BLINKER).grid is None, "in the run: not kept twice"
    whole = world_to_text(life, step_twice(run)[1])
    assert np.array_equal(find_pattern(run, whole).grid, answer.grid)


def test_a_match_can_cross_the_edge_of_a_wrapped_world(resized):
    life = resized("game-of-life", 8, 8)
    world = empty_world(life)
    world[np.ix_([0, 7], [0, 7])] = 1  # the four corners form one block across the edges
    answer = find_pattern(simulate(life, world, 0), BLOCK)
    assert answer.generation == 0
    assert (answer.value["top"], answer.value["left"]) == (7, 7)


def test_fixed_world_does_not_wrap_and_a_repeat_proves_never(resized):
    life = resized("game-of-life", 8, 8)
    life = replace(life, grid=replace(life.grid, boundary="fixed", fixed_state="dead"))
    world = empty_world(life)
    world[np.ix_([0, 7], [0, 7])] = 1  # four lonely corners: they die, then nothing changes
    answer = find_pattern(simulate(life, world, 0), BLOCK)
    assert (answer.status, answer.value) == ("confirmed", {"found": False})
    assert answer.text.startswith("No, never")


def test_wildcard_matches_any_state(life):
    run = simulate(life, world_from_text(life, BLINKER), 0)
    assert find_pattern(run, "#?#").generation == 0
    never = find_pattern(run, "#.#")
    assert never.status == "confirmed" and never.value == {"found": False}
    assert "every 2 generations" in never.text


def test_rotations_and_reflections(life):
    run = simulate(life, world_from_text(life, BLINKER), 0)
    assert find_pattern(run, "#\n#\n#").generation == 1
    turned = find_pattern(run, "#\n#\n#", transforms=True)
    assert turned.generation == 0
    assert turned.value["transform"] == "rotated 90 degrees anticlockwise"
    assert "(rotated 90 degrees anticlockwise)" in turned.text
    mirrored_glider = "\n".join(row[::-1] for row in GLIDER.splitlines())
    glider_run = simulate(life, world_from_text(life, GLIDER), 0)
    assert find_pattern(glider_run, mirrored_glider, limit=3).status == "not_found"
    assert find_pattern(glider_run, mirrored_glider, transforms=True).generation == 0


def test_variants_are_distinct():
    a = np.array([[1, 1], [1, 1]])
    assert len(variants(a, True)) == 1
    assert len(variants(np.array([[1, 1, 1]]), True)) == 2
    assert len(variants(np.array([[0, 1, 0], [0, 0, 1], [1, 1, 1]]), True)) == 8
    assert variants(a, False) == [("", a)]


def test_matches_are_counted(life):
    world = world_from_text(life, BLOCK, top=1, left=1)
    world[6:8, 6:8] = 1
    answer = find_pattern(simulate(life, world, 0), BLOCK)
    assert answer.value["matches"] == 2
    assert "2 matches in that generation" in answer.text


def test_whole_world_patterns(life):
    run = simulate(life, world_from_text(life, BLINKER), 0)
    start = world_to_text(life, run.generation(0))
    vertical = world_to_text(life, step(life, run.generation(0)))
    answer = find_pattern(run, vertical)
    assert answer.generation == 1 and answer.text.startswith("Yes, the whole world matches")
    assert find_pattern(run, start).generation == 0
    empty = world_to_text(life, empty_world(life))
    assert find_pattern(run, empty).text.startswith("No, never")


def test_not_found_within_the_limit(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 2)
    answer = find_pattern(run, BLOCK, limit=10)
    assert (answer.status, answer.limit) == ("not_found", 10)
    assert answer.text == "Not found in the first 10 generations."


@pytest.mark.parametrize("wrap", [True, False])
def test_match_positions_agree_with_brute_force(life, wrap):
    rng = np.random.default_rng(0)
    for _ in range(30):
        grid = rng.integers(0, 2, size=(7, 9)).astype(np.uint8)
        h, w = rng.integers(1, 5, size=2)
        pattern = rng.integers(-1, 2, size=(h, w)).astype(np.int16)
        got = {tuple(int(x) for x in p) for p in np.argwhere(match_positions(grid, pattern, wrap))}
        assert got == brute_force_positions(grid, pattern, wrap)


def test_first_generation_agrees_with_brute_force(life, resized):
    rule30 = resized("rule-30", 31, 1)
    cases = [
        (life, random_world(life, {"alive": 0.35}, seed=6), [BLOCK, BLINKER, "#?#\n.#.", GLIDER]),
        (rule30, centre_cell(rule30, rule30.state_names[1]), ["101", "11011", "1?11", "1111111"]),
    ]
    for automaton, world, patterns in cases:
        run = simulate(automaton, world, 5, RunSettings("every", 2))
        wrap = automaton.grid.boundary == "wrap"
        grids = [world]
        for _ in range(60):
            grids.append(step(automaton, grids[-1]))
        for text in patterns:
            pattern = parse_pattern(automaton, text, wildcard="?")
            expected = next(
                (g for g, grid in enumerate(grids) if brute_force_positions(grid, pattern, wrap)),
                None,
            )
            answer = find_pattern(run, text, limit=60)
            if expected is None:
                assert not (answer.value or {}).get("found"), text
            else:
                assert answer.generation == expected, text


def test_rule_30_row_text(resized):
    rule30 = resized("rule-30", 31, 1)
    run = simulate(rule30, centre_cell(rule30, rule30.state_names[1]), 0)
    answer = find_pattern(run, "1")
    assert answer.text == "Yes, first in generation 0, starting at column 16."


def test_random_rules_report_unsearched_generations(noisy):
    run = simulate(noisy, world_from_text(noisy, "#"), 20, RunSettings("final", seed=1))
    answer = find_pattern(run, "###\n###\n###", limit=20)  # smaller than the world: a scan
    assert answer.status == "not_found" and answer.observed
    assert "19 generations of the run were not stored" in answer.text
    whole = world_to_text(noisy, run.generation(20))
    found = find_pattern(run, whole)  # whole-world matches use the hashes of every generation
    assert found.status == "confirmed" and found.generation <= 20
    assert "with this seed" in found.text


def test_bad_patterns_are_refused(life):
    run = simulate(life, world_from_text(life, BLINKER), 0)
    with pytest.raises(AnalysisError, match="empty"):
        parse(run, "  \n ")
    with pytest.raises(AnalysisError, match=r"\? \(any state\)"):
        parse(run, "#x#")
    with pytest.raises(AnalysisError, match="not \\?"):
        parse(run, "??\n??")
    with pytest.raises(AnalysisError, match="13 x 1 cells but the world is only 12 x 10"):
        parse(run, "#" * 13)
    with pytest.raises(AnalysisError):
        find_pattern(run, BLOCK, limit=-1)


def test_parse_pattern_wildcard_is_optional(life):
    assert parse_pattern(life, "#?", wildcard="?").tolist() == [[1, WILDCARD]]
    assert parse_pattern(life, "#.").dtype == np.uint8


def wide_world():
    life = load_preset("game-of-life").automaton
    life = replace(life, grid=replace(life.grid, width=9, height=4))
    return simulate(life, world_from_text(life, "." * 9 + "\n..#####..\n" + "." * 9), 0)


def test_a_pattern_that_only_fits_when_turned_is_searched():
    run, tall = wide_world(), "\n".join("#" * 5)
    with pytest.raises(AnalysisError, match="1 x 5 cells but the world is only 9 x 4"):
        find_pattern(run, tall)
    assert find_pattern(run, tall, transforms=True).value["found"]
    with pytest.raises(AnalysisError, match="the world is only"):
        find_pattern(run, "\n".join("#" * 10), transforms=True)


def test_the_whole_world_is_found_in_a_generation_that_was_not_stored():
    """With random rules it cannot be computed again, but its hash was recorded."""
    noisy = load_preset("forest-fire-lightning").automaton
    noisy = replace(noisy, grid=replace(noisy.grid, width=8, height=6))
    world = random_world(noisy, {"tree": 0.5, "fire": 0.1}, seed=2)
    every = simulate(noisy, world, 9, RunSettings("all", seed=4))
    last = simulate(noisy, world, 9, RunSettings("final", seed=4))
    text = world_to_text(noisy, every.stored[4])
    first = next(g for g in range(10) if np.array_equal(every.stored[g], every.stored[4]))
    assert find_pattern(every, text).generation == first
    assert find_pattern(last, text).generation == first
