"""The answer every analysis question returns (docs/DESIGN.md, section 7)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from cellab.engine.simulate import MAX_GENERATIONS

QUESTIONS = ("state_after", "stable", "pattern", "count", "cycle")
STATUSES = ("confirmed", "not_found", "not_applicable")
DEFAULT_LIMIT = 10_000  # highest generation a search looks at, unless the run is already longer


class AnalysisError(ValueError):
    """A question that cannot be asked as given (bad N, unknown state, bad limit...)."""


@dataclass(frozen=True)
class Answer:
    question: str  # one of QUESTIONS
    status: str  # one of STATUSES
    text: str  # one plain-English sentence or two, shown as is
    value: object = None  # JSON-friendly result: bool, int, dict or None
    generation: int | None = None  # the generation the answer points to, if any
    limit: int | None = None  # highest generation searched, for searches
    params: dict = field(default_factory=dict)  # the question's inputs
    observed: bool = False  # random rules: holds for this seeded run only
    grid: np.ndarray | None = field(default=None, compare=False, repr=False)  # not saved

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "status": self.status,
            "text": self.text,
            "value": self.value,
            "generation": self.generation,
            "limit": self.limit,
            "params": self.params,
            "observed": self.observed,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Answer:
        return cls(
            question=data["question"],
            status=data["status"],
            text=data["text"],
            value=data.get("value"),
            generation=data.get("generation"),
            limit=data.get("limit"),
            params=data.get("params") or {},
            observed=bool(data.get("observed", False)),
        )


def check_limit(limit: int) -> None:
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 0:
        raise AnalysisError("The search limit must be a whole number, 0 or more.")
    if limit > MAX_GENERATIONS:
        raise AnalysisError(f"The search limit can be at most {MAX_GENERATIONS:,} generations.")


def check_generation(n: int) -> None:
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise AnalysisError("The generation must be a whole number, 0 or more.")


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}" if n == 1 else f"{n:,} {word}s"
