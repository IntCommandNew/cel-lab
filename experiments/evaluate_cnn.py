"""Score the committed D3 models on what results.json does not report: accuracy on the cells that
change between generation t and t + n (the "changed cells" of DATASET.md, section 5), for the
CNN and for the majority baseline (copy is wrong on every changed cell by definition).

The models run with CelLab's NumPy forward pass (cellab.neural), so no PyTorch or GPU is needed.
That is slower than the GPU, so each horizon is scored on a seeded sample of test pairs
(1200 by default; all 300 for n = 64); cell accuracy on the same sample is printed next to
results.json's value on the full test split, to show the sample is representative.

With --by-start it scores instead how accuracy depends on where in a run the input world comes
from: all 300 test runs from generation t = 0 (the random start), 8, 16 and 32, for n = 2, 4, 8.

Usage:  python experiments/evaluate_cnn.py [dataset folder] [--pairs 1200] [--by-start]
Writes experiments/nn/runs/changed-cells.json (or by-start.json); needs the dataset (DATASET.md
section 1).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

try:  # run as a script: this folder is on the path
    import cellab_dataset as cd
except ImportError:  # imported as experiments.evaluate_cnn
    from experiments import cellab_dataset as cd

from cellab.neural import AUTOMATA, HORIZONS, load_model, predict

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments" / "nn" / "runs"
OUT = RUNS / "changed-cells.json"
BY_START = RUNS / "by-start.json"
START_GENERATIONS = (0, 8, 16, 32)
BY_START_HORIZONS = (2, 4, 8)


def scores(x: np.ndarray, y: np.ndarray, pred: np.ndarray) -> dict:
    changed = x != y
    right = pred == y
    return {
        "pairs": len(x),
        "cell_accuracy": round(float(right.mean()), 4),
        "grid_exact": round(float(right.reshape(len(x), -1).all(axis=1).mean()), 4),
        "changed_share": round(float(changed.mean()), 4),
        "changed_cell_accuracy": round(float(right[changed].mean()), 4) if changed.any() else None,
    }


def _predict(automaton_id: str, n: int, x: np.ndarray) -> np.ndarray:
    model = load_model(automaton_id, n)
    return np.concatenate([predict(model, b) for b in np.array_split(x, max(1, len(x) // 256))])


def by_start(folder) -> list[dict]:
    rows = []
    for spec in AUTOMATA:
        data = cd.load(folder, spec.id)
        for n in BY_START_HORIZONS:
            for t in START_GENERATIONS:
                x, y = cd.pairs(data, n, "test", t=t)
                rows.append(
                    {"automaton": spec.id, "n": n, "t": t} | scores(x, y, _predict(spec.id, n, x))
                )
            print(
                f"{spec.id:15} n={n:<2} cells right from generation "
                + ", ".join(
                    f"{r['t']}: {r['cell_accuracy']:.3f}" for r in rows[-len(START_GENERATIONS) :]
                ),
                flush=True,
            )
    return rows


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {path.relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folder", nargs="?", default=ROOT / "data" / "datasets" / "cellab-d3")
    parser.add_argument("--pairs", type=int, default=1200)
    parser.add_argument("--by-start", action="store_true", help="accuracy by start generation")
    args = parser.parse_args(argv)
    if args.by_start:
        rows = by_start(args.folder)
        _write(
            BY_START,
            {
                "split": "test",
                "sample": "all test runs, one pair per run from generation t",
                "engine": "cellab.neural (NumPy forward pass of the committed weights)",
                "results": rows,
            },
        )
        return
    rows = []
    for spec in AUTOMATA:
        data = cd.load(args.folder, spec.id)
        full = {
            r["n"]: r
            for r in json.loads((RUNS / spec.id / "results.json").read_text(encoding="utf-8"))[
                "results"
            ]
            if r["automaton"] == spec.id and r["model"] == "cnn"
        }
        for n in HORIZONS:
            started = time.perf_counter()
            x, y = cd.pairs(data, n, "test", max_pairs=args.pairs, seed=0)
            # the majority baseline as in baselines.py: the most common training target state
            _, y_train = cd.pairs(data, n, "train", max_pairs=20_000)
            majority = int(np.bincount(y_train.ravel(), minlength=data.n_states).argmax())
            changed = x != y
            row = {"automaton": spec.id, "model": "cnn", "n": n} | scores(
                x, y, _predict(spec.id, n, x)
            )
            row["majority_changed_cell_accuracy"] = (
                round(float((y[changed] == majority).mean()), 4) if changed.any() else None
            )
            rows.append(row)
            print(
                f"{spec.id:15} n={n:<3} changed cells {row['changed_share']:.3f} "
                f"-> CNN right on {row['changed_cell_accuracy']} "
                f"(majority {row['majority_changed_cell_accuracy']}) "
                f"| cells {row['cell_accuracy']} "
                f"(full test split {full[n]['cell_accuracy']}) "
                f"[{time.perf_counter() - started:.0f} s]",
                flush=True,
            )
    _write(
        OUT,
        {
            "split": "test",
            "sample": f"up to {args.pairs} pairs per horizon, seed 0 (cellab_dataset.pairs)",
            "engine": "cellab.neural (NumPy forward pass of the committed weights)",
            "results": rows,
        },
    )


if __name__ == "__main__":
    main()
