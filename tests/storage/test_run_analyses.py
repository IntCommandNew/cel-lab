"""Answers to analysis questions are saved with the run (experiment.json, "analyses")."""

import json
from dataclasses import replace

import pytest

from cellab.analysis import (
    count_cells,
    cycle_answer,
    find_pattern,
    stable_answer,
    state_after,
)
from cellab.engine import random_world, simulate
from cellab.model import validate
from cellab.presets import load_preset
from cellab.storage import StorageError, load_run, save_run


def life_run(generations=5):
    a = load_preset("game-of-life").automaton
    a = replace(a, grid=replace(a.grid, width=12, height=10))
    return simulate(a, random_world(a, {"alive": 0.3}, seed=1), generations)


def noisy_run():
    result = validate(
        {
            "name": "Noisy",
            "grid": {"width": 6, "height": 5},
            "states": [
                {"name": "off", "symbol": ".", "color": "#F3F5F8"},
                {"name": "on", "symbol": "#", "color": "#2E2A5C"},
            ],
            "default_state": "off",
            "rules": [{"from": "off", "to": "on", "probability": 0.3}],
        }
    )
    a = result.automaton
    return simulate(a, random_world(a, {"on": 0.2}, seed=3), 4)


def ask_everything(run):
    return [
        state_after(run, 3),
        state_after(run, 400),
        state_after(run, 50, limit=10),
        stable_answer(run),
        cycle_answer(run, limit=2),
        count_cells(run, 2, run.automaton.state_names[-1]),
        find_pattern(run, run.automaton.states[-1].symbol * 2, limit=20, transforms=True),
    ]


def experiment(folder):
    return json.loads((folder / "experiment.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("make", [life_run, noisy_run], ids=["deterministic", "random rules"])
def test_answers_survive_save_and_load(tmp_path, make):
    run = make()
    run.analyses.extend(ask_everything(run))
    statuses = {a.status for a in run.analyses}
    assert len(statuses) >= 2  # the mix covers more than one status
    loaded = load_run(save_run(run, root=tmp_path))
    assert loaded.analyses == run.analyses
    assert all(a.grid is None for a in loaded.analyses)  # grids are recomputed, not saved


def test_answers_are_plain_json_in_the_experiment_file(tmp_path):
    run = life_run()
    run.analyses.append(count_cells(run, 2, "alive"))
    saved = experiment(save_run(run, root=tmp_path))["analyses"]
    assert saved == [run.analyses[0].to_dict()]
    assert saved[0]["question"] == "count"
    assert "grid" not in saved[0]


def test_resaving_keeps_earlier_answers_and_adds_new_ones(tmp_path):
    run = life_run()
    run.analyses.append(stable_answer(run))
    folder = save_run(run, root=tmp_path)
    loaded = load_run(folder)
    loaded.advance(3)
    loaded.analyses.append(state_after(loaded, 8))
    save_run(loaded, folder)
    again = load_run(folder)
    assert [a.question for a in again.analyses] == ["stable", "state_after"]
    assert again.analyses == loaded.analyses


def test_runs_without_answers(tmp_path):
    folder = save_run(life_run(), root=tmp_path)
    assert experiment(folder)["analyses"] == []
    assert load_run(folder).analyses == []


def test_runs_saved_before_answers_existed_still_load(tmp_path):
    folder = save_run(life_run(), root=tmp_path)
    data = experiment(folder)
    del data["analyses"]
    (folder / "experiment.json").write_text(json.dumps(data), encoding="utf-8")
    assert load_run(folder).analyses == []


@pytest.mark.parametrize(
    "analyses",
    [
        {"question": "count"},
        [{"status": "confirmed", "text": "No question."}],
        [{"question": "weather", "status": "confirmed", "text": "Sunny."}],
        [{"question": "count", "status": "maybe", "text": "Perhaps."}],
        ["not an answer"],
    ],
    ids=["not a list", "missing key", "unknown question", "unknown status", "not an object"],
)
def test_damaged_answers_give_a_clear_error(tmp_path, analyses):
    folder = save_run(life_run(), root=tmp_path)
    data = experiment(folder)
    data["analyses"] = analyses
    (folder / "experiment.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(StorageError, match="saved answers are not readable"):
        load_run(folder)
