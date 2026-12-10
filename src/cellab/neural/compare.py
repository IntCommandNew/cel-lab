"""One side-by-side comparison for the Experiment page: a start world, what the simulation gives
after n generations and what the network predicts, with the scores of that one prediction and the
model's scores on the whole test split (from the experiment's results.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache

import numpy as np

from cellab.engine import step
from cellab.neural.cnn import predict
from cellab.neural.models import dataset_automaton, load_model, models_dir, start_world


@dataclass(frozen=True)
class Comparison:
    automaton_id: str
    horizon: int
    seed: int
    start_generation: int  # t: the world the network sees is generation t of the run
    start: np.ndarray
    truth: np.ndarray  # generation t + n, simulated
    prediction: np.ndarray  # generation t + n, predicted in one step
    parameters: int

    @property
    def wrong(self) -> np.ndarray:
        return self.prediction != self.truth

    @property
    def changed(self) -> np.ndarray:
        return self.start != self.truth

    @property
    def cell_accuracy(self) -> float:
        return float((~self.wrong).mean())

    @property
    def exact(self) -> bool:
        return not self.wrong.any()

    @property
    def changed_right(self) -> tuple[int, int]:
        """(changed cells the network got right, cells that changed)."""
        return int((self.changed & ~self.wrong).sum()), int(self.changed.sum())

    @property
    def copy_accuracy(self) -> float:
        """The "nothing changes" baseline on this world."""
        return float((~self.changed).mean())


def compare(automaton_id: str, horizon: int, seed: int, start_generation: int = 0) -> Comparison:
    automaton = dataset_automaton(automaton_id)
    world = start_world(automaton_id, seed)
    for _ in range(start_generation):
        world = step(automaton, world)
    truth = world
    for _ in range(horizon):
        truth = step(automaton, truth)
    model = load_model(automaton_id, horizon)
    return Comparison(
        automaton_id=automaton_id,
        horizon=horizon,
        seed=seed,
        start_generation=start_generation,
        start=world,
        truth=truth,
        prediction=predict(model, world),
        parameters=model.parameters,
    )


@cache
def _results(automaton_id: str) -> dict[tuple[int, str], dict]:
    path = models_dir() / automaton_id / "results.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["results"]
    except (OSError, ValueError, KeyError):
        return {}
    # every results.json repeats all automata's baseline rows: keep this automaton's own
    return {(r["n"], r["model"]): r for r in rows if r.get("automaton") == automaton_id}


def split_scores(automaton_id: str, horizon: int) -> dict | None:
    """The model's and the better baseline's scores on the whole test split, or None."""
    rows = _results(automaton_id)
    cnn = rows.get((horizon, "cnn"))
    baselines = [rows[(horizon, m)] for m in ("copy", "majority") if (horizon, m) in rows]
    if not cnn or not baselines:
        return None
    best = max(baselines, key=lambda r: r["cell_accuracy"])
    return {
        "cell_accuracy": cnn["cell_accuracy"],
        "grid_exact": cnn["grid_exact"],
        "pairs": cnn["pairs"],
        "baseline": best["model"],
        "baseline_cell_accuracy": best["cell_accuracy"],
    }
