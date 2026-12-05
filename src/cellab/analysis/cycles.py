"""Questions 2 and 5: when is the world stable, and does it enter a cycle?

A finite deterministic automaton always repeats a world eventually; the first repeat gives the
cycle's start (mu, the generations before it are the transient) and its period (lambda). A stable
world is a cycle of period 1. Repeats are found with a table of grid hashes and then confirmed by
comparing the grids themselves.

With random rules a repeated world proves nothing (the next step may differ), so both questions
are not applicable; a repeat seen in the recorded generations is mentioned as an observation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from cellab.analysis.answer import DEFAULT_LIMIT, Answer, check_limit, plural
from cellab.analysis.walk import grid_at, hashes
from cellab.engine import Run


@dataclass(frozen=True)
class Cycle:
    start: int  # first generation of the cycle (mu)
    period: int  # lambda; 1 means stable

    @property
    def seen_at(self) -> int:
        """The generation where the repeat is first seen."""
        return self.start + self.period


def search_limit(run: Run, limit: int) -> int:
    """Generations already computed are always searched, even past the limit."""
    check_limit(limit)
    return max(limit, run.last_generation)


def find_cycle(run: Run, limit: int = DEFAULT_LIMIT) -> Cycle | None:
    """The first repeat among generations 0..max(limit, last), or None. Deterministic runs only."""
    upto = search_limit(run, limit)
    seen: dict[str, list[int]] = {}
    for g, h in hashes(run, upto):
        for earlier in seen.get(h, ()):
            if np.array_equal(grid_at(run, earlier), grid_at(run, g)):
                return Cycle(earlier, g - earlier)
        seen.setdefault(h, []).append(g)  # several entries only after a hash collision
    return None


def _observed_repeat(run: Run) -> tuple[int, int] | None:
    """(earlier, later) for the first repeated hash among the run's recorded generations."""
    seen: dict[str, int] = {}
    for g, h in enumerate(run.hashes):
        if h in seen:
            return seen[h], g
        seen[h] = g
    return None


def _random_rules_text(run: Run, question: str) -> tuple[str, dict | None]:
    text = (
        f"This automaton has random rules, so a repeated world does not mean {question}: "
        "the next step can be different."
    )
    repeat = _observed_repeat(run)
    if repeat is None:
        return text, None
    earlier, later = repeat
    text += f" In this seeded run, generation {later:,} was the same as generation {earlier:,}."
    return text, {"earlier": earlier, "later": later}


def cycle_answer(run: Run, limit: int = DEFAULT_LIMIT) -> Answer:
    """Question 5: does the simulation enter a cycle?"""
    params = {"limit": limit}
    if not run.is_deterministic:
        text, observed = _random_rules_text(run, "a cycle")
        return Answer("cycle", "not_applicable", text, value=observed, params=params, observed=True)
    upto = search_limit(run, limit)
    cycle = find_cycle(run, limit)
    if cycle is None:
        return Answer(
            "cycle",
            "not_found",
            f"No world repeated within the first {upto:,} generations. Every finite automaton "
            "with fixed rules repeats eventually, so a longer search may still find one.",
            limit=upto,
            params=params,
        )
    if cycle.period == 1:
        text = (
            f"Yes, from generation {cycle.start:,} the world no longer changes "
            "(a cycle of period 1)."
        )
    else:
        text = (
            f"Yes, from generation {cycle.start:,} the world repeats every "
            f"{plural(cycle.period, 'generation')}."
        )
    return Answer(
        "cycle",
        "confirmed",
        text,
        value={"start": cycle.start, "period": cycle.period},
        generation=cycle.start,
        limit=upto,
        params=params,
    )


def stable_answer(run: Run, limit: int = DEFAULT_LIMIT) -> Answer:
    """Question 2: when does the system reach a stable state (no further changes)?"""
    params = {"limit": limit}
    if not run.is_deterministic:
        text, observed = _random_rules_text(run, "a stable state")
        return Answer(
            "stable", "not_applicable", text, value=observed, params=params, observed=True
        )
    upto = search_limit(run, limit)
    cycle = find_cycle(run, limit)
    if cycle is None:
        return Answer(
            "stable",
            "not_found",
            f"The world was still changing after {upto:,} generations, and no earlier world "
            "repeated.",
            limit=upto,
            params=params,
        )
    if cycle.period == 1:
        return Answer(
            "stable",
            "confirmed",
            f"The world is stable from generation {cycle.start:,}: it no longer changes.",
            value=True,
            generation=cycle.start,
            limit=upto,
            params=params,
        )
    return Answer(
        "stable",
        "confirmed",
        f"Never: from generation {cycle.start:,} the world repeats every "
        f"{plural(cycle.period, 'generation')}, so it keeps changing.",
        value=False,
        generation=cycle.start,
        limit=upto,
        params=params,
    )
