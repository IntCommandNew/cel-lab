"""Initial-world settings, grid images and chart colours for the GUI. Pure Python + NumPy.

A world setting is a plain dict, also stored with saved runs as their `world_source`:

    {"kind": "random", "probabilities": {"alive": 0.3}, "seed": 1}
    {"kind": "centre", "state": "alive"}
    {"kind": "text", "text": ". # .\\n. # .\\n. # ."}
    {"kind": "draw", "text": ".#.\\n.#.\\n.#."}  (painted on the grid: the whole grid as symbols)

Text and Draw share their text: a drawing is stored as rows of state symbols, so a saved run's
`world_source` stays readable and the Text option shows (and edits) what was drawn.
"""

from __future__ import annotations

import base64
import io
import re

import numpy as np
from PIL import Image

from cellab.analysis.walk import walk
from cellab.engine import (
    Run,
    RunSettings,
    centre_cell,
    empty_world,
    random_world,
    simulate,
    usual_shares,
    world_from_text,
)
from cellab.engine.world import WorldError, world_to_text
from cellab.model import Automaton

MAX_IMAGE_PX = 720  # widest grid image, in pixels
MAX_CELL_PX = 24
GRID_LINE = (0xE1, 0xE5, 0xEC)  # faint graticule: a guide, never stronger than the cells
LINE_MIN_CELL_PX = 8  # draw cell borders only when cells are at least this big
CHART_FALLBACK = "#7A8094"  # graticule grey for state colours too pale to see on the page
SCALE_STEPS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)  # round lengths for the scale bar


def default_world(automaton: Automaton) -> dict:
    """The first world shown: the one the definition suggests (`initial_world`), otherwise one
    centre cell for 1D automata and 30% non-default cells, shared equally, for the others."""
    if automaton.initial_world is not None:
        return automaton.initial_world.to_dict()
    others = [s for s in automaton.state_names if s != automaton.default_state]
    if automaton.is_elementary:
        return {"kind": "centre", "state": others[-1] if others else automaton.default_state}
    return {"kind": "random", "probabilities": usual_shares(others), "seed": 1}


def build_world(automaton: Automaton, setting: dict) -> np.ndarray:
    """Generation 0 for a world setting; raises WorldError with a readable message."""
    kind = setting["kind"]
    if kind == "random":
        return random_world(automaton, setting.get("probabilities", {}), setting.get("seed"))
    if kind == "centre":
        return centre_cell(automaton, setting["state"])
    if kind == "text":
        return world_from_text(automaton, setting.get("text", ""))
    if kind == "draw":
        return drawing_world(automaton, setting.get("text", ""))
    return empty_world(automaton)


# --- drawing --------------------------------------------------------------------------------


def drawing_world(automaton: Automaton, text: str) -> np.ndarray:
    """The world a drawing starts from: the text world (a pattern smaller than the grid is
    centred, as for Text), or the empty world when the text is empty or cannot be read."""
    if not text.strip():
        return empty_world(automaton)
    try:
        return world_from_text(automaton, text)
    except WorldError:
        return empty_world(automaton)


def drawing_text(automaton: Automaton, world: np.ndarray) -> str:
    """The whole grid as symbols, one row per line; no spaces, so big grids stay compact."""
    return world_to_text(automaton, world, sep="")


def paint(world: np.ndarray, cells, state: int) -> np.ndarray:
    """A copy of `world` with the given cells (flat indices, row by row) set to `state`.
    Cells outside the grid are ignored: the browser may send a stale stroke after a resize."""
    out = world.copy()
    flat = np.asarray(list(cells), dtype=np.int64)
    flat = flat[(flat >= 0) & (flat < out.size)]
    if 0 <= state < 256:
        out.ravel()[flat] = state
    return out


def apply_stroke(automaton: Automaton, text: str, stroke: dict) -> str:
    """The drawing's text after one stroke from the drawing widget: {"state": i, "cells": [...]}.
    A stroke with an unknown state changes nothing."""
    state = stroke.get("state")
    if not isinstance(state, int) or not 0 <= state < len(automaton.states):
        return text
    world = paint(drawing_world(automaton, text), stroke.get("cells") or [], state)
    return drawing_text(automaton, world)


def apply_strokes(automaton: Automaton, text: str, strokes: list, ack: int) -> tuple[str, int]:
    """The drawing's text and the new `ack` after the strokes numbered above `ack`, in order.
    The browser resends every stroke Python has not acknowledged: Streamlit keeps only the
    latest trigger value, so quick strokes (Shift + arrow keys) would otherwise get lost."""
    for stroke in sorted(strokes, key=lambda s: int(s.get("seq", 0))):
        seq = int(stroke.get("seq", 0))
        if seq > ack:
            text = apply_stroke(automaton, text, stroke)
            ack = seq
    return text, ack


def _rgb(color: str) -> tuple[int, int, int]:
    return tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))


def cell_size(width: int) -> int:
    return max(1, min(MAX_CELL_PX, MAX_IMAGE_PX // width))


def render(automaton: Automaton, grid: np.ndarray, cell: int | None = None) -> np.ndarray:
    """RGB image (uint8) of a grid of state indices: `cell` pixels per cell, exact colours,
    hairlines between cells when they are large enough to read individually."""
    cell = cell or cell_size(grid.shape[1])
    palette = np.array([_rgb(s.color) for s in automaton.states], dtype=np.uint8)
    image = palette[grid].repeat(cell, axis=0).repeat(cell, axis=1)
    if cell >= LINE_MIN_CELL_PX:
        image[::cell, :] = GRID_LINE
        image[:, ::cell] = GRID_LINE
        image[-1, :] = GRID_LINE
        image[:, -1] = GRID_LINE
    return image


def example_pattern(automaton: Automaton) -> str:
    """An example of a world or pattern as text, in the automaton's own symbols: a glider, or a
    few cells of the single row of a 1D automaton."""
    dead = automaton.states[automaton.state_index(automaton.default_state)].symbol
    live = next((s.symbol for s in automaton.states if s.symbol != dead), dead)
    rows = (".#.", "..#", "###") if automaton.grid.height > 1 else (".##.#",)
    return "\n".join("".join(live if c == "#" else dead for c in row) for row in rows)


def scale_cells(width: int) -> int:
    """Length of the eyepiece's scale bar, in cells: a round number, about a fifth of the
    width or less, like the scale bar on a micrograph."""
    return max(n for n in SCALE_STEPS if n == 1 or n <= width / 5)


def culture(automaton: Automaton, generations: int = 24) -> np.ndarray:
    """A square patch of the automaton grown from its default world, for its petri dish in the
    known-automata picker. After a few generations (past the raw random start) it takes the one
    showing the most states and, among those, the most cells of its rarest state, so a fire is
    caught while it burns. 1D automata show their space-time picture from the first row."""
    world = build_world(automaton, default_world(automaton))
    seeded = RunSettings(seed=1)  # random rules: the same dish every time
    if automaton.is_elementary:
        generations = automaton.grid.width // 2  # the pattern's triangle fills the square
        run = simulate(automaton, world, generations, seeded)
        grid = space_time(run, generations)
    else:
        run = simulate(automaton, world, generations, seeded)
        table = run.population_table()
        default = [s.name for s in automaton.states].index(automaton.default_state)

        def score(g: int) -> tuple[int, int]:
            grown = [int(n) for i, n in enumerate(table[g]) if i != default and n > 0]
            return len(grown), min(grown, default=0)

        grid = run.generation(max(range(min(4, generations), generations + 1), key=score))
    return square(grid, top=automaton.is_elementary)


def square(grid: np.ndarray, top: bool = False) -> np.ndarray:
    """The largest centred square of a grid (or the top one, for a space-time picture)."""
    height, width = grid.shape
    side = min(height, width)
    row = 0 if top else (height - side) // 2
    left = (width - side) // 2
    return grid[row : row + side, left : left + side]


def dish_png(automaton: Automaton, grid: np.ndarray, size: int = 120) -> str:
    """A square grid as an inline PNG for a petri dish: the default state transparent, so the
    agar shows through and only the grown cells are drawn."""
    image = render(automaton, grid, cell=max(1, min(LINE_MIN_CELL_PX - 1, size // grid.shape[1])))
    default = [s.name for s in automaton.states].index(automaton.default_state)
    cell = image.shape[0] // grid.shape[0]
    alpha = np.where(grid == default, 0, 255).astype(np.uint8).repeat(cell, 0).repeat(cell, 1)
    return png_data_uri(np.dstack([image, alpha]))


def culture_png(automaton: Automaton, size: int = 120) -> str:
    """The known automaton's culture in its dish in the picker."""
    return dish_png(automaton, culture(automaton), size)


def run_dish(run: Run) -> np.ndarray:
    """A saved run's dish on the Saved runs shelf: its last generation (centred square). 1D runs
    (one-row grids) show the generations leading up to it as a space-time picture; those of a
    random automaton that were not stored are left out."""
    if run.current.shape[0] != 1:
        return square(run.current)
    width = run.automaton.grid.width
    first = max(0, run.last_generation - width // 2 + 1)
    rows = [grid for _, grid in walk(run, first, run.last_generation, skip_missing=True)]
    return square(np.concatenate(rows, axis=0), top=True)


def space_time(run: Run, upto: int) -> np.ndarray:
    """1D automata: generations 0..upto stacked as rows (time runs downwards)."""
    return np.concatenate([grid for _, grid in walk(run, 0, upto)], axis=0)


def _luminance(color: str) -> float:
    r, g, b = (c / 255 for c in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def chart_colors(automaton: Automaton) -> list[str]:
    """Line colours per state; colours too pale for the slide-glass page become grey."""
    return [s.color if _luminance(s.color) < 0.85 else CHART_FALLBACK for s in automaton.states]


def generations_label(n: int) -> str:
    return f"{n} generation" if n == 1 else f"{n} generations"


# --- playback -------------------------------------------------------------------------------

# Seconds between generations. Below 0.2 s the browser cannot keep up with the redraws.
PLAY_DELAYS = (0.2, 0.3, 0.5, 1.0, 2.0)
DEFAULT_PLAY_DELAY = 0.3


def next_view(options: list[int], current: int) -> tuple[int, bool]:
    """The generation shown after `current` during playback, and whether the end is reached."""
    later = [g for g in options if g > current]
    if not later:
        return options[-1], True
    return later[0], later[0] == options[-1]


def neighbour_view(options: list[int], current: int, step: int) -> int:
    """The generation one position before (step=-1) or after (step=+1) `current`."""
    i = options.index(current) if current in options else 0
    return options[max(0, min(len(options) - 1, i + step))]


def png_data_uri(image: np.ndarray) -> str:
    """The image as an inline PNG (`data:` URI). Embedded in the page, it cannot be missing when
    the next generation replaces it, unlike a separately served image file during playback."""
    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def friendly_date(iso: str) -> str:
    """'2026-11-06T01:32:29' -> '6 Nov 2026, 01:32'; anything else is returned unchanged."""
    import datetime as dt

    try:
        d = dt.datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso
    return f"{d.day} {d:%b %Y, %H:%M}"


def short_name(name: str, length: int = 40) -> str:
    """An automaton's name where many stand side by side."""
    return name if len(name) <= length else name[: length - 3].rstrip() + "..."


def match_runs(runs: list, query: str = "", automata: list[str] | None = None) -> list:
    """The saved runs on the shelf that match: every word of `query` appears in the run's
    automaton name or its date (case ignored), and the automaton is one of `automata` (all
    when empty or None). The order is kept."""
    words = query.lower().split()
    picked = []
    for r in runs:
        if automata and r.automaton not in automata:
            continue
        date = friendly_date(r.created)
        text = f"{r.automaton} {date} {r.created}".lower()
        # a number is a whole one of the name or the day: "6 dec" is not 16 Dec, 2026 or 17:06
        numbers = re.findall(r"\d+", f"{r.automaton} {date.split(',')[0]}")
        numbers = {n.lstrip("0") for n in numbers}  # "06 dec" is "6 dec"
        if all(w.lstrip("0") in numbers if w.isdecimal() else w in text for w in words):
            picked.append(r)
    return picked


def run_label(automaton: str, last_generation: int, created: str) -> str:
    """How a saved run is named everywhere in the GUI (list, Saved and Opened messages)."""
    return f"{automaton}, {generations_label(last_generation)}, {friendly_date(created)}"
