"""Build the GUI logo and favicon (src/cellab/ui/static/logo.svg and mark.svg).

The mark is a petri dish seen from above (rim and inner wall) with a glider, the best-known
pattern of the Game of Life, growing in it. The logo is the mark plus the word "CelLab" as
outlines in Atkinson Hyperlegible Next Bold, so it looks right without the web font.

Developer tool, not part of the product. The word needs fontTools (`pip install fonttools`) and
the variable font file from Google Fonts:
https://github.com/google/fonts/tree/main/ofl/atkinsonhyperlegiblenext

    python tools/make_logo.py path/to/AtkinsonHyperlegibleNext[wght].ttf   # logo and mark
    python tools/make_logo.py --mark-only                                   # mark.svg only
"""

from __future__ import annotations

import sys
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "cellab" / "ui" / "static"
INK, GLASS = "#2E2A5C", "#B9C1D0"  # hematoxylin, and the dish's inner wall (see DESIGN.md)
HEIGHT = 32.0  # px; the mark and the capitals share it
GLIDER = (0, 1, 0, 0, 0, 1, 1, 1, 1)
CELL, GAP = 4.2, 1.0  # glider cells inside the dish


def mark_elements() -> str:
    """SVG elements of the mark in a HEIGHT x HEIGHT box at the origin."""
    c = HEIGHT / 2
    side = 3 * CELL + 2 * GAP
    x0 = c - side / 2
    y0 = c - side / 2 + 0.4  # optical centre: the glider's weight is at the bottom
    cells = "".join(
        f'<rect x="{x0 + (i % 3) * (CELL + GAP):.2f}" y="{y0 + (i // 3) * (CELL + GAP):.2f}" '
        f'width="{CELL}" height="{CELL}" rx="0.6" fill="{INK}"/>'
        for i, on in enumerate(GLIDER)
        if on
    )
    return (
        f'<circle cx="{c}" cy="{c}" r="{c - 1}" fill="none" stroke="{INK}" stroke-width="2"/>'
        f'<circle cx="{c}" cy="{c}" r="{c - 4}" fill="none" stroke="{GLASS}" '
        'stroke-width="1.2"/>' + cells
    )


def write_mark() -> None:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {HEIGHT:.0f} {HEIGHT:.0f}">'
        + mark_elements()
        + "</svg>\n"
    )
    (STATIC / "mark.svg").write_text(svg, encoding="ascii")
    print(f"wrote {STATIC / 'mark.svg'}")


def word_paths(font_path: str, x: float) -> tuple[str, float]:
    """The word as SVG path commands starting at x, and the x where it ends."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    font = instantiateVariableFont(TTFont(font_path), {"wght": 700})
    scale = HEIGHT / font["OS/2"].sCapHeight
    cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
    paths = []
    for ch in "CelLab":
        name = cmap[ord(ch)]
        pen = SVGPathPen(glyphs)
        # font units with y up -> px with y down; the baseline is the bottom of the capitals
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, HEIGHT)))
        paths.append(pen.getCommands())
        x += glyphs[name].width * scale
    return " ".join(paths), x


def main(font_path: str) -> None:
    write_mark()
    paths, x = word_paths(font_path, HEIGHT + 12)  # the word starts after the mark
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x:.1f} {HEIGHT:.1f}" '
        f'width="{x:.1f}" height="{HEIGHT:.1f}" role="img" aria-label="CelLab">'
        + mark_elements()
        + f'<path fill="{INK}" d="{paths}"/></svg>\n'
    )
    (STATIC / "logo.svg").write_text(svg, encoding="ascii")
    print(f"wrote {STATIC / 'logo.svg'} ({x:.0f} x {HEIGHT:.0f} px)")


if __name__ == "__main__":
    if sys.argv[1:] == ["--mark-only"]:
        write_mark()
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit(__doc__)
