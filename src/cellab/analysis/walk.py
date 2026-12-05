"""Going through a run's generations without changing the run.

Generations up to the run's last one come from the run: stored grids, or grids recomputed one step
at a time from the nearest stored one (so a scan costs one step per generation, not a recompute
from the start each time). Generations after the last one come from a *private continuation*: it
starts from the run's latest grid with a copy of its random generator, so it gives exactly what
"Continue" would give, but the run itself is left as it is.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator

import numpy as np

from cellab.engine import Run, SimulationError, grid_hash, step


def _continuation(run: Run) -> tuple[np.ndarray, np.random.Generator | None]:
    return run.current, copy.deepcopy(run.rng)


def walk(
    run: Run, start: int, stop: int, skip_missing: bool = False
) -> Iterator[tuple[int, np.ndarray]]:
    """Yield (generation, grid) for start..stop (inclusive), in order.

    A generation inside the run that was not stored and cannot be recomputed (random rules)
    raises SimulationError, or is left out with `skip_missing`.
    """
    last = run.last_generation
    grid = None
    for g in range(start, min(stop, last) + 1):
        if g in run.stored:
            grid = run.stored[g]
        elif grid is not None and run.is_deterministic:
            grid = step(run.automaton, grid)
        elif skip_missing and not run.is_deterministic:
            continue
        else:
            grid = run.generation(g)
        yield g, grid
    if stop <= last:
        return
    grid, rng = _continuation(run)
    for g in range(last + 1, stop + 1):
        grid = step(run.automaton, grid, rng)
        if g >= start:
            yield g, grid


def hashes(run: Run, stop: int) -> Iterator[tuple[int, str]]:
    """Yield (generation, grid hash) for 0..stop; recorded hashes first, then the continuation."""
    last = run.last_generation
    for g in range(min(stop, last) + 1):
        yield g, run.hashes[g]
    if stop <= last:
        return
    grid, rng = _continuation(run)
    for g in range(last + 1, stop + 1):
        grid = step(run.automaton, grid, rng)
        yield g, grid_hash(grid)


def grid_at(run: Run, g: int) -> np.ndarray:
    """The grid of generation g, from the run or the private continuation."""
    for _, grid in walk(run, g, g):
        return grid
    raise SimulationError(f"Generation {g} does not exist.")  # pragma: no cover
