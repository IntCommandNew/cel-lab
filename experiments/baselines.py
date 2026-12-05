"""Score trivial predictors on the dataset: the numbers a trained network has to beat.

- copy: predict that nothing changes (generation t + n = generation t);
- majority: predict the most common state (in the training targets) for every cell.

Usage:  python experiments/baselines.py [dataset folder]   (default data/datasets/cellab-d3)

Writes baselines.json into the dataset folder, in the same format as the results file the
network experiment hands back (see "What to give back" in experiments/DATASET.md), and prints a
Markdown table.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

try:  # run as a script: this folder is on the path
    import cellab_dataset as cd
except ImportError:  # imported as experiments.baselines (tests)
    from experiments import cellab_dataset as cd

HORIZONS = (1, 2, 4, 8, 16, 32, 64)
ROOT = Path(__file__).resolve().parents[1]


def scores(pred: np.ndarray, target: np.ndarray) -> dict:
    same = pred == target
    return {
        "cell_accuracy": round(float(same.mean()), 4),
        "grid_exact": round(float(same.reshape(len(same), -1).all(axis=1).mean()), 4),
    }


def run(folder: Path, horizons=HORIZONS, split: str = "test") -> dict:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for automaton in cd.list_automata(folder):
        data = cd.load(folder, automaton)
        for n in (h for h in horizons if h <= data.steps):
            X, Y = cd.pairs(data, n, split)
            _, Y_train = cd.pairs(data, n, "train", max_pairs=20_000)
            majority = int(np.bincount(Y_train.ravel(), minlength=data.n_states).argmax())
            for model, pred in (("copy", X), ("majority", np.full_like(Y, majority))):
                rows.append(
                    {"automaton": automaton, "model": model, "n": n, "pairs": len(X)}
                    | scores(pred, Y)
                )
    return {
        "dataset": {k: manifest[k] for k in ("format_version", "base_seed", "created", "steps")},
        "split": split,
        "models": {
            "copy": {"description": "generation t + n predicted to equal generation t"},
            "majority": {"description": "every cell predicted as the most common training target"},
        },
        "results": rows,
    }


def markdown(report: dict) -> str:
    lines = [
        "| Automaton | n | copy: cells | copy: grids | majority: cells | majority: grids |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    by_key = {(r["automaton"], r["n"], r["model"]): r for r in report["results"]}
    for automaton, n in dict.fromkeys((r["automaton"], r["n"]) for r in report["results"]):
        c, m = by_key[automaton, n, "copy"], by_key[automaton, n, "majority"]
        lines.append(
            f"| {automaton} | {n} | {c['cell_accuracy']:.3f} | {c['grid_exact']:.3f} "
            f"| {m['cell_accuracy']:.3f} | {m['grid_exact']:.3f} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "folder", type=Path, nargs="?", default=ROOT / "data" / "datasets" / "cellab-d3"
    )
    args = parser.parse_args(argv)
    report = run(args.folder)
    text = json.dumps(report, indent=2) + "\n"
    (args.folder / "baselines.json").write_text(text, encoding="utf-8", newline="\n")
    print(markdown(report))


if __name__ == "__main__":
    main()
