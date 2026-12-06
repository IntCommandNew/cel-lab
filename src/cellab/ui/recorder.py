"""The population chart drawn as a chart recorder's strip (World tab). Pure Python + NumPy.

The paper and its grid are CSS; the ink is an SVG image stretched over the plot (lines keep their
width with `vector-effect`); the pen, its nibs and the labels are HTML, so they keep their size
on a phone. Ink up to the pen is full colour; the rest of the run, after the pen, is faded.
"""

from __future__ import annotations

import base64
import html
import math

import numpy as np

VIEW_W, VIEW_H = 1000, 300  # the SVG's coordinate box; it is stretched to the plot
MAX_POINTS = 1500  # points per trace; longer runs are thinned (the pen's point is kept)
FADED = 0.28  # opacity of the ink after the pen


def nice_step(span: float, divisions: int) -> int:
    """The smallest 1, 2 or 5 x 10^k (at least 1) that splits `span` into at most `divisions`."""
    raw = max(span, 1) / divisions
    power = 10 ** math.floor(math.log10(raw))
    for factor in (1, 2, 5, 10):
        if factor * power >= raw:
            return max(1, int(factor * power))
    return max(1, int(10 * power))  # pragma: no cover - the loop always returns


def scale(span: float, divisions: int) -> tuple[int, int]:
    """(step, count): grid lines every `step`, `count` divisions, covering at least `span`."""
    step = nice_step(span, divisions)
    return step, max(1, math.ceil(max(span, 1) / step))


def _points(values: np.ndarray, index: np.ndarray, xmax: int, ymax: int) -> str:
    xs = index * (VIEW_W / xmax)
    ys = VIEW_H - values[index] * (VIEW_H / ymax)
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys, strict=True))


def recorder_html(table: np.ndarray, names: list[str], colors: list[str], g: int) -> str:
    """The strip for the traces in `table` (generations x traces), with the pen at generation
    `g`. Time runs to the right; the paper's last division may reach past the run's end."""
    last = len(table) - 1
    xstep, nx = scale(last, 10)
    ystep, ny = scale(float(table.max()), 4)
    xmax, ymax = xstep * nx, ystep * ny

    stride = max(1, math.ceil(len(table) / MAX_POINTS))
    index = np.unique(np.r_[np.arange(0, last + 1, stride), g, last])
    ink, rest = index[index <= g], index[index >= g]
    lines = []
    for k, color in enumerate(colors):
        values = table[:, k]
        style = (
            f'fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round" '
            'vector-effect="non-scaling-stroke"'
        )
        if len(rest) > 1:
            lines.append(
                f'<polyline points="{_points(values, rest, xmax, ymax)}" {style} '
                f'opacity="{FADED}"/>'
            )
        if len(ink) > 1:
            lines.append(f'<polyline points="{_points(values, ink, xmax, ymax)}" {style}/>')
    svg = (
        f'<svg viewBox="0 0 {VIEW_W} {VIEW_H}" preserveAspectRatio="none" '
        f'xmlns="http://www.w3.org/2000/svg">{"".join(lines)}</svg>'
    )
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")

    at = g / xmax * 100
    nibs = "".join(
        f'<span class="cl-rec-nib" style="left:{at:.2f}%;top:{100 - table[g, k] / ymax * 100:.2f}%;'
        f'background:{color}"></span>'
        for k, color in enumerate(colors)
    )
    ylabels = "".join(
        f'<span style="bottom:{k / ny * 100:.2f}%">{k * ystep:,}</span>' for k in range(ny + 1)
    )
    xlabels = "".join(
        f'<span{" class=cl-rec-odd" if k % 2 else ""} style="left:{k / nx * 100:.2f}%">'
        f"{k * xstep:,}</span>"
        for k in range(nx + 1)
    )
    width = len(f"{ymax:,}")
    alt = (
        f"Cells in state {', '.join(names)} per generation, 0 to {last:,}; "
        f"the pen is at generation {g:,}."
    )
    return (
        f'<div class="cl-rec" style="--nx:{nx};--ny:{ny};--yw:{width}ch">'
        '<span class="cl-rec-title">Cells per generation</span>'
        f'<div class="cl-rec-y"><div>{ylabels}</div></div>'
        '<div class="cl-rec-paper"><div class="cl-rec-plot">'
        f'<img src="{uri}" alt="{html.escape(alt)}">'
        f'<span class="cl-rec-pen" style="left:{at:.2f}%"></span>{nibs}'
        "</div></div>"
        f'<div class="cl-rec-x">{xlabels}</div>'
        "</div>"
    )
