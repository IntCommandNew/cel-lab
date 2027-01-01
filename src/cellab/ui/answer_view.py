"""How an analysis answer is shown in the notebook (Analysis tab). Pure Python + NumPy.

Each notebook entry has a headline (the answer's first sentence, set large), the rest of its
text, and a figure that backs it up:

- a slide of the generation the answer is about (State after N), with the counted state picked
  out (Cell count) or the first match of the pattern outlined (Pattern);
- a timeline of the run's generations (Stability, Cycle, and searches that found nothing):
  where the world starts repeating and every how many generations.
"""

from __future__ import annotations

import base64
import datetime as dt
import html
import re

import numpy as np

from cellab.analysis import Answer
from cellab.analysis.pattern import parse, variants
from cellab.engine import Run, SimulationError
from cellab.ui.run_logic import (
    LINE_MIN_CELL_PX,
    friendly_date,
    generations_label,
    render,
)

DIM = 0.72  # how far cells that are not picked out fade towards white
THUMB_PX = 360  # width of a slide print in the notebook, before the browser scales it


def thumb_cell(width: int) -> int:
    """Cell size of a slide print: small enough to draw no hairlines, which would shimmer
    once the browser scales the print down."""
    return max(1, min(LINE_MIN_CELL_PX - 1, THUMB_PX // width))


MARK = (0x1F, 0x5F, 0xA6)  # methylene blue: the outline of a pattern match
TIMELINE_W, TIMELINE_H = 560, 24
INK, MUTED, HAIR, ACCENT = "#2E2A5C", "#5C6178", "#D5DAE3", "#1F5FA6"


def split_headline(text: str) -> tuple[str, str]:
    """The answer's first sentence and the rest: a sentence ends at '.', '!' or '?' followed
    by a space and a capital letter, so '1,091 alive. The world...' splits and '0.5' does not."""
    match = re.search(r"[.!?](?=\s+[A-Z(])", text)
    if not match:
        return text.strip(), ""
    return text[: match.end()].strip(), text[match.end() :].strip()


def answer_grid(run: Run, answer: Answer) -> np.ndarray | None:
    """The generation the answer is about, if it can be shown: the answer's own grid (computed
    past the run) or the run's generation (stored, or recomputed for deterministic rules)."""
    if answer.grid is not None:
        return answer.grid
    g = answer.generation
    if g is None or not 0 <= g <= run.last_generation:
        return None
    try:
        return run.generation(g)
    except SimulationError:
        return None


def _faded(image: np.ndarray, keep: np.ndarray, cell: int) -> np.ndarray:
    """Fade every cell outside `keep` towards white."""
    out = image.astype(np.float32)
    mask = ~keep.repeat(cell, 0).repeat(cell, 1)
    out[mask] = out[mask] + (255 - out[mask]) * DIM
    return out.astype(np.uint8)


def highlight_state(run: Run, grid: np.ndarray, state: int) -> np.ndarray:
    """Cell count: the cells in `state` at full colour, the rest faded."""
    cell = thumb_cell(grid.shape[1])
    return _faded(render(run.automaton, grid, cell), grid == state, cell)


def match_mask(run: Run, answer: Answer, shape: tuple[int, int]) -> np.ndarray | None:
    """Pattern: the cells of the first match (wrapping around edges on a wrapping grid)."""
    value = answer.value if isinstance(answer.value, dict) else {}
    if not value.get("found") or "top" not in value:
        return None
    try:
        transforms = bool(answer.params.get("transforms"))
        pattern = parse(run, answer.params.get("pattern", ""), transforms)
    except ValueError:
        return None
    turned = dict(variants(pattern, transforms))
    used = turned.get(value.get("transform") or "", pattern)
    h, w = used.shape
    if (h, w) == shape:  # the whole world
        return np.ones(shape, dtype=bool)
    mask = np.zeros(shape, dtype=bool)
    rows = np.arange(value["top"], value["top"] + h) % shape[0]
    cols = np.arange(value["left"], value["left"] + w) % shape[1]
    mask[np.ix_(rows, cols)] = True
    return mask


def outline_match(run: Run, grid: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Pattern: the match at full colour inside a blue outline, the rest faded."""
    cell = thumb_cell(grid.shape[1])
    image = _faded(render(run.automaton, grid, cell), mask, cell)
    big = mask.repeat(cell, 0).repeat(cell, 1)
    t = max(1, (cell + 1) // 3)
    inner = big.copy()
    for _ in range(t):  # erode by one pixel in the four directions
        inner = (
            inner
            & np.roll(inner, 1, 0)
            & np.roll(inner, -1, 0)
            & np.roll(inner, 1, 1)
            & np.roll(inner, -1, 1)
        )
    if mask.all():  # the whole world: the outline is its border
        inner[:t, :] = inner[-t:, :] = False
        inner[:, :t] = inner[:, -t:] = False
    image[big & ~inner] = MARK
    return image


def timeline_svg(answer: Answer) -> str | None:
    """Stability, Cycle, or a search that found nothing, as a timeline. It is a diagram, not
    to scale: the generations before the repeat take the left part, the repeat the right part
    (one tick per period, six shown), and the labels carry the real numbers. A search that
    found nothing is a dashed line up to where it stopped."""
    start = answer.generation
    if answer.question == "cycle" and answer.status == "confirmed":
        value = answer.value if isinstance(answer.value, dict) else {}
        period = int(value.get("period", 1))
    elif answer.question == "stable" and answer.status == "confirmed":
        found = re.search(r"every ([\d,]+) generation", answer.text)  # "Never: ... repeats every 2"
        period = int(found.group(1).replace(",", "")) if found and answer.value is False else 1
    elif answer.status == "not_found" and answer.limit and answer.question != "state_after":
        start = period = None
    else:
        return None

    left, right, base = 6, TIMELINE_W - 6, 12
    if start is None:
        marks = [
            f'<line x1="{left}" y1="{base}" x2="{right}" y2="{base}" stroke="{MUTED}" '
            'stroke-width="2" stroke-dasharray="6 5"/>',
        ]
        labels = ["0", f"searched up to {answer.limit:,}, not found"]
        alt = f"Searched generations 0 to {answer.limit:,} without finding it."
        return _timeline(marks, alt, labels, split=None)

    xs = left + (right - left) * (0.4 if start else 0.0)
    marks = []
    if start:
        marks += [
            f'<line x1="{left}" y1="{base}" x2="{xs:.1f}" y2="{base}" stroke="{INK}" '
            'stroke-width="3"/>',
        ]
    if period == 1:
        marks.append(
            f'<line x1="{xs:.1f}" y1="{base}" x2="{right}" y2="{base}" stroke="{ACCENT}" '
            'stroke-width="6"/>'
        )
        tail = "the same from here on"
        alt = f"Changes until generation {start:,}, then stays the same."
    else:
        step = (right - xs) / 6
        marks.append(
            f'<line x1="{xs:.1f}" y1="{base}" x2="{right}" y2="{base}" stroke="{ACCENT}" '
            'stroke-width="2"/>'
        )
        marks += [
            f'<line x1="{xs + k * step:.1f}" y1="{base - 8}" x2="{xs + k * step:.1f}" '
            f'y2="{base + 8}" stroke="{ACCENT}" stroke-width="2"/>'
            for k in range(7)
        ]
        tail = f"repeats every {period:,} generations"
        alt = f"Changes until generation {start:,}, then repeats every {period:,} generations."
    marks.append(f'<circle cx="{xs:.1f}" cy="{base}" r="5" fill="{ACCENT}"/>')
    labels = ([f"0 to {start:,}: changing"] if start else []) + [f"{start:,}: {tail}"]
    return _timeline(marks, alt, labels, split=0.4 if start else None)


def _timeline(marks: list[str], alt: str, labels: list[str], split: float | None) -> str:
    """The line as an <img> with an SVG data URI (Streamlit's HTML sanitiser removes inline
    <svg>; images pass), the labels as text under it so they keep their size on a phone.
    `split` is where the second label starts, as a share of the width; None spreads them."""
    svg = (
        f'<svg viewBox="0 0 {TIMELINE_W} {TIMELINE_H}" width="{TIMELINE_W}" '
        f'height="{TIMELINE_H}" xmlns="http://www.w3.org/2000/svg">' + "".join(marks) + "</svg>"
    )
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
    if split is not None and len(labels) == 2:
        layout = f"display:grid;grid-template-columns:{split * 100:.0f}% 1fr"
    else:
        layout = "display:flex;justify-content:space-between"
    spans = "".join(f"<span>{html.escape(t)}</span>" for t in labels)
    return (
        f'<div class="cl-timeline"><img src="{uri}" width="{TIMELINE_W}" '
        f'height="{TIMELINE_H}" alt="{html.escape(alt)}">'
        f'<div class="cl-timeline-labels" style="{layout}">{spans}</div>'
        "</div>"
    )


WORLDS = {"centre": "centre cell", "text": "world from text", "draw": "drawn world"}


def page_header(run: Run, today: dt.date | None = None) -> list[tuple[str, str]]:
    """The notebook page's header fields, filled in like a lab notebook's: what was studied,
    which run, and the date the run was made (today for a run not saved yet)."""
    source = run.world_source or {}
    world = WORLDS.get(source.get("kind"), "random world")
    if source.get("kind", "random") == "random" and source.get("seed") is not None:
        world += f", seed {source['seed']}"
    created = run.meta.get("created")
    date = friendly_date(created).split(",")[0] if created else None
    if not date:
        d = today or dt.date.today()
        date = f"{d.day} {d:%b %Y}"
    return [
        ("Experiment", run.automaton.name),
        ("Run", f"{generations_label(run.last_generation)}, {world}"),
        ("Date", date),
    ]
