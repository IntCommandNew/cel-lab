"""Empty states as an empty lab bench: a line drawing of the object that will hold the result
(a blank slide, a closed notebook, a blank printout, an empty dish) on the bench, with one
sentence on what to do. Pure Python; the drawings are SVG images (Streamlit's HTML sanitiser
removes inline <svg>, images pass)."""

from __future__ import annotations

import base64

INK = "#7A8094"  # ink subtle: an outline, not content
GLASS = "#E3EBF1"
PAPER = "#FFFEFB"
AGAR = "#F6ECCF"
BENCH = "#C9CFDA"

W, H = 160, 96

_OBJECTS = {
    # a blank glass slide, its frosted end empty
    "slide": (
        f'<rect x="14" y="34" width="132" height="44" rx="3" fill="{GLASS}" stroke="{INK}" '
        'stroke-width="1.5"/>'
        f'<rect x="14" y="34" width="44" height="44" rx="3" fill="#F3F4F1" stroke="{INK}" '
        'stroke-width="1.5"/>'
        f'<rect x="84" y="42" width="28" height="28" fill="none" stroke="{INK}" '
        'stroke-width="1" stroke-dasharray="3 3"/>'
    ),
    # a closed notebook: cloth spine, a blank label on the cover
    "notebook": (
        f'<rect x="44" y="12" width="76" height="68" rx="3" fill="{PAPER}" stroke="{INK}" '
        'stroke-width="1.5"/>'
        f'<rect x="44" y="12" width="12" height="68" rx="2" fill="{INK}"/>'
        f'<rect x="68" y="28" width="40" height="18" rx="2" fill="none" stroke="{INK}" '
        'stroke-width="1"/>'
    ),
    # a blank printout: continuous paper with sprocket holes, folded once
    "printout": (
        f'<path d="M40 10 H120 V46 L112 52 H48 L40 46 Z" fill="{PAPER}" stroke="{INK}" '
        'stroke-width="1.5"/>'
        f'<path d="M48 52 H112 L120 58 V80 H40 V58 Z" fill="{PAPER}" stroke="{INK}" '
        'stroke-width="1.5"/>'
        + "".join(
            f'<circle cx="{x}" cy="{y}" r="2" fill="none" stroke="{INK}" stroke-width="1"/>'
            for x in (46, 114)
            for y in (18, 30, 42, 64, 74)
        )
    ),
    # an empty petri dish: lid and base, a little agar, nothing grown
    "dish": (
        f'<ellipse cx="80" cy="66" rx="52" ry="12" fill="{AGAR}" stroke="{INK}" '
        'stroke-width="1.5"/>'
        f'<path d="M28 66 V58 A52 12 0 0 1 132 58 V66" fill="none" stroke="{INK}" '
        'stroke-width="1.5"/>'
        f'<ellipse cx="80" cy="58" rx="52" ry="12" fill="none" stroke="{INK}" '
        'stroke-width="1" opacity="0.6"/>'
    ),
}


def bench_svg(thing: str) -> str:
    """The object on the bench: its drawing over a bench line, as an SVG document."""
    bench = (
        f'<line x1="4" y1="{H - 8}" x2="{W - 4}" y2="{H - 8}" stroke="{BENCH}" '
        'stroke-width="2" stroke-linecap="round"/>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
        f'height="{H}">{_OBJECTS[thing]}{bench}</svg>'
    )


def bench_html(thing: str, message_html: str) -> str:
    """The empty state: the drawing (decorative, so no alt text) and the message under it.
    `message_html` must already be escaped."""
    uri = "data:image/svg+xml;base64," + base64.b64encode(bench_svg(thing).encode()).decode()
    return (
        f'<div class="cl-bench"><img src="{uri}" width="{W}" height="{H}" alt="">'
        f"<p>{message_html}</p></div>"
    )
