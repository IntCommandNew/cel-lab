"""The Deliverable 3 dataset generator, its loader and the baselines (experiments/)."""

import json

import numpy as np
import pytest

from cellab.engine import random_world, step
from experiments import baselines
from experiments import cellab_dataset as cd
from experiments.make_dataset import AUTOMATA, build, dataset_automaton, find_cycle

RUNS, STEPS = 10, 6


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    out = tmp_path_factory.mktemp("dataset")
    build(out, ["game-of-life", "cyclic-4", "rule-30"], runs=RUNS, steps=STEPS, qa_limit=40)
    return out


def spec(automaton_id):
    return next(s for s in AUTOMATA if s["id"] == automaton_id)


def test_every_configured_automaton_is_valid_and_deterministic():
    for s in AUTOMATA:
        automaton = dataset_automaton(s)
        assert automaton.grid.boundary == "wrap"
        assert (automaton.grid.height, automaton.grid.width) == s["size"]
        assert all(getattr(r, "probability", None) is None for r in automaton.rules)


def test_files_and_shapes(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    assert [a["id"] for a in manifest["automata"]] == ["game-of-life", "cyclic-4", "rule-30"]
    assert (folder / "runs.csv").read_text().count("\n") == 3 * RUNS + 1
    life = cd.load(folder, "game-of-life")
    assert life.trajectories.shape == (RUNS, STEPS + 1, 32, 32)
    assert life.trajectories.dtype == np.uint8
    assert life.populations.shape == (RUNS, STEPS + 1, 2)
    assert (life.populations.sum(axis=2) == 32 * 32).all()
    assert cd.load(folder, "rule-30").shape == (1, 128)


def test_trajectories_match_the_engine(folder):
    data = cd.load(folder, "cyclic-4")
    automaton = dataset_automaton(spec("cyclic-4"))
    for i in range(RUNS):
        probs = dict(zip(data.states, data.start_probabilities[i].tolist(), strict=True))
        del probs[automaton.default_state]
        grid = random_world(automaton, probs, int(data.seed[i]))
        assert (grid == data.trajectories[i, 0]).all()  # the start can be rebuilt from its seed
        for t in range(1, STEPS + 1):
            grid = step(automaton, grid)
            assert (grid == data.trajectories[i, t]).all()


def test_same_seed_same_dataset(folder, tmp_path):
    build(tmp_path, ["rule-30"], runs=RUNS, steps=STEPS, qa_limit=40)
    a, b = cd.load(folder, "rule-30"), cd.load(tmp_path, "rule-30")
    assert (a.trajectories == b.trajectories).all()
    assert (a.split == b.split).all()


def test_splits_are_per_run_and_starts_are_unique(folder):
    data = cd.load(folder, "game-of-life")
    assert sorted(data.split.tolist()) == [0] * 8 + [1] + [2]
    starts = {data.trajectories[i, 0].tobytes() for i in range(RUNS)}
    assert len(starts) == RUNS


def test_cycle_labels(folder):
    automaton = dataset_automaton(spec("game-of-life"))
    blinker = np.zeros((1, 32, 32), dtype=np.uint8)
    blinker[0, 5, 4:7] = 1
    assert find_cycle(automaton, blinker, 10) == (0, 2)
    assert find_cycle(automaton, np.zeros((1, 32, 32), np.uint8), 10) == (0, 1)
    data = cd.load(folder, "cyclic-4")
    for i in range(RUNS):
        start, period = data.cycle_start[i], data.cycle_period[i]
        if start >= 0 and start + period <= STEPS:
            assert (data.trajectories[i, start] == data.trajectories[i, start + period]).all()


def test_pairs(folder):
    data = cd.load(folder, "game-of-life")
    X, Y = cd.pairs(data, 2, "train")
    assert X.shape == (8 * (STEPS - 1), 32, 32)
    run = data.runs("train")[0]
    assert (X[0] == data.trajectories[run, 0]).all()
    assert (Y[0] == data.trajectories[run, 2]).all()
    X1, _ = cd.pairs(data, STEPS, "test", t=0)
    assert X1.shape == (1, 32, 32)
    Xs, _ = cd.pairs(data, 1, "train", max_pairs=5)
    assert len(Xs) == 5
    with pytest.raises(ValueError):
        cd.pairs(data, STEPS + 1)


def test_flatten_order_and_one_hot():
    grids = np.arange(2 * 3 * 4, dtype=np.uint8).reshape(2, 3, 4) % 3
    flat = cd.flatten(grids)
    assert flat.shape == (2, 12)
    assert flat[1, 2 * 4 + 3] == grids[1, 2, 3]  # row * width + column
    assert (cd.unflatten(flat, (3, 4)) == grids).all()
    hot = cd.one_hot(grids, 3)
    assert hot.shape == (2, 3, 3, 4)
    assert (hot.argmax(axis=1) == grids).all()
    assert cd.one_hot(grids, 3, channels_last=True).shape == (2, 3, 4, 3)


def test_patches_wrap_around():
    X = np.arange(16, dtype=np.uint8).reshape(1, 4, 4)
    P, y = cd.patches(X, X, size=3)
    assert P.shape == (16, 9) and y.shape == (16,)
    assert (P[:, 4] == X.ravel()).all()  # the centre of each window is the cell itself
    # cell (0, 0): its upper-left neighbour wraps to (3, 3)
    assert P[0].reshape(3, 3).tolist() == [[15, 12, 13], [3, 0, 1], [7, 4, 5]]
    row = np.arange(5, dtype=np.uint8).reshape(1, 1, 5)
    P1, _ = cd.patches(row, size=3)
    assert P1.tolist()[0] == [4, 0, 1]  # 1D: window 1 x size
    assert cd.cone_size(4) == 9


def test_baselines(folder):
    report = baselines.run(folder, horizons=(1, 2))
    rows = {(r["automaton"], r["model"], r["n"]): r for r in report["results"]}
    assert len(rows) == 3 * 2 * 2
    assert 0 <= rows["rule-30", "copy", 1]["cell_accuracy"] <= 1
    assert "| game-of-life | 1 |" in baselines.markdown(report)
