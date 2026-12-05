"""Build the GUI logo (src/cellab/ui/static/logo.svg): the glider mark and the word "CelLab" as
outlines in Atkinson Hyperlegible Next Bold, so the logo looks right without the web font.

Developer tool, not part of the product. Needs fontTools (`pip install fonttools`) and the
variable font file from Google Fonts:
https://github.com/google/fonts/tree/main/ofl/atkinsonhyperlegiblenext

    python tools/make_logo.py path/to/AtkinsonHyperlegibleNext[wght].ttf
"""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parents[1] / "src" / "cellab" / "ui" / "static" / "logo.svg"
INK, OFF = "#2E2A5C", "#D5DAE3"  # hematoxylin and hairline, see DESIGN.md
HEIGHT = 32.0  # px; the mark and the capitals share it
GAP = 3.0
GLIDER = (0, 1, 0, 0, 0, 1, 1, 1, 1)


def main(font_path: str) -> None:
    font = instantiateVariableFont(TTFont(font_path), {"wght": 700})
    scale = HEIGHT / font["OS/2"].sCapHeight
    cmap, glyphs = font.getBestCmap(), font.getGlyphSet()

    cell = (HEIGHT - 2 * GAP) / 3
    rects = [
        f'<rect x="{(i % 3) * (cell + GAP):.2f}" y="{(i // 3) * (cell + GAP):.2f}" '
        f'width="{cell:.2f}" height="{cell:.2f}" fill="{INK if on else OFF}"/>'
        for i, on in enumerate(GLIDER)
    ]
    x = 3 * cell + 2 * GAP + 12  # the word starts after the mark
    paths = []
    for ch in "CelLab":
        name = cmap[ord(ch)]
        pen = SVGPathPen(glyphs)
        # font units with y up -> px with y down; the baseline is the bottom of the capitals
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, HEIGHT)))
        paths.append(pen.getCommands())
        x += glyphs[name].width * scale
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x:.1f} {HEIGHT:.1f}" '
        f'width="{x:.1f}" height="{HEIGHT:.1f}" role="img" aria-label="CelLab">'
        + "".join(rects)
        + f'<path fill="{INK}" d="{" ".join(paths)}"/></svg>\n'
    )
    OUT.write_text(svg, encoding="ascii")
    print(f"wrote {OUT} ({x:.0f} x {HEIGHT:.0f} px)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
