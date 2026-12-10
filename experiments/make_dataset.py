"""Build the Deliverable 3 dataset: seeded trajectories of several cellular automata.

For every automaton, `runs` random initial worlds are simulated for `steps` generations with the
CelLab engine; every generation is stored, so any pair (generation t, generation t + n) can be
taken from the files. Each run is also followed (without storing grids) for up to `qa_limit`
generations to find when it becomes stable or starts repeating: the question/answer labels.

Usage (from the repository root, in the activated virtual environment):

    python experiments/make_dataset.py              # full dataset -> data/datasets/cellab-d3
    python experiments/make_dataset.py --runs 30 --steps 16 --out experiments/sample

Same arguments, same files: the whole dataset is reproducible from the base seed. The format is
documented in experiments/DATASET.md, which is copied into the output folder as README.md.
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import hashlib
import json
import shutil
import sys
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cellab.engine import random_world, step
from cellab.model import Automaton, Grid, automaton_to_dict, load_definition, validate

ROOT = Path(__file__).resolve().parents[1]
FORMAT_VERSION = 1
SPLITS = ("train", "val", "test")
SPLIT_SHARES = (0.8, 0.1, 0.1)
SPLIT_KEY = 2**32 - 1  # seed key of the split shuffle; run keys are 0, 1, 2, ...

# Only deterministic automata: the state after n steps is then a function of the start, which is
# what the network has to learn. "density" is the range of the share of non-default cells at
# generation 0; "split" says how that share is divided between the non-default states:
# "equal" or "random" (random proportions per run, so worlds differ in mix too).
AUTOMATA = [
    {
        "id": "game-of-life",
        "source": "src/cellab/presets/game-of-life.json",
        "size": (32, 32),
        "density": (0.05, 0.6),
        "split": "equal",
    },
    {
        "id": "brians-brain",
        "source": "src/cellab/presets/brians-brain.json",
        "size": (32, 32),
        "density": (0.05, 0.5),
        "split": "random",
    },
    {
        "id": "cyclic-4",
        "source": "src/cellab/presets/cyclic-4.json",
        "size": (32, 32),
        # the four states need similar shares: a world dominated by one state freezes at once
        "density": (0.7, 0.8),
        "split": "equal",
    },
    {
        "id": "voter",
        "source": "src/cellab/presets/voter.json",
        "size": (32, 32),
        "density": (0.3, 0.7),
        "split": "equal",
    },
    {
        "id": "crystal-growth",
        "source": "src/cellab/presets/crystal-growth.json",
        "size": (32, 32),
        "density": (0.005, 0.05),
        "split": "equal",
    },
    {
        "id": "rule-30",
        "source": "src/cellab/presets/rule-30.json",
        "size": (1, 128),
        "density": (0.1, 0.9),
        "split": "equal",
    },
]
AUTOMATON_IDS = [spec["id"] for spec in AUTOMATA]


def dataset_automaton(spec: dict) -> Automaton:
    """The definition used for the dataset: the source one on a wrap-around grid of spec size."""
    result = load_definition(ROOT / spec["source"])
    if not result.ok:
        raise ValueError(f"{spec['source']}: {'; '.join(map(str, result.errors))}")
    height, width = spec["size"]
    # every run starts from its own random world, so the definition's suggested start is dropped
    automaton = dataclasses.replace(
        result.automaton, grid=Grid(width, height, "wrap"), initial_world=None
    )
    check = validate(automaton_to_dict(automaton))  # the resized definition must still be valid
    if not check.ok:
        raise ValueError(f"{spec['id']}: {'; '.join(map(str, check.errors))}")
    return check.automaton


def _seed_sequence(base_seed: int, automaton_id: str, *keys: int) -> np.random.SeedSequence:
    # crc32 of the id (not its position in AUTOMATA), so adding an automaton changes nothing else
    return np.random.SeedSequence([base_seed, zlib.crc32(automaton_id.encode()), *keys])


def start_probabilities(
    automaton: Automaton, spec: dict, rng: np.random.Generator
) -> dict[str, float]:
    """Share of each non-default state at generation 0 (rounded, so the app can reuse them)."""
    others = [s for s in automaton.state_names if s != automaton.default_state]
    low, high = spec["density"]
    density = rng.uniform(low, high)
    if spec["split"] == "random":
        parts = rng.dirichlet(np.ones(len(others))) * density
    else:
        parts = np.full(len(others), density / len(others))
    return {name: round(float(p), 3) for name, p in zip(others, parts, strict=True)}


def find_cycle(automaton: Automaton, trajectory: np.ndarray, limit: int) -> tuple[int, int]:
    """(first generation of the cycle, period), or (-1, -1) if no generation repeats within
    `limit` generations. A stable world is a cycle of period 1. Grids are compared exactly
    (their bytes are the dictionary keys), so there are no hash collisions."""
    seen: dict[bytes, int] = {}
    grid = trajectory[0]
    for g in range(limit + 1):
        grid = trajectory[g] if g < len(trajectory) else step(automaton, grid)
        key = grid.tobytes()
        if key in seen:
            return seen[key], g - seen[key]
        seen[key] = g
    return -1, -1


def build_automaton(spec: dict, runs: int, steps: int, qa_limit: int, base_seed: int) -> dict:
    """Simulate all runs of one automaton; returns its arrays and metadata (not yet saved)."""
    automaton = dataset_automaton(spec)
    height, width = spec["size"]
    n_states = len(automaton.states)
    trajectories = np.empty((runs, steps + 1, height, width), dtype=np.uint8)
    pop_dtype = np.uint16 if height * width < 2**16 else np.uint32
    populations = np.empty((runs, steps + 1, n_states), dtype=pop_dtype)
    seeds = np.empty(runs, dtype=np.uint32)
    probabilities = np.empty((runs, n_states), dtype=np.float32)
    cycle_start = np.empty(runs, dtype=np.int32)
    cycle_period = np.empty(runs, dtype=np.int32)
    starts: set[bytes] = set()
    duplicates_skipped = 0

    for i in range(runs):
        attempt = 0
        while True:  # a repeated initial world would leak between splits: draw another one
            seq = _seed_sequence(base_seed, spec["id"], i, attempt)
            rng = np.random.default_rng(seq)
            probs = start_probabilities(automaton, spec, rng)
            seed = int(seq.generate_state(1, dtype=np.uint32)[0])
            grid = random_world(automaton, probs, seed)
            if grid.tobytes() not in starts:
                break
            attempt += 1
            duplicates_skipped += 1
        starts.add(grid.tobytes())
        trajectories[i, 0] = grid
        for t in range(1, steps + 1):
            grid = step(automaton, grid)
            trajectories[i, t] = grid
        populations[i] = np.stack(
            [np.bincount(g.ravel(), minlength=n_states) for g in trajectories[i]]
        )
        seeds[i] = seed
        probabilities[i] = [probs.get(name, 0.0) for name in automaton.state_names]
        default = automaton.state_index(automaton.default_state)
        probabilities[i, default] = round(1.0 - float(sum(probs.values())), 3)
        cycle_start[i], cycle_period[i] = find_cycle(automaton, trajectories[i], qa_limit)

    split = assign_splits(runs, base_seed, spec["id"])
    return {
        "spec": spec,
        "automaton": automaton,
        "arrays": {
            "trajectories": trajectories,
            "populations": populations,
            "seed": seeds,
            "start_probabilities": probabilities,
            "split": split,
            "cycle_start": cycle_start,
            "cycle_period": cycle_period,
        },
        "duplicates_skipped": duplicates_skipped,
    }


def assign_splits(runs: int, base_seed: int, automaton_id: str) -> np.ndarray:
    """0 = train, 1 = val, 2 = test, per run (never per pair, so no world is in two splits)."""
    rng = np.random.default_rng(_seed_sequence(base_seed, automaton_id, SPLIT_KEY))
    order = rng.permutation(runs)
    split = np.zeros(runs, dtype=np.uint8)
    n_train = round(runs * SPLIT_SHARES[0])
    n_val = round(runs * SPLIT_SHARES[1])
    split[order[n_train : n_train + n_val]] = 1
    split[order[n_train + n_val :]] = 2
    return split


def summary(arrays: dict, steps: int, qa_limit: int) -> dict:
    start, period = arrays["cycle_start"], arrays["cycle_period"]
    found = start >= 0
    in_steps = found & (start + period <= steps)
    periods, counts = np.unique(period[found], return_counts=True)
    return {
        "runs_per_split": {n: int((arrays["split"] == k).sum()) for k, n in enumerate(SPLITS)},
        "share_stable_within_limit": round(float((period == 1).mean()), 4),
        "share_cycling_within_limit": round(float(found.mean()), 4),
        "share_repeating_within_stored_steps": round(float(in_steps.mean()), 4),
        "median_cycle_start": float(np.median(start[found])) if found.any() else None,
        "cycle_periods": {str(int(p)): int(c) for p, c in zip(periods, counts, strict=True)},
        "qa_limit": qa_limit,
    }


def write_json(path: Path, data: object) -> None:
    # newline="\n": the same bytes on every OS (Windows would otherwise write "\r\n")
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def save_automaton(result: dict, out: Path, steps: int, qa_limit: int) -> dict:
    """Write <id>.npz and <id>.json; return this automaton's manifest entry."""
    spec, automaton, arrays = result["spec"], result["automaton"], result["arrays"]
    npz = out / f"{spec['id']}.npz"
    np.savez_compressed(npz, **arrays)
    definition = automaton_to_dict(automaton)
    write_json(out / f"{spec['id']}.json", definition)
    height, width = spec["size"]
    return {
        "id": spec["id"],
        "name": automaton.name,
        "file": npz.name,
        "definition_file": f"{spec['id']}.json",
        "states": list(automaton.state_names),
        "colors": [s.color for s in automaton.states],
        "default_state": automaton.default_state,
        "neighborhood": dataclasses.asdict(automaton.neighborhood),
        "boundary": "wrap",
        "height": height,
        "width": width,
        "trajectories_shape": list(arrays["trajectories"].shape),
        "start": {
            "non_default_share": list(spec["density"]),
            "split_between_states": spec["split"],
        },
        "duplicate_starts_redrawn": result["duplicates_skipped"],
        "summary": summary(arrays, steps, qa_limit),
        "sha256": _sha256(npz),
    }


def write_runs_csv(out: Path, results: list[dict]) -> None:
    """One row per run: the question/answer table, readable without NumPy."""
    with (out / "runs.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")  # the default is "\r\n"
        writer.writerow(
            [
                "automaton", "run", "split", "seed", "start_probabilities",
                "stabilises", "cycle_start", "cycle_period",
                "non_default_cells_start", "non_default_cells_end",
            ]
        )  # fmt: skip
        for result in results:
            a, arr = result["automaton"], result["arrays"]
            default = a.state_index(a.default_state)
            cells = a.grid.width * a.grid.height
            for i in range(len(arr["seed"])):
                probs = ";".join(
                    f"{name}={p:.3f}"
                    for name, p in zip(a.state_names, arr["start_probabilities"][i], strict=True)
                )
                pops = arr["populations"][i]
                writer.writerow(
                    [
                        result["spec"]["id"], i, SPLITS[arr["split"][i]], int(arr["seed"][i]),
                        probs,
                        "yes" if arr["cycle_period"][i] == 1 else "no",
                        int(arr["cycle_start"][i]), int(arr["cycle_period"][i]),
                        cells - int(pops[0, default]), cells - int(pops[-1, default]),
                    ]
                )  # fmt: skip


def build(
    out: Path,
    ids: list[str] | None = None,
    runs: int = 3000,
    steps: int = 64,
    qa_limit: int = 512,
    seed: int = 2026,
    jobs: int = 1,
    command: str = "",
) -> dict:
    """Generate the dataset into `out` (created, existing files of the same names replaced)."""
    if steps < 1 or runs < 1:
        raise ValueError("runs and steps must be at least 1")
    qa_limit = max(qa_limit, steps)
    specs = [s for s in AUTOMATA if ids is None or s["id"] in ids]
    unknown = set(ids or []) - set(AUTOMATON_IDS)
    if unknown:
        raise ValueError(f"Unknown automata: {', '.join(sorted(unknown))}. Known: {AUTOMATON_IDS}")
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    args = [(spec, runs, steps, qa_limit, seed) for spec in specs]
    if jobs > 1 and len(specs) > 1:
        with ProcessPoolExecutor(max_workers=min(jobs, len(specs))) as pool:
            results = list(pool.map(build_automaton, *zip(*args, strict=True)))
    else:
        results = [build_automaton(*a) for a in args]
    entries = [save_automaton(r, out, steps, qa_limit) for r in results]
    write_runs_csv(out, results)
    manifest = {
        "name": "CelLab cellular automata trajectories",
        "format_version": FORMAT_VERSION,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "generator": "experiments/make_dataset.py",
        "command": command,
        "base_seed": seed,
        "runs_per_automaton": runs,
        "steps": steps,
        "qa_limit": qa_limit,
        "splits": list(SPLITS),
        "split_shares": list(SPLIT_SHARES),
        "seconds_to_build": round(time.perf_counter() - started, 1),
        "automata": entries,
    }
    write_json(out / "manifest.json", manifest)
    card = Path(__file__).with_name("DATASET.md")
    if card.is_file():
        shutil.copyfile(card, out / "README.md")
    return manifest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "datasets" / "cellab-d3")
    parser.add_argument("--automata", nargs="+", choices=AUTOMATON_IDS, help="default: all")
    parser.add_argument("--runs", type=int, default=3000, help="runs per automaton")
    parser.add_argument("--steps", type=int, default=64, help="stored generations after the start")
    parser.add_argument("--qa-limit", type=int, default=512, help="generations searched for cycles")
    parser.add_argument("--seed", type=int, default=2026, help="base seed of the whole dataset")
    parser.add_argument("--jobs", type=int, default=4, help="automata built in parallel")
    args = parser.parse_args(argv)
    given = sys.argv[1:] if argv is None else argv
    command = "python experiments/make_dataset.py " + " ".join(given)
    manifest = build(
        args.out, args.automata, args.runs, args.steps, args.qa_limit, args.seed, args.jobs,
        command.strip(),
    )  # fmt: skip
    print(f"Dataset written to {args.out} in {manifest['seconds_to_build']} s")
    for entry in manifest["automata"]:
        s = entry["summary"]
        print(
            f"  {entry['id']:<15} {entry['trajectories_shape']}"
            f"  stable {s['share_stable_within_limit']:.0%}"
            f"  cycling {s['share_cycling_within_limit']:.0%}  periods {s['cycle_periods']}"
        )


if __name__ == "__main__":
    main()
