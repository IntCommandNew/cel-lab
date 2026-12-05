import numpy as np
import pytest

import cellab.analysis.cycles as cycles_module
from cellab.analysis import (
    AnalysisError,
    Answer,
    Cycle,
    cycle_answer,
    find_cycle,
    grid_at,
    stable_answer,
    walk,
)
from cellab.engine import (
    RunSettings,
    SimulationError,
    centre_cell,
    empty_world,
    random_world,
    simulate,
    step,
    world_from_text,
)

BLOCK = "##\n##"
BLINKER = "###"
GLIDER = ".#.\n..#\n###"


def brute_force_cycle(automaton, world, limit):
    """Reference: compare grid bytes directly (as experiments/make_dataset.py does)."""
    seen = {}
    grid = world
    for g in range(limit + 1):
        key = grid.tobytes()
        if key in seen:
            return Cycle(seen[key], g - seen[key])
        seen[key] = g
        grid = step(automaton, grid)
    return None


def test_block_is_stable_from_the_start(life):
    run = simulate(life, world_from_text(life, BLOCK), 5)
    answer = stable_answer(run)
    assert (answer.status, answer.value, answer.generation) == ("confirmed", True, 0)
    assert cycle_answer(run).value == {"start": 0, "period": 1}


def test_blinker_cycles_with_period_two_and_is_never_stable(life):
    run = simulate(life, world_from_text(life, BLINKER), 5)
    assert find_cycle(run) == Cycle(0, 2)
    answer = stable_answer(run)
    assert (answer.status, answer.value, answer.generation) == ("confirmed", False, 0)
    assert "every 2 generations" in answer.text


def test_lonely_cell_dies_and_the_empty_world_is_stable(life):
    run = simulate(life, world_from_text(life, "#"), 0)
    answer = stable_answer(run)
    assert (answer.status, answer.generation) == ("confirmed", 1)


def test_glider_on_a_wrapped_8x8_world_returns_after_32_generations(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 10)
    answer = cycle_answer(run)
    assert answer.value == {"start": 0, "period": 32}
    assert answer.limit == 10_000


def test_search_uses_a_private_continuation_and_leaves_the_run_alone(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 3)
    hashes, stored, current = list(run.hashes), dict(run.stored), run.current
    assert find_cycle(run) == Cycle(0, 32)
    assert run.hashes == hashes and run.stored.keys() == stored.keys()
    assert run.current is current and run.last_generation == 3


@pytest.mark.parametrize(
    "history", [RunSettings("all"), RunSettings("every", 7), RunSettings("final")]
)
def test_answers_do_not_depend_on_the_history_mode(life, history):
    world = random_world(life, {"alive": 0.4}, seed=3)
    expected = brute_force_cycle(life, world, 2000)
    assert expected is not None
    run = simulate(life, world, 40, history)
    assert find_cycle(run, 2000) == expected


@pytest.mark.parametrize(
    ("preset", "width", "height", "world"),
    [
        ("rule-30", 9, 1, "centre"),
        ("rule-30", 12, 1, "centre"),
        ("brians-brain", 9, 9, "random"),
        ("forest-fire", 10, 10, "random"),
    ],
)
def test_matches_a_brute_force_search(preset, width, height, world, resized):
    a = resized(preset, width, height)
    if world == "centre":
        grid = centre_cell(a, a.state_names[1])
    else:
        others = {name: 0.3 for name in a.state_names if name != a.default_state}
        grid = random_world(a, {k: v / len(others) for k, v in others.items()}, seed=1)
    expected = brute_force_cycle(a, grid, 5000)
    assert expected is not None
    assert find_cycle(simulate(a, grid, 0), 5000) == expected


def test_not_found_within_the_limit_says_so(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 5)
    answer = cycle_answer(run, limit=10)
    assert (answer.status, answer.limit, answer.value) == ("not_found", 10, None)
    assert "10 generations" in answer.text
    assert stable_answer(run, limit=10).status == "not_found"


def test_generations_already_computed_are_searched_past_the_limit(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 40)
    answer = cycle_answer(run, limit=10)
    assert (answer.status, answer.limit) == ("confirmed", 40)


def test_a_hash_collision_is_not_taken_for_a_cycle(life, monkeypatch):
    real_hashes = cycles_module.hashes

    def same_hash(run, stop):  # every generation collides; only the grid check can tell
        for g, _ in real_hashes(run, stop):
            yield g, "x"

    monkeypatch.setattr(cycles_module, "hashes", same_hash)
    world = random_world(life, {"alive": 0.4}, seed=3)
    run = simulate(life, world, 5)
    assert find_cycle(run, 2000) == brute_force_cycle(life, world, 2000)


def test_random_rules_are_not_applicable_but_repeats_are_reported(noisy):
    run = simulate(noisy, empty_world(noisy), 3, RunSettings(seed=2))  # stays empty
    for answer in (cycle_answer(run), stable_answer(run)):
        assert answer.status == "not_applicable" and answer.observed
        assert "random rules" in answer.text
        assert answer.value == {"earlier": 0, "later": 1}
        assert "generation 1 was the same as generation 0" in answer.text
    lively = simulate(noisy, world_from_text(noisy, "#"), 3, RunSettings(seed=2))
    assert "seeded run" not in cycle_answer(lively).text


def test_bad_limits_are_refused(life):
    run = simulate(life, world_from_text(life, BLOCK), 1)
    for limit in (-1, 1.5, True, 10**9):
        with pytest.raises(AnalysisError):
            cycle_answer(run, limit)


def test_walk_matches_a_plain_simulation_inside_and_after_the_run(life):
    world = random_world(life, {"alive": 0.4}, seed=8)
    run = simulate(life, world, 12, RunSettings("every", 5))
    expected = [world]
    for _ in range(30):
        expected.append(step(life, expected[-1]))
    for start, stop in [(0, 30), (3, 9), (12, 12), (15, 30)]:
        got = list(walk(run, start, stop))
        assert [g for g, _ in got] == list(range(start, stop + 1))
        for g, grid in got:
            np.testing.assert_array_equal(grid, expected[g])
    np.testing.assert_array_equal(grid_at(run, 25), expected[25])


def test_continuation_of_a_random_run_equals_continue(noisy):
    run = simulate(noisy, world_from_text(noisy, "#"), 10, RunSettings(seed=5))
    ahead = [grid for _, grid in walk(run, 11, 20)]
    run.advance(10)
    for g, grid in zip(range(11, 21), ahead, strict=True):
        np.testing.assert_array_equal(run.generation(g), grid)


def test_walk_cannot_recover_unstored_random_generations(noisy):
    run = simulate(noisy, world_from_text(noisy, "#"), 10, RunSettings("final", seed=1))
    with pytest.raises(SimulationError, match="cannot be recomputed"):
        list(walk(run, 0, 10))


def test_answers_round_trip_through_dicts(life):
    run = simulate(life, world_from_text(life, BLINKER), 3)
    answer = cycle_answer(run)
    assert Answer.from_dict(answer.to_dict()) == answer
