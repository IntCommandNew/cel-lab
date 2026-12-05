"""Load the CelLab Deliverable 3 dataset and turn it into training arrays. NumPy only.

This file is self-contained on purpose: copy it next to a Kaggle notebook (or add it as a
utility script) and it works without installing CelLab. The format is described in
experiments/DATASET.md.

    import cellab_dataset as cd

    data = cd.load("/kaggle/input/cellab-d3", "game-of-life")
    X, Y = cd.pairs(data, n=4, split="train")        # grids (pairs, 32, 32) -> grids n steps later
    Xf, Yf = cd.flatten(X), cd.flatten(Y)            # vectors (pairs, 1024), row by row
    Xo = cd.one_hot(X, data.n_states)                # (pairs, states, 32, 32) float32, for a CNN
    P, y = cd.patches(X, Y, size=cd.cone_size(4))    # one row per cell: its 9 x 9 neighbourhood
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SPLITS = ("train", "val", "test")


@dataclass
class AutomatonData:
    """All runs of one automaton. Arrays are indexed by run first (see DATASET.md)."""

    id: str
    name: str
    states: list[str]
    colors: list[str]
    neighborhood: dict
    trajectories: np.ndarray  # (runs, steps + 1, height, width) uint8 state indices
    populations: np.ndarray  # (runs, steps + 1, states) cells per state per generation
    seed: np.ndarray  # (runs,) seed of the random initial world
    start_probabilities: np.ndarray  # (runs, states) share of each state asked for at generation 0
    split: np.ndarray  # (runs,) 0 = train, 1 = val, 2 = test
    cycle_start: np.ndarray  # (runs,) first generation of the repeating part, -1 = none found
    cycle_period: np.ndarray  # (runs,) 1 = stable, k = repeats every k, -1 = none found
    definition: dict  # the CelLab JSON definition (open it in the app to see the automaton)
    manifest: dict  # this automaton's entry in manifest.json

    @property
    def n_states(self) -> int:
        return len(self.states)

    @property
    def steps(self) -> int:
        return self.trajectories.shape[1] - 1

    @property
    def shape(self) -> tuple[int, int]:
        return self.trajectories.shape[2], self.trajectories.shape[3]

    def runs(self, split: str = "train") -> np.ndarray:
        """Indices of the runs in a split."""
        return np.flatnonzero(self.split == SPLITS.index(split))


def list_automata(folder: str | Path) -> list[str]:
    manifest = json.loads((Path(folder) / "manifest.json").read_text(encoding="utf-8"))
    return [a["id"] for a in manifest["automata"]]


def load(folder: str | Path, automaton: str) -> AutomatonData:
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    entries = {a["id"]: a for a in manifest["automata"]}
    if automaton not in entries:
        raise KeyError(f"No automaton '{automaton}' in {folder}. Available: {list(entries)}")
    entry = entries[automaton]
    with np.load(folder / entry["file"]) as z:
        arrays = {k: z[k] for k in z.files}
    definition = json.loads((folder / entry["definition_file"]).read_text(encoding="utf-8"))
    return AutomatonData(
        id=entry["id"],
        name=entry["name"],
        states=entry["states"],
        colors=entry["colors"],
        neighborhood=entry["neighborhood"],
        definition=definition,
        manifest=entry,
        **arrays,
    )


def pairs(
    data: AutomatonData,
    n: int,
    split: str = "train",
    t: int | None = None,
    stride: int = 1,
    max_pairs: int | None = None,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """(X, Y): grids at generation t and at generation t + n, for the runs of one split.

    With `t` given, one pair per run (start at generation t); otherwise every t = 0, stride,
    2 * stride, ... with t + n <= steps. `max_pairs` keeps a random sample (seeded).
    Shapes: (pairs, height, width), dtype uint8.
    """
    if not 1 <= n <= data.steps:
        raise ValueError(f"n must be between 1 and {data.steps} (the stored steps)")
    runs = data.runs(split)
    starts = np.array([t]) if t is not None else np.arange(0, data.steps - n + 1, stride)
    if starts.min() < 0 or starts.max() + n > data.steps:
        raise ValueError(f"t + n must be at most {data.steps}")
    r, s = np.meshgrid(runs, starts, indexing="ij")
    r, s = r.ravel(), s.ravel()
    if max_pairs is not None and len(r) > max_pairs:
        keep = np.sort(np.random.default_rng(seed).choice(len(r), max_pairs, replace=False))
        r, s = r[keep], s[keep]
    return data.trajectories[r, s], data.trajectories[r, s + n]


def flatten(grids: np.ndarray) -> np.ndarray:
    """(m, height, width) -> (m, height * width): cell (row, col) goes to row * width + col."""
    return grids.reshape(len(grids), -1)


def unflatten(vectors: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    return vectors.reshape(len(vectors), *shape)


def one_hot(grids: np.ndarray, n_states: int, channels_last: bool = False) -> np.ndarray:
    """(m, h, w) state indices -> float32 (m, states, h, w), or (m, h, w, states) for Keras.

    States are categories, not amounts: state 3 is not "three times" state 1, so feed one-hot
    channels (or an embedding) to a network rather than the raw indices."""
    out = np.eye(n_states, dtype=np.float32)[grids]  # (m, h, w, states)
    return out if channels_last else np.moveaxis(out, -1, 1)


def cone_size(n: int, radius: int = 1) -> int:
    """Width of the window that decides a cell after n steps: 2 * n * radius + 1.

    Information moves at most `radius` cells per step, so the cell's value at generation t + n
    depends only on this window at generation t (its "light cone")."""
    return 2 * n * radius + 1


def patches(
    X: np.ndarray, Y: np.ndarray | None = None, size: int = 3
) -> tuple[np.ndarray, np.ndarray | None]:
    """One example per cell: the size x size window around it (wrapping at the edges, like the
    automata), flattened row by row, and the cell's target state.

    Returns P (m * h * w, size * size) and y (m * h * w,). For 1D automata (height 1) the window
    is 1 x size. Windows larger than the grid wrap around it more than once. Memory grows with
    size squared: use `pairs(..., max_pairs=...)` first for large windows.
    """
    if size % 2 == 0:
        raise ValueError("size must be odd, so that the window has a centre cell")
    h, w = X.shape[1:]
    k = size // 2
    kh = k if h > 1 else 0
    padded = np.pad(X, ((0, 0), (kh, kh), (k, k)), mode="wrap")
    windows = np.lib.stride_tricks.sliding_window_view(padded, (2 * kh + 1, size), axis=(1, 2))
    P = windows.reshape(len(X) * h * w, -1)
    return P, (None if Y is None else Y.reshape(-1))
