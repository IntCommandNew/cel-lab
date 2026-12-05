import numpy as np
import pytest

from cellab.analysis import AnalysisError, Answer, count_cells, state_after
from cellab.engine import (
    RunSettings,
    centre_cell,
    random_world,
    simulate,
    step,
    world_from_text,
)

BLINKER = "###"
GLIDER = ".#.\n..#\n###"


def manual(automaton, world, n, rng=None):
    grids = [world]
    for _ in range(n):
        grids.append(step(automaton, grids[-1], rng))
    return grids


def test_state_inside_the_run_comes_from_the_run(life):
    world = random_world(life, {"alive": 0.4}, seed=1)
    run = simulate(life, world, 20, RunSettings("every", 6))
    expected = manual(life, world, 20)
    answer = state_after(run, 13)
    assert (answer.status, answer.generation) == ("confirmed", 13)
    np.testing.assert_array_equal(answer.grid, expected[13])
    alive = int(expected[13].sum())
    assert answer.value == {"counts": {"dead": 120 - alive, "alive": alive}}
    assert f"{alive} alive" in answer.text


def test_large_n_jumps_through_the_cycle(life):
    run = simulate(life, world_from_text(life, BLINKER), 3)
    answer = state_after(run, 1_000_001)
    assert answer.status == "confirmed"
    assert answer.value["same_as"] == 1
    np.testing.assert_array_equal(answer.grid, run.generation(1))
    assert "same as generation 1" in answer.text
    assert run.last_generation == 3  # the run is not changed


def test_jump_works_past_the_limit_once_a_cycle_is_known(resized):
    life = resized("game-of-life", 8, 8)
    world = world_from_text(life, GLIDER)
    run = simulate(life, world, 2)
    n = 10_000_007
    answer = state_after(run, n, limit=40)
    assert answer.value["same_as"] == n % 32
    np.testing.assert_array_equal(answer.grid, manual(life, world, n % 32)[-1])


def test_without_a_cycle_n_is_simulated(life):
    world = random_world(life, {"alive": 0.4}, seed=1)
    run = simulate(life, world, 5)
    answer = state_after(run, 30)
    assert "same_as" not in answer.value
    np.testing.assert_array_equal(answer.grid, manual(life, world, 30)[-1])


def test_past_the_limit_without_a_cycle_is_not_found(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 2)
    answer = state_after(run, 500, limit=10)
    assert (answer.status, answer.limit, answer.grid) == ("not_found", 10, None)
    assert "Raise the limit" in answer.text


def test_rule_30_row(resized):
    rule30 = resized("rule-30", 31, 1)
    world = centre_cell(rule30, rule30.state_names[1])
    run = simulate(rule30, world, 0)
    np.testing.assert_array_equal(state_after(run, 15).grid, manual(rule30, world, 15)[-1])


def test_random_rules_inside_the_run_need_the_stored_grid(noisy):
    run = simulate(noisy, world_from_text(noisy, "#"), 10, RunSettings("final", seed=3))
    answer = state_after(run, 4)
    assert answer.status == "not_applicable"
    assert "cannot be recomputed" in answer.text
    assert state_after(run, 10).status == "confirmed"


def test_random_rules_after_the_run_give_what_continue_gives(noisy):
    run = simulate(noisy, world_from_text(noisy, "#"), 10, RunSettings(seed=3))
    answer = state_after(run, 25)
    assert answer.status == "confirmed" and answer.observed
    assert "one possible outcome" in answer.text
    run.advance(15)
    np.testing.assert_array_equal(answer.grid, run.generation(25))
    assert state_after(run, 500, limit=100).status == "not_found"


@pytest.mark.parametrize("history", [RunSettings("all", seed=4), RunSettings("final", seed=4)])
def test_counts_inside_the_run_use_the_recorded_populations(life, noisy, history):
    for automaton in (life, noisy):
        world = random_world(automaton, {automaton.state_names[1]: 0.4}, seed=2)
        run = simulate(automaton, world, 12, history)
        expected = manual(automaton, world, 12, np.random.default_rng(history.seed))
        for g in range(13):
            answer = count_cells(run, g, automaton.state_names[1])
            assert answer.status == "confirmed"
            assert answer.value == np.count_nonzero(expected[g] == 1)
            assert answer.observed == (automaton is noisy)


def test_count_after_the_run(life):
    run = simulate(life, world_from_text(life, BLINKER), 1)
    answer = count_cells(run, 1_000_000, "alive")
    assert (answer.status, answer.value, answer.generation) == ("confirmed", 3, 1_000_000)
    assert answer.text == "Generation 1,000,000 has 3 cells in state 'alive' (of 120)."
    assert count_cells(run, 10**6, "dead").value == 117


def test_count_past_the_limit_without_a_cycle(resized):
    life = resized("game-of-life", 8, 8)
    run = simulate(life, world_from_text(life, GLIDER), 2)
    assert count_cells(run, 500, "alive", limit=10).status == "not_found"


def test_bad_questions_are_refused(life):
    run = simulate(life, world_from_text(life, BLINKER), 1)
    with pytest.raises(AnalysisError, match="dead, alive"):
        count_cells(run, 1, "zombie")
    for n in (-1, 2.5, True):
        with pytest.raises(AnalysisError):
            state_after(run, n)
    with pytest.raises(AnalysisError):
        count_cells(run, 1, "alive", limit=-5)


def test_saved_answers_leave_the_grid_out(life):
    run = simulate(life, world_from_text(life, BLINKER), 1)
    answer = state_after(run, 7)
    data = answer.to_dict()
    assert "grid" not in data
    assert Answer.from_dict(data) == answer
