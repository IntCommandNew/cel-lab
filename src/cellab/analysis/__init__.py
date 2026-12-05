"""Analysis questions: state after N, stability, pattern occurrence, cell counts, cycles.

Every question returns an `Answer` with a status (confirmed / not found within the limit / not
applicable). Questions never change the run they are asked about: generations after its last one
come from a private continuation (see `walk`).
"""

from cellab.analysis.answer import (
    DEFAULT_LIMIT,
    QUESTIONS,
    STATUSES,
    AnalysisError,
    Answer,
)
from cellab.analysis.cycles import Cycle, cycle_answer, find_cycle, stable_answer
from cellab.analysis.pattern import find_pattern, match_positions
from cellab.analysis.state import count_cells, state_after
from cellab.analysis.walk import grid_at, walk

__all__ = [
    "DEFAULT_LIMIT",
    "QUESTIONS",
    "STATUSES",
    "AnalysisError",
    "Answer",
    "Cycle",
    "count_cells",
    "cycle_answer",
    "find_cycle",
    "find_pattern",
    "grid_at",
    "match_positions",
    "stable_answer",
    "state_after",
    "walk",
]
