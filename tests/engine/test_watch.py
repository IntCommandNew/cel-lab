"""Following and ending a run while it is computed."""

import numpy as np
import pytest

from cellab.engine import RunSettings, random_world, simulate
from cellab.presets import load_preset


@pytest.mark.parametrize("history", ["all", "every", "final"])
@pytest.mark.parametrize("preset_id", ["game-of-life", "forest-fire-lightning"])
def test_a_run_ended_early_goes_on_like_one_that_was_not(preset_id, history):
    automaton = load_preset(preset_id).automaton
    state = automaton.state_names[1]
    world = random_world(automaton, {state: 0.4}, seed=3)
    settings = RunSettings(history, 4, seed=1)
    whole = simulate(automaton, world, 20, settings)
    seen = []

    def until_7(done):
        seen.append(done)
        return done < 7

    run = simulate(automaton, world, 20, settings, watch=until_7)
    assert seen == list(range(1, 8)) and run.last_generation == 7
    assert (run.current == run.stored[7]).all()
    run.advance(13, lambda done: True)
    assert run.hashes == whole.hashes and run.stored_generations == whole.stored_generations
    assert all(np.array_equal(run.stored[g], whole.stored[g]) for g in whole.stored)
