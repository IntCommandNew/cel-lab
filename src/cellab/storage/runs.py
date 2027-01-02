"""Saving, loading and listing runs (docs/DESIGN.md, section 8).

A run is a folder:

    data/runs/2026-11-06_093012_game-of-life/
    |-- definition.json   the validated automaton definition
    |-- experiment.json   settings, initial-world source, generations, random state, timings
    `-- history.npz       stored generations, their indices, hashes and populations

`experiment.json` also keeps the answers to the analysis questions asked about the run
(`"analyses"`, oldest first). Folders saved before answers existed load with none.

Everything needed to browse the run, recompute missing generations (deterministic automata) or
continue it exactly where it stopped is in the folder.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cellab.analysis.answer import QUESTIONS, STATUSES, Answer
from cellab.engine.simulate import Run, RunSettings, check_settings
from cellab.engine.world import WorldError, check_world
from cellab.model import automaton_to_dict, validate

FORMAT_VERSION = 1
DEFAULT_ROOT = Path("data") / "runs"
DEFINITION = "definition.json"
EXPERIMENT = "experiment.json"
HISTORY = "history.npz"
FILES = (DEFINITION, EXPERIMENT, HISTORY)
PART = "part-"  # files being written; they get their real names when all are complete
MAX_SLUG = 60


class StorageError(Exception):
    pass


def _slug(name: str) -> str:
    """The name as part of a folder's name; short, as Windows limits the length of a path."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower())[:MAX_SLUG].strip("-") or "run"


def new_run_folder(name: str, root: str | Path = DEFAULT_ROOT) -> Path:
    """A folder path that does not exist yet: <root>/<date>_<time>_<slug>."""
    stamp = dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    base = Path(root) / f"{stamp}_{_slug(name)}"
    path, n = base, 2
    while path.exists():
        path = base.with_name(f"{base.name}-{n}")
        n += 1
    return path


def save_run(run: Run, folder: str | Path | None = None, root: str | Path = DEFAULT_ROOT) -> Path:
    """Write the run to `folder` (created or overwritten) or to a new folder under `root`. The
    files already there are replaced only once the new ones are complete."""
    folder = Path(folder) if folder else new_run_folder(run.automaton.name, root)
    generations = run.stored_generations
    experiment = {
        "format_version": FORMAT_VERSION,
        "created": run.meta.get("created") or dt.datetime.now().isoformat(timespec="seconds"),
        "saved": dt.datetime.now().isoformat(timespec="seconds"),
        "settings": {
            "history": run.settings.history,
            "every": run.settings.every,
            "seed": run.settings.seed,
        },
        "world_source": run.world_source,
        "last_generation": run.last_generation,
        "stored_generations": len(generations),
        "elapsed_seconds": round(run.elapsed, 4),
        "rng_state": None if run.rng is None else run.rng.bit_generator.state,
        "analyses": [a.to_dict() for a in run.analyses],
    }
    is_new = not folder.exists()
    replaced: dict[Path, bytes | None] = {}  # the small files as they were
    folder.mkdir(parents=True, exist_ok=True)
    try:
        (folder / (PART + DEFINITION)).write_text(
            json.dumps(automaton_to_dict(run.automaton), indent=2) + "\n", encoding="utf-8"
        )
        (folder / (PART + EXPERIMENT)).write_text(
            json.dumps(experiment, indent=2) + "\n", encoding="utf-8"
        )
        np.savez_compressed(
            folder / (PART + HISTORY),
            generations=np.array(generations, dtype=np.int64),
            grids=np.stack([run.stored[g] for g in generations]),
            current=run.current,
            hashes=np.array(run.hashes),
            populations=run.population_table(),
        )
        # The history goes last: it is the file another program may have open (on Windows it can
        # not be replaced then), and the small ones are easily put back.
        for name in FILES:
            path = folder / name
            before = path.read_bytes() if name != HISTORY and path.exists() else None
            (folder / (PART + name)).replace(path)
            replaced[path] = before
    except BaseException:
        for path, before in replaced.items():
            if before is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(before)
        for name in FILES:
            (folder / (PART + name)).unlink(missing_ok=True)
        if is_new and not any(folder.iterdir()):
            folder.rmdir()
        raise
    run.meta["folder"] = str(folder)
    run.meta.setdefault("created", experiment["created"])
    return folder


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StorageError(
            f"{path.parent.name} is not a complete run: {path.name} is missing."
        ) from exc
    except json.JSONDecodeError as exc:
        raise StorageError(f"{path} is damaged: {exc.msg} (line {exc.lineno}).") from exc


def _load_analyses(folder: Path, entries: object) -> list[Answer]:
    """The saved answers; a damaged entry makes the whole run unreadable rather than lost."""
    if entries is None:
        return []
    damaged = StorageError(f"{folder / EXPERIMENT} is damaged: its saved answers are not readable.")
    if not isinstance(entries, list):
        raise damaged
    answers = []
    for entry in entries:
        try:
            answer = Answer.from_dict(entry)
        except (KeyError, TypeError, AttributeError) as exc:
            raise damaged from exc
        if answer.question not in QUESTIONS or answer.status not in STATUSES:
            raise damaged
        answers.append(answer)
    return answers


def load_run(folder: str | Path) -> Run:
    """The saved run; StorageError when anything in its folder is missing or damaged."""
    folder = Path(folder)
    try:
        return _load_run(folder)
    except StorageError:
        raise
    except Exception as exc:  # a damaged file can fail in any way: zip, zlib, wrong types...
        raise StorageError(f"{folder.name} is damaged and cannot be read ({exc!r}).") from exc


def _check_experiment(folder: Path, experiment: dict) -> None:
    """The values that are only shown later: a wrong one would fail there, on the page."""
    source = experiment.get("world_source", {})
    elapsed = experiment.get("elapsed_seconds", 0.0)
    created = experiment.get("created")
    if not (
        isinstance(source, dict)
        and isinstance(source.get("kind", ""), str)
        and isinstance(elapsed, int | float)
        and math.isfinite(elapsed)
        and isinstance(created, str | None)
    ):
        raise StorageError(f"{folder / EXPERIMENT} is damaged: some of its values are not usable.")


def _load_run(folder: Path) -> Run:
    if not folder.is_dir():
        raise StorageError(f"There is no run folder at {folder}.")
    result = validate(_read_json(folder / DEFINITION))
    if not result.ok:
        problems = "; ".join(str(i) for i in result.errors)
        raise StorageError(f"The saved definition is not valid: {problems}")
    automaton = result.automaton
    experiment = _read_json(folder / EXPERIMENT)
    if experiment.get("format_version") != FORMAT_VERSION:
        raise StorageError(
            f"This run was saved in format {experiment.get('format_version')}; this version of "
            f"CelLab reads format {FORMAT_VERSION}."
        )
    try:
        with np.load(folder / HISTORY) as data:
            generations = [int(g) for g in data["generations"]]
            grids = data["grids"]
            current = data["current"]
            hashes = [str(h) for h in data["hashes"]]
            populations = list(data["populations"])
    except FileNotFoundError as exc:
        raise StorageError(f"{folder.name} is not a complete run: {HISTORY} is missing.") from exc
    except (OSError, KeyError, ValueError) as exc:
        raise StorageError(f"{folder / HISTORY} is damaged: {exc}") from exc

    _check_experiment(folder, experiment)
    last = experiment["last_generation"]
    counts = (last + 1, len(automaton.states))
    if (
        len(hashes) != last + 1
        or np.shape(populations) != counts
        or len(grids) != len(generations)
        or (generations[0], generations[-1]) != (0, last)
    ):
        raise StorageError(f"{folder.name} is inconsistent: its files disagree on the generations.")
    try:
        check_world(automaton, current)
        for grid in grids:
            check_world(automaton, grid)
    except WorldError as exc:
        raise StorageError(f"{folder.name} does not match its definition: {exc}") from exc

    analyses = _load_analyses(folder, experiment.get("analyses"))
    s = experiment["settings"]
    settings = RunSettings(s["history"], s["every"], s["seed"])
    check_settings(settings, automaton, 0)
    rng = None
    if experiment.get("rng_state") is not None:
        rng = np.random.default_rng()
        rng.bit_generator.state = experiment["rng_state"]
    return Run(
        automaton=automaton,
        settings=settings,
        world_source=experiment.get("world_source", {}),
        stored={g: grids[i] for i, g in enumerate(generations)},
        hashes=hashes,
        populations=populations,
        current=current,
        rng=rng,
        elapsed=experiment.get("elapsed_seconds", 0.0),
        meta={"folder": str(folder), "created": experiment.get("created")},
        analyses=analyses,
    )


@dataclass(frozen=True)
class RunInfo:
    folder: Path
    automaton: str
    last_generation: int
    stored_generations: int
    created: str


def list_runs(root: str | Path = DEFAULT_ROOT) -> list[RunInfo]:
    """Saved runs under `root`, newest first. Incomplete or damaged folders are skipped."""
    root = Path(root)
    if not root.is_dir():
        return []
    runs = []
    for folder in root.iterdir():
        try:
            definition = json.loads((folder / DEFINITION).read_text(encoding="utf-8"))
            experiment = json.loads((folder / EXPERIMENT).read_text(encoding="utf-8"))
            runs.append(
                RunInfo(
                    folder=folder,
                    automaton=str(definition.get("name", "?")),
                    last_generation=int(experiment["last_generation"]),
                    stored_generations=int(experiment["stored_generations"]),
                    created=str(experiment.get("created", "")),
                )
            )
        except (
            *(OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError),
            OverflowError,  # "last_generation": Infinity
        ):
            continue
    return sorted(runs, key=lambda r: (r.created, r.folder.name), reverse=True)


def delete_run(folder: str | Path) -> None:
    """Delete a saved run's folder. Only a folder that holds a run and nothing else is removed
    (its definition, experiment and history files), so a wrong path never deletes other data."""
    folder = Path(folder)
    if not folder.is_dir():
        raise StorageError(f"There is no saved run in {folder}.")
    names = {p.name for p in folder.iterdir()}
    if not {DEFINITION, EXPERIMENT} <= names:
        raise StorageError(f"{folder} does not look like a saved run, so it was not deleted.")
    if extra := sorted(names - {*FILES, *(PART + name for name in FILES)}):
        raise StorageError(
            f"{folder} also holds {', '.join(extra)}, so it was not deleted. Remove it by hand "
            "if you are sure."
        )
    try:
        shutil.rmtree(folder)
    except OSError as exc:
        raise StorageError(f"The run in {folder} could not be deleted: {exc}") from exc
