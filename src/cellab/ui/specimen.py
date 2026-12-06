"""The Definition tab as a specimen: a microscope slide (the name written on its frosted end,
the automaton's culture under the cover slip) and the catalogue card filed with it (world,
neighbours drawn, states as stain chips, the rules typed). Pure Python, no Streamlit."""

from __future__ import annotations

import base64
import html

from cellab.model import Automaton, describe_rule
from cellab.model.definition import Neighborhood
from cellab.model.describe import describe_grid, describe_neighborhood

INK = "#2E2A5C"
NEIGHBOUR = "#8FB0D8"  # a tint of the accent: the cells that are counted
EMPTY = "#FFFFFF"
LINE = "#C4CBD8"
NB_PX = 72  # the neighbourhood diagram's longer side


def neighbour_cells(nb: Neighborhood) -> tuple[int, int, set[tuple[int, int]]]:
    """(rows, columns, neighbours as (row, column)) of the smallest grid around one cell, with
    the cell itself at the centre."""
    if nb.type == "elementary":
        return 1, 3, {(0, 0), (0, 2)}
    r = nb.radius
    side = 2 * r + 1
    cells = set()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if (dx, dy) == (0, 0):
                continue
            if nb.type == "moore" or abs(dx) + abs(dy) <= r:
                cells.add((dy + r, dx + r))
    return side, side, cells


def neighborhood_img(nb: Neighborhood) -> str:
    """The neighbourhood drawn: the cell in ink, the cells it counts in a tint of the accent."""
    rows, cols, cells = neighbour_cells(nb)
    cell = NB_PX / max(rows, cols)
    width, height = cols * cell, rows * cell
    centre = (rows // 2, cols // 2)
    rects = []
    for row in range(rows):
        for col in range(cols):
            fill = INK if (row, col) == centre else NEIGHBOUR if (row, col) in cells else EMPTY
            rects.append(
                f'<rect x="{col * cell:.2f}" y="{row * cell:.2f}" width="{cell:.2f}" '
                f'height="{cell:.2f}" fill="{fill}" stroke="{LINE}" stroke-width="1"/>'
            )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-0.5 -0.5 {width + 1:.2f} '
        f'{height + 1:.2f}" width="{width + 1:.0f}" height="{height + 1:.0f}">'
        + "".join(rects)
        + "</svg>"
    )
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return (
        f'<img class="cl-nb" src="{uri}" width="{width + 1:.0f}" height="{height + 1:.0f}" '
        f'alt="{nb.size} neighbours around the centre cell">'
    )


def _dark(color: str) -> bool:
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.55


def stain_chips(a: Automaton) -> str:
    """Each state as a stain chip: its colour with its text symbol on it, then its name."""
    chips = []
    for s in a.states:
        ink = "#FFFFFF" if _dark(s.color) else INK
        default = ""
        if s.name == a.default_state:
            default = ' <span class="cl-chip-note">(default)</span>'
        chips.append(
            f'<span class="cl-chip"><span class="cl-chip-stain" style="background:{s.color};'
            f'color:{ink}">{html.escape(s.symbol)}</span>{html.escape(s.name)}{default}</span>'
        )
    return "".join(chips)


def specimen_html(a: Automaton, culture_uri: str) -> str:
    states = len(a.states)
    size = f"{a.grid.width} cells wide" if a.is_elementary else f"{a.grid.width} x {a.grid.height}"
    slide = (
        '<div class="cl-glass">'
        '<div class="cl-frost">'
        f'<span class="cl-label-name">{html.escape(a.name)}</span>'
        f'<span class="cl-label-sub">{size}, {states} states</span></div>'
        f'<div class="cl-coverslip"><img src="{culture_uri}" '
        f'alt="{html.escape(a.name)} grown for a few generations from its default world"></div>'
        "</div>"
    )
    description = (
        f'<p class="cl-card-desc">{html.escape(a.description)}</p>' if a.description else ""
    )
    rules = "".join(f"<li>{html.escape(describe_rule(r))}</li>" for r in a.rules)
    card = (
        '<div class="cl-card">'
        f'<div class="cl-card-head"><span>{html.escape(a.name)}</span>'
        '<span class="cl-card-file">catalogue card</span></div>'
        f"{description}"
        '<dl class="cl-card-facts">'
        f"<dt>World</dt><dd>{html.escape(describe_grid(a))}</dd>"
        f'<dt>Neighbours</dt><dd class="cl-card-nb">{neighborhood_img(a.neighborhood)}'
        f"<span>{html.escape(describe_neighborhood(a).capitalize())}</span></dd>"
        f'<dt>States</dt><dd class="cl-chips">{stain_chips(a)}</dd>'
        "</dl>"
        '<p class="cl-card-rules-head">Rules, checked in order. A cell no rule applies to keeps '
        "its state.</p>"
        f'<ol class="cl-card-rules">{rules}</ol>'
        "</div>"
    )
    return f'<div class="cl-specimen">{slide}{card}</div>'
