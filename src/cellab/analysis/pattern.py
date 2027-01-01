"""Question 3: does a particular configuration ever occur?

The configuration is given as rows of state symbols, like an initial world; `?` matches a cell of
any state. A pattern as large as the world is a whole-world match; a smaller one can be anywhere,
and on a wrapped world it can cross the edges. Optionally its rotations and reflections count too.

A deterministic world that repeats will only ever show the generations seen so far, so once the
scan reaches a repeat without a match the answer is a confirmed "never".
"""

from __future__ import annotations

import numpy as np

from cellab.analysis.answer import DEFAULT_LIMIT, AnalysisError, Answer, plural
from cellab.analysis.cycles import search_limit
from cellab.analysis.walk import grid_at, hashes, walk
from cellab.engine import WILDCARD, Run, WorldError, grid_hash, parse_pattern

ANY = "?"


def parse(run: Run, text: str, transforms: bool = False) -> np.ndarray:
    """The pattern as an int16 array (WILDCARD for `?`), checked against the run's world; with
    `transforms` it is enough that it fits when rotated."""
    if not text.strip():
        raise AnalysisError("The pattern is empty: enter at least one row of symbols.")
    try:
        pattern = parse_pattern(run.automaton, text, wildcard=ANY)
    except WorldError as exc:
        raise AnalysisError(str(exc)) from exc
    if (pattern == WILDCARD).all():
        raise AnalysisError(f"The pattern needs at least one cell that is not {ANY}.")
    h, w = pattern.shape
    height, width = run.current.shape
    fits_turned = transforms and w <= height and h <= width
    if (h > height or w > width) and not fits_turned:
        raise AnalysisError(
            f"The pattern is {w} x {h} cells but the world is only {width} x {height}."
        )
    return pattern


def variants(pattern: np.ndarray, transforms: bool) -> list[tuple[str, np.ndarray]]:
    """The pattern, plus its distinct rotations and reflections when `transforms` is set."""
    if not transforms:
        return [("", pattern)]
    turns = ("", "rotated 90 degrees anticlockwise", "rotated 180 degrees", "rotated 90 degrees")
    out: list[tuple[str, np.ndarray]] = []
    seen: set[tuple] = set()
    for mirrored in (False, True):
        base = np.fliplr(pattern) if mirrored else pattern
        for k, turn in enumerate(turns):
            v = np.ascontiguousarray(np.rot90(base, k))
            key = (v.shape, v.tobytes())
            if key in seen:
                continue
            seen.add(key)
            name = ", then ".join(p for p in ("mirrored" if mirrored else "", turn) if p)
            out.append((name, v))
    return out


def match_positions(grid: np.ndarray, pattern: np.ndarray, wrap: bool) -> np.ndarray:
    """Boolean array: True at each top-left position where the pattern matches."""
    height, width = grid.shape
    h, w = pattern.shape
    if h > height or w > width:  # a rotated pattern may not fit
        return np.zeros((0, 0), dtype=bool)
    if wrap and (h, w) != (height, width):
        padded = np.pad(grid, ((0, h - 1), (0, w - 1)), mode="wrap")
        out_h, out_w = height, width
    else:
        padded = grid
        out_h, out_w = height - h + 1, width - w + 1
    found = np.ones((out_h, out_w), dtype=bool)
    for i, j in zip(*np.nonzero(pattern != WILDCARD), strict=True):
        found &= padded[i : i + out_h, j : j + out_w] == pattern[i, j]
        if not found.any():
            break
    return found


def _position_text(run: Run, top: int, left: int) -> str:
    if run.current.shape[0] == 1:
        return f"starting at column {left + 1:,}"
    return f"with its top-left cell at row {top + 1:,}, column {left + 1:,}"


def _is_lost(run: Run, g: int) -> bool:
    """A generation that was not stored and cannot be computed again: only its hash is known."""
    return not run.is_deterministic and g <= run.last_generation and g not in run.stored


def find_pattern(
    run: Run, text: str, limit: int = DEFAULT_LIMIT, transforms: bool = False
) -> Answer:
    """Question 3: the first generation (and position) where the pattern occurs."""
    upto = search_limit(run, limit)
    pattern = parse(run, text, transforms)
    params = {"pattern": text, "transforms": transforms, "limit": limit}
    observed = not run.is_deterministic
    whole = pattern.shape == run.current.shape
    wrap = run.automaton.grid.boundary == "wrap"
    shapes = variants(pattern, transforms)
    exact = whole and len(shapes) == 1 and not (pattern == WILDCARD).any()

    seen: dict[str, int] = {}
    if exact:  # whole world, no wildcards: compare hashes, then confirm with the grids
        target = grid_hash(pattern.astype(run.current.dtype))
        scan = ((g, h, None) for g, h in hashes(run, upto))
    else:
        scan = (
            (g, run.hashes[g] if g <= run.last_generation else grid_hash(grid), grid)
            for g, grid in walk(run, 0, upto, skip_missing=True)
        )
    for g, h, grid in scan:
        if exact:
            hit = h == target and (_is_lost(run, g) or np.array_equal(grid_at(run, g), pattern))
            found = [("", np.ones((1, 1), dtype=bool))] if hit else []
        else:
            found = [(name, m) for name, v in shapes if (m := match_positions(grid, v, wrap)).any()]
        if found:
            name, positions = found[0]
            top, left = (int(x) for x in np.argwhere(positions)[0])
            count = sum(int(m.sum()) for _, m in found)
            if whole:
                text_out = f"Yes, the whole world matches in generation {g:,}"
            else:
                text_out = f"Yes, first in generation {g:,}, {_position_text(run, top, left)}"
            if name:
                text_out += f" ({name})"
            if count > 1:
                text_out += f"; {count:,} matches in that generation"
            text_out += "."
            shown = None
            if g > run.last_generation:  # not in the run, so the answer brings it along
                shown = pattern.astype(run.current.dtype) if exact else grid.copy()
            if observed:
                text_out += " The automaton has random rules: this is what happened with this seed."
            return Answer(
                "pattern",
                "confirmed",
                text_out,
                value={
                    "found": True,
                    "top": top,
                    "left": left,
                    "transform": name or None,
                    "matches": count,
                },
                generation=g,
                limit=upto,
                params=params,
                observed=observed,
                grid=shown,
            )
        if not observed and h in seen:
            earlier = seen[h]
            current = grid if grid is not None else grid_at(run, g)
            if np.array_equal(grid_at(run, earlier), current):
                period = g - earlier
                return Answer(
                    "pattern",
                    "confirmed",
                    f"No, never: from generation {earlier:,} the world repeats every "
                    f"{plural(period, 'generation')}, and the pattern does not appear before "
                    "that.",
                    value={"found": False},
                    generation=earlier,
                    limit=upto,
                    params=params,
                )
        seen.setdefault(h, g)

    text_out = f"Not found in the first {upto:,} generations."
    missing = 0 if exact or not observed else run.last_generation + 1 - len(run.stored)
    if missing:
        text_out += (
            f" {plural(missing, 'generation')} of the run "
            + ("was" if missing == 1 else "were")
            + " not stored and could not be searched (the automaton has random rules)."
        )
    return Answer("pattern", "not_found", text_out, limit=upto, params=params, observed=observed)
