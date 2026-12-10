"""The D3 experiment's CNN, run with NumPy (forward pass only).

The network (experiments/nn/train_<automaton>.ipynb, class DirectPredictionCNN) maps the world at
generation t to the world at t + n in one step: one-hot input, a 3x3 "stem" convolution, residual
blocks of dilated 3x3 convolutions (GELU after each), and a 1x1 "head" convolution to one score
per state. Every convolution wraps around the edges (circular padding), like the dataset's grids.
Rule 30's model is the same with 1D convolutions.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cellab.neural.checkpoint import CheckpointError, load_checkpoint


@dataclass(frozen=True)
class CNN:
    automaton: str  # dataset id, e.g. "game-of-life"
    horizon: int  # n: the model predicts generation t + n from generation t
    num_states: int
    dilations: tuple[int, ...]
    grid_shape: tuple[int, int]  # (height, width) it was trained on
    weights: dict[str, np.ndarray]

    @property
    def one_dimensional(self) -> bool:
        return self.weights["stem.weight"].ndim == 3

    @property
    def parameters(self) -> int:
        return sum(w.size for w in self.weights.values())


def load_cnn(path: str | Path) -> CNN:
    data = load_checkpoint(path)
    try:
        config = data["model_config"]
        weights = {k: np.asarray(v, dtype=np.float32) for k, v in data["model_state_dict"].items()}
        model = CNN(
            automaton=str(data["automaton"]),
            horizon=int(config["horizon"]),
            num_states=int(config["num_states"]),
            dilations=tuple(int(d) for d in config["dilations"]),
            grid_shape=tuple(int(s) for s in config["grid_shape"]),
            weights=weights,
        )
        needed = ["stem.weight", "stem.bias", "head.weight", "head.bias"]
        for i in range(len(model.dilations)):
            needed += [f"blocks.{i}.conv.weight", f"blocks.{i}.conv.bias"]
    except (KeyError, TypeError, ValueError) as exc:
        raise CheckpointError(f"{path}: not a CelLab D3 model ({exc})") from exc
    missing = [k for k in needed if k not in weights]
    if missing:
        raise CheckpointError(f"{path}: missing weights {', '.join(missing)}")
    return model


def _erf(x: np.ndarray) -> np.ndarray:
    # Abramowitz & Stegun 7.1.26, absolute error below 1.5e-7: enough to pick the same state as
    # PyTorch's exact GELU, without SciPy.
    sign = np.sign(x)
    x = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * x)
    poly = t * (
        0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429)))
    )
    return sign * (1.0 - poly * np.exp(-x * x))


def _gelu(x: np.ndarray) -> np.ndarray:
    return 0.5 * x * (1.0 + _erf(x / np.sqrt(2.0)))


def _conv(x: np.ndarray, w: np.ndarray, b: np.ndarray, dilation: int) -> np.ndarray:
    """Circular 'same' convolution (cross-correlation, like PyTorch) of a batch.
    x: (batch, channels, *space); w: (out, channels, *kernel)."""
    spatial = x.ndim - 2
    axes = tuple(range(2, x.ndim))
    out = np.zeros((x.shape[0], w.shape[0], int(np.prod(x.shape[2:]))), dtype=np.float32)
    for tap in np.ndindex(*w.shape[2:]):
        shift = tuple(-(k - w.shape[2 + a] // 2) * dilation for a, k in enumerate(tap))
        shifted = np.roll(x, shift, axes) if any(shift) else x
        # (out, ch) @ (batch, ch, cells): a matrix product per tap, done by BLAS
        out += w[(slice(None), slice(None), *tap)] @ shifted.reshape(x.shape[0], x.shape[1], -1)
    out = out.reshape(x.shape[0], w.shape[0], *x.shape[2:])
    return out + b.reshape((1, -1) + (1,) * spatial)


def predict(model: CNN, worlds: np.ndarray) -> np.ndarray:
    """Predicted generation t + n for one world (height, width) or a batch of them; uint8 state
    indices, the same shape as `worlds`."""
    worlds = np.asarray(worlds)
    single = worlds.ndim == 2
    batch = worlds[None] if single else worlds
    if batch.min(initial=0) < 0 or batch.max(initial=0) >= model.num_states:
        raise ValueError(f"states must be 0..{model.num_states - 1}")
    w = model.weights
    x = batch.reshape(len(batch), -1) if model.one_dimensional else batch
    h = np.eye(model.num_states, dtype=np.float32)[x]  # (batch, *space, states)
    h = np.moveaxis(h, -1, 1)
    h = _gelu(_conv(h, w["stem.weight"], w["stem.bias"], 1))
    for i, d in enumerate(model.dilations):
        h = _gelu(h + _conv(h, w[f"blocks.{i}.conv.weight"], w[f"blocks.{i}.conv.bias"], d))
    scores = _conv(h, w["head.weight"], w["head.bias"], 1)
    out = scores.argmax(axis=1).astype(np.uint8).reshape(batch.shape)
    return out[0] if single else out
