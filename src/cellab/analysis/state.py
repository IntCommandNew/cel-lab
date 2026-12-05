"""Questions 1 and 4: the state after N generations, and how many cells of a type it has.

Inside the run, a generation comes from the run (stored or recomputed) and cell counts come from
the populations recorded for every generation, so they need no grid at all. After the run, a
deterministic automaton first looks for a cycle: once the world repeats, generation N equals
generation mu + (N - mu) mod lambda, so even a very large N costs no more than the cycle search.
Without a cycle (or with random rules) N is simulated, up to the search limit.
"""

from __future__ import annotations

import numpy as np

from cellab.analysis.answer import (
    DEFAULT_LIMIT,
    AnalysisError,
    Answer,
    check_generation,
    check_limit,
)
from cellab.analysis.cycles import find_cycle
from cellab.analysis.walk import grid_at
from cellab.engine import Run, SimulationError


def _counts(run: Run, counts: np.ndarray) -> dict[str, int]:
    return {name: int(c) for name, c in zip(run.automaton.state_names, counts, strict=True)}


def _resolve(run: Run, n: int, limit: int) -> tuple[np.ndarray | None, int | None, str | None]:
    """(grid of generation n, the generation it was taken from, why not) - one of grid/why."""
    if n <= run.last_generation:
        try:
            return run.generation(n), n, None
        except SimulationError as exc:
            return None, None, str(exc)
    if run.is_deterministic:
        cycle = find_cycle(run, min(n, limit))
        if cycle is not None:
            same_as = cycle.start + (n - cycle.start) % cycle.period
            return grid_at(run, same_as), same_as, None
    if n <= max(limit, run.last_generation):
        return grid_at(run, n), n, None
    why = (
        f"Generation {n:,} is past the search limit of {limit:,} generations"
        + (", and no repeat was found before it" if run.is_deterministic else "")
        + ". Raise the limit to compute it."
    )
    return None, None, why


def state_after(run: Run, n: int, limit: int = DEFAULT_LIMIT) -> Answer:
    """Question 1: what is the state after N generations? The grid is in `answer.grid`."""
    check_generation(n)
    check_limit(limit)
    params = {"n": n, "limit": limit}
    observed = not run.is_deterministic
    grid, same_as, why = _resolve(run, n, limit)
    if grid is None:
        status = "not_applicable" if n <= run.last_generation else "not_found"
        found_limit = None if status == "not_applicable" else limit
        return Answer("state_after", status, why, limit=found_limit, params=params)
    counts = _counts(run, np.bincount(grid.ravel(), minlength=len(run.automaton.states)))
    text = f"Generation {n:,}: " + ", ".join(f"{c:,} {name}" for name, c in counts.items()) + "."
    value = {"counts": counts}
    if same_as != n:
        text += (
            f" The world repeats, so generation {n:,} is the same as generation {same_as:,}, "
            "which was computed instead."
        )
        value["same_as"] = same_as
    if observed:
        text += " The automaton has random rules: this is one possible outcome (this seed)."
    return Answer(
        "state_after",
        "confirmed",
        text,
        value=value,
        generation=n,
        params=params,
        observed=observed,
        grid=grid,
    )


def count_cells(run: Run, n: int, state: str, limit: int = DEFAULT_LIMIT) -> Answer:
    """Question 4: how many cells of type `state` exist after N generations?"""
    check_generation(n)
    check_limit(limit)
    names = run.automaton.state_names
    if state not in names:
        raise AnalysisError(f"Unknown state '{state}'. The states are: {', '.join(names)}.")
    params = {"n": n, "state": state, "limit": limit}
    observed = not run.is_deterministic
    index = names.index(state)
    if n <= run.last_generation:
        count, grid = int(run.populations[n][index]), None
    else:
        grid, _, why = _resolve(run, n, limit)
        if grid is None:
            return Answer("count", "not_found", why, limit=limit, params=params)
        count = int(np.count_nonzero(grid == index))
    total = run.automaton.grid.width * run.automaton.grid.height
    text = f"Generation {n:,} has {count:,} cells in state '{state}' (of {total:,})."
    if observed:
        text += " The automaton has random rules: this is one possible outcome (this seed)."
    return Answer(
        "count",
        "confirmed",
        text,
        value=count,
        generation=n,
        params=params,
        observed=observed,
        grid=grid,
    )
