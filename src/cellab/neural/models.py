"""The trained models of the D3 experiment and the automata they were trained on.

The weights are the experiment's own checkpoints, committed in
experiments/nn/runs/<automaton>/weights/<automaton>_cnn_n<n>.pt (CELLAB_NN_DIR overrides the
folder). The automata are the dataset's: the same definitions on a wrap-around grid of the
dataset's size, with random starts drawn the way experiments/make_dataset.py draws them (a test
checks that the two stay in step), so a world shown in the app looks like the training data.
"""

from __future__ import annotations

import dataclasses
import os
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np

from cellab.engine import random_world
from cellab.model import Automaton, Grid, automaton_to_dict, load_definition, validate
from cellab.neural.cnn import CNN, load_cnn

ROOT = Path(__file__).resolve().parents[3]
HORIZONS = (1, 2, 4, 8, 16, 32, 64)


@dataclass(frozen=True)
class DatasetAutomaton:
    id: str
    name: str
    source: str  # definition file, relative to the repository root
    size: tuple[int, int]  # (height, width)
    density: tuple[float, float]  # range of the share of non-default cells at generation 0
    split: str  # how that share is divided between the non-default states: equal / random


# Same as experiments/make_dataset.py AUTOMATA (tests/neural checks it), calm ones first.
AUTOMATA = (
    DatasetAutomaton(
        "voter", "Voter", "src/cellab/presets/voter.json", (32, 32), (0.3, 0.7), "equal"
    ),
    DatasetAutomaton(
        "crystal-growth",
        "Crystal growth",
        "src/cellab/presets/crystal-growth.json",
        (32, 32),
        (0.005, 0.05),
        "equal",
    ),
    DatasetAutomaton(
        "cyclic-4", "Cyclic 4", "src/cellab/presets/cyclic-4.json", (32, 32), (0.7, 0.8), "equal"
    ),
    DatasetAutomaton(
        "game-of-life",
        "Game of Life",
        "src/cellab/presets/game-of-life.json",
        (32, 32),
        (0.05, 0.6),
        "equal",
    ),
    DatasetAutomaton(
        "brians-brain",
        "Brian's Brain",
        "src/cellab/presets/brians-brain.json",
        (32, 32),
        (0.05, 0.5),
        "random",
    ),
    DatasetAutomaton(
        "rule-30", "Rule 30", "src/cellab/presets/rule-30.json", (1, 128), (0.1, 0.9), "equal"
    ),
)
BY_ID = {a.id: a for a in AUTOMATA}


def models_dir() -> Path:
    return Path(os.environ.get("CELLAB_NN_DIR") or ROOT / "experiments" / "nn" / "runs")


def model_path(automaton_id: str, horizon: int) -> Path:
    return models_dir() / automaton_id / "weights" / f"{automaton_id}_cnn_n{horizon}.pt"


def available_horizons(automaton_id: str) -> list[int]:
    return [n for n in HORIZONS if model_path(automaton_id, n).is_file()]


@cache
def _load(path: str, mtime: float) -> CNN:  # mtime: a replaced file is read again
    return load_cnn(path)


def load_model(automaton_id: str, horizon: int) -> CNN:
    path = model_path(automaton_id, horizon)
    return _load(str(path), path.stat().st_mtime)


@cache
def dataset_automaton(automaton_id: str) -> Automaton:
    """The definition the model was trained on: the source one on the dataset's wrap-around grid
    (as experiments/make_dataset.py builds it)."""
    spec = BY_ID[automaton_id]
    result = load_definition(ROOT / spec.source)
    if not result.ok:
        raise ValueError(f"{spec.source}: {'; '.join(map(str, result.errors))}")
    height, width = spec.size
    automaton = dataclasses.replace(
        result.automaton, grid=Grid(width, height, "wrap"), initial_world=None
    )
    check = validate(automaton_to_dict(automaton))
    if not check.ok:
        raise ValueError(f"{spec.id}: {'; '.join(map(str, check.errors))}")
    return check.automaton


def start_probabilities(
    automaton: Automaton, spec: DatasetAutomaton, rng: np.random.Generator
) -> dict[str, float]:
    """Share of each non-default state at generation 0, drawn like the dataset's starts."""
    others = [s for s in automaton.state_names if s != automaton.default_state]
    low, high = spec.density
    density = rng.uniform(low, high)
    if spec.split == "random":
        parts = rng.dirichlet(np.ones(len(others))) * density
    else:
        parts = np.full(len(others), density / len(others))
    return {name: round(float(p), 3) for name, p in zip(others, parts, strict=True)}


def start_world(automaton_id: str, seed: int) -> np.ndarray:
    """A random generation 0 of the kind the model was trained on, reproducible from `seed`."""
    automaton = dataset_automaton(automaton_id)
    rng = np.random.default_rng(seed)
    probabilities = start_probabilities(automaton, BY_ID[automaton_id], rng)
    return random_world(automaton, probabilities, int(rng.integers(2**32)))
