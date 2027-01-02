"""A run as an animated GIF: the grid alone, in the automaton's colours, repeating forever."""

from __future__ import annotations

import io
import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterator, Sequence

import numpy as np
from PIL import Image

from cellab.engine import Run, step
from cellab.ui.run_logic import generations_label

SPEEDS = {"Slow": 300, "Normal": 100, "Fast": 50}  # milliseconds between frames
LAST_FRAME = 1500  # milliseconds; a pause before the animation starts again
MAX_FRAMES = 300
MAX_PIXELS = 120_000_000  # in all frames together: a few seconds of work
MAX_SIDE_PX = 600  # of the picture, unless the grid has more cells
MAX_CELL_PX = 16
MAX_ROWS = 300  # generations of a 1D automaton seen at once; longer runs scroll
_STEPS = (1, 2, 5)


def picture_size(run: Run) -> tuple[int, int, int]:
    """Height and width in cells, and the pixels per cell."""
    height, width = run.current.shape
    if run.automaton.is_elementary:
        height = min(run.last_generation + 1, MAX_ROWS)
    return height, width, max(1, min(MAX_CELL_PX, MAX_SIDE_PX // max(height, width)))


def gif_generations(run: Run, available: Sequence[int]) -> tuple[list[int], int]:
    """The generations to show and the step between them: of those `available`, every one or, in
    a long run or a large world, every 2nd, 5th, 10th ... The last one is always shown."""
    height, width, cell = picture_size(run)
    most = max(2, min(MAX_FRAMES, MAX_PIXELS // (height * width * cell**2)))
    every = next(
        n * 10**power
        for power in range(10)
        for n in _STEPS
        if (len(available) - 1) // (n * 10**power) + 2 <= most or len(available) <= most
    )
    shown = list(available[::every])
    if shown[-1] != available[-1]:
        shown.append(available[-1])
    return shown, every


def gif_note(run: Run, available: Sequence[int], shown: Sequence[int], every: int) -> str:
    """What the animation will show, for the menu."""
    stored = "" if len(available) > run.last_generation else "stored "
    if every > 1:
        return f"{len(shown)} frames: 1 in {every} {stored}generations, to keep the file small."
    if stored:
        return f"{len(shown)} frames: the stored generations. The rules are random."
    return f"{len(shown)} frames: every generation."


def _grids(run: Run, generations: Sequence[int]) -> Iterator[np.ndarray]:
    """The grids of these generations, in order. What was not stored is computed once, going on
    from the grid before, instead of from the nearest stored one every time."""
    stored = sorted(run.stored)
    at, grid = 0, run.stored[0]
    for wanted in generations:
        nearest = stored[bisect_right(stored, wanted) - 1]
        if nearest > at:
            at, grid = nearest, run.stored[nearest]
        while at < wanted:
            at, grid = at + 1, step(run.automaton, grid)
        yield grid


def _diagrams(run: Run, generations: Sequence[int]) -> Iterator[np.ndarray]:
    """1D automata: the rows up to each generation, time downwards, on a picture of one size."""
    height, width, _ = picture_size(run)
    empty = run.automaton.state_names.index(run.automaton.default_state)
    rows = np.concatenate(list(_grids(run, range(generations[-1] + 1))))
    for g in generations:
        picture = np.full((height, width), empty, dtype=np.uint8)
        seen = rows[max(0, g + 1 - height) : g + 1]
        picture[: len(seen)] = seen
        yield picture


def run_gif(run: Run, generations: Sequence[int], delay: int) -> bytes:
    """The GIF; `delay` is in milliseconds."""
    cell = picture_size(run)[2]
    palette = [int(s.color[i : i + 2], 16) for s in run.automaton.states for i in (1, 3, 5)]

    def frame(grid: np.ndarray) -> Image.Image:
        image = Image.fromarray(grid.repeat(cell, axis=0).repeat(cell, axis=1))
        image.putpalette(palette)  # the pixels are the state numbers
        return image

    grids = _diagrams if run.automaton.is_elementary else _grids
    frames = (frame(grid) for grid in grids(run, generations))
    buffer = io.BytesIO()
    next(frames).save(
        buffer,
        format="GIF",
        save_all=True,
        append_images=frames,  # one at a time: a large run never is in memory as pictures
        duration=[delay] * (len(generations) - 1) + [LAST_FRAME],
        loop=0,
        optimize=False,
    )
    return buffer.getvalue()


def gif_name(run: Run) -> str:
    """ "Brian's Brain" after 50 generations -> "brians-brain-50-generations.gif"."""
    plain = unicodedata.normalize("NFKD", run.automaton.name).encode("ascii", "ignore").decode()
    words = re.sub(r"[^a-z0-9]+", "-", plain.lower().replace("'", "")).strip("-")
    return f"{words or 'run'}-{generations_label(run.last_generation).replace(' ', '-')}.gif"
