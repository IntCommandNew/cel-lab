"""Build the figures and tables of the D3 report (docs/EXPERIMENTS.md) from the committed
results: experiments/nn/runs/<automaton>/results.json. NumPy-free, standard library only.

Usage:  python experiments/report.py   -> writes docs/experiments/cell-accuracy.svg and prints
the Markdown results table (and the changed-cells table, once experiments/evaluate_cnn.py ran).
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "experiments" / "nn" / "runs"
OUT = ROOT / "docs" / "experiments" / "cell-accuracy.svg"

# Order of the panels: calm first, then chaotic, as in the discussion.
AUTOMATA = ("voter", "crystal-growth", "game-of-life", "brians-brain", "cyclic-4", "rule-30")
NAMES = {
    "voter": "Voter",
    "crystal-growth": "Crystal growth",
    "game-of-life": "Game of Life",
    "brians-brain": "Brian's Brain",
    "cyclic-4": "Cyclic 4",
    "rule-30": "Rule 30",
}
HORIZONS = (1, 2, 4, 8, 16, 32, 64)

# DESIGN.md tokens: the CNN is the subject (primary), the baseline is context (subtle ink).
PRIMARY, CONTEXT, INK, MUTED, GRID, SURFACE = (
    "#1F5FA6",
    "#7A8094",
    "#2E2A5C",
    "#5C6178",
    "#E3E6EC",
    "#FFFFFF",
)
FONT = "Atkinson Hyperlegible Next, Atkinson Hyperlegible, Segoe UI, Arial, sans-serif"


def load() -> dict[str, dict[int, dict[str, dict]]]:
    """{automaton: {n: {model: row}}}. Each results.json repeats every automaton's baseline
    rows, so only the rows of the file's own automaton are kept."""
    table: dict[str, dict[int, dict[str, dict]]] = {}
    for automaton in AUTOMATA:
        rows = json.loads((RUNS / automaton / "results.json").read_text(encoding="utf-8"))
        for row in rows["results"]:
            if row["automaton"] == automaton:
                table.setdefault(automaton, {}).setdefault(row["n"], {})[row["model"]] = row
    return table


def best_baseline(models: dict[str, dict], metric: str) -> tuple[str, float]:
    name = max(("copy", "majority"), key=lambda m: models[m][metric])
    return name, models[name][metric]


def markdown_table(table) -> str:
    lines = [
        "| Automaton | n | test pairs | copy: cells | majority: cells | CNN: cells "
        "| best baseline: grids | CNN: grids |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for automaton in AUTOMATA:
        for n in HORIZONS:
            m = table[automaton][n]
            cells_best = best_baseline(m, "cell_accuracy")[1]
            grids_best = best_baseline(m, "grid_exact")[1]
            cnn_cells, cnn_grids = m["cnn"]["cell_accuracy"], m["cnn"]["grid_exact"]
            # bold where the CNN clearly beats the better baseline (by more than 0.01)
            cells = f"**{cnn_cells:.3f}**" if cnn_cells > cells_best + 0.01 else f"{cnn_cells:.3f}"
            grids = f"**{cnn_grids:.3f}**" if cnn_grids > grids_best + 0.01 else f"{cnn_grids:.3f}"
            lines.append(
                f"| {NAMES[automaton]} | {n} | {m['cnn']['pairs']} "
                f"| {m['copy']['cell_accuracy']:.3f} | {m['majority']['cell_accuracy']:.3f} "
                f"| {cells} | {grids_best:.3f} | {grids} |"
            )
    return "\n".join(lines)


def svg(table) -> str:
    cols, rows = 3, 2
    pw, ph = 250, 150  # plot area of one panel
    left, top, gap_x, gap_y = 46, 100, 40, 66
    width = left + cols * pw + (cols - 1) * gap_x + 20
    height = top + rows * ph + (rows - 1) * gap_y + 64
    y_min, y_max = 0.2, 1.0
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="{FONT}" role="img" '
        'aria-labelledby="t d">',
        "<title id='t'>Cell accuracy on the test split by horizon n: CNN and the better "
        "baseline</title>",
        "<desc id='d'>Six small line charts, one per automaton, cell accuracy from 0.2 to 1.0 "
        "against the horizon n = 1, 2, 4, 8, 16, 32, 64. The full numbers are in the table "
        "of docs/EXPERIMENTS.md.</desc>",
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        f'<text x="{left - 30}" y="28" font-size="17" font-weight="700" fill="{INK}">'
        "Cell accuracy on the test split, by horizon n</text>",
        # legend: one row above the panels
        f'<line x1="{left - 30}" y1="50" x2="{left - 6}" y2="50" stroke="{PRIMARY}" '
        'stroke-width="2.5"/>',
        f'<circle cx="{left - 18}" cy="50" r="4" fill="{PRIMARY}" stroke="{SURFACE}" '
        'stroke-width="2"/>',
        f'<text x="{left}" y="54" font-size="13" fill="{INK}">CNN (direct t to t + n)</text>',
        f'<line x1="{left + 170}" y1="50" x2="{left + 194}" y2="50" stroke="{CONTEXT}" '
        'stroke-width="2" stroke-dasharray="5 4"/>',
        f'<text x="{left + 200}" y="54" font-size="13" fill="{INK}">'
        "better of copy / majority baseline</text>",
    ]

    def x_at(i: int, x0: float) -> float:
        return x0 + i * pw / (len(HORIZONS) - 1)

    def y_at(v: float, y0: float) -> float:
        return y0 + (y_max - v) / (y_max - y_min) * ph

    for k, automaton in enumerate(AUTOMATA):
        x0 = left + (k % cols) * (pw + gap_x)
        y0 = top + (k // cols) * (ph + gap_y)
        parts.append(
            f'<text x="{x0}" y="{y0 - 10}" font-size="14" font-weight="700" fill="{INK}">'
            f"{NAMES[automaton]}</text>"
        )
        for v in (0.2, 0.4, 0.6, 0.8, 1.0):
            y = y_at(v, y0)
            parts.append(
                f'<line x1="{x0}" y1="{y:.1f}" x2="{x0 + pw}" y2="{y:.1f}" stroke="{GRID}" '
                'stroke-width="1"/>'
            )
            if k % cols == 0:
                parts.append(
                    f'<text x="{x0 - 6}" y="{y + 4:.1f}" font-size="11" fill="{MUTED}" '
                    f'text-anchor="end">{v:.1f}</text>'
                )
        for i, n in enumerate(HORIZONS):
            parts.append(
                f'<text x="{x_at(i, x0):.1f}" y="{y0 + ph + 16}" font-size="11" fill="{MUTED}" '
                f'text-anchor="middle">{n}</text>'
            )
        base = [best_baseline(table[automaton][n], "cell_accuracy")[1] for n in HORIZONS]
        cnn = [table[automaton][n]["cnn"]["cell_accuracy"] for n in HORIZONS]
        pts = " ".join(f"{x_at(i, x0):.1f},{y_at(v, y0):.1f}" for i, v in enumerate(base))
        parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{CONTEXT}" stroke-width="2" '
            'stroke-dasharray="5 4"/>'
        )
        pts = " ".join(f"{x_at(i, x0):.1f},{y_at(v, y0):.1f}" for i, v in enumerate(cnn))
        parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{PRIMARY}" stroke-width="2.5" '
            'stroke-linejoin="round"/>'
        )
        for i, v in enumerate(cnn):
            parts.append(
                f'<circle cx="{x_at(i, x0):.1f}" cy="{y_at(v, y0):.1f}" r="4" fill="{PRIMARY}" '
                f'stroke="{SURFACE}" stroke-width="2"><title>{NAMES[automaton]}, '
                f"n = {HORIZONS[i]}: CNN {v:.3f}, baseline {base[i]:.3f}</title></circle>"
            )
    parts.append(
        f'<text x="{left + (cols * pw + (cols - 1) * gap_x) / 2}" y="{height - 28}" '
        f'font-size="12" fill="{MUTED}" text-anchor="middle">horizon n (generations predicted '
        "in one step; log scale)</text>"
    )
    parts.append(
        f'<text x="{left - 30}" y="{height - 6}" font-size="11" fill="{MUTED}">'
        "Baseline = the better of copy and majority at each n. n = 64 has one pair per run "
        "(from generation 0), so its baselines differ.</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def changed_table() -> str | None:
    """Accuracy on the cells that change, from experiments/evaluate_cnn.py (if it was run):
    one row per automaton, CNN / majority baseline per horizon."""
    path = RUNS / "changed-cells.json"
    if not path.is_file():
        return None
    rows = json.loads(path.read_text(encoding="utf-8"))["results"]
    by = {(r["automaton"], r["n"]): r for r in rows}
    head = "| Automaton | " + " | ".join(f"n = {n}" for n in HORIZONS) + " |"
    lines = [head, "| --- |" + " ---: |" * len(HORIZONS)]
    for automaton in AUTOMATA:
        cells = []
        for n in HORIZONS:
            r = by[(automaton, n)]
            cnn, maj = r["changed_cell_accuracy"], r["majority_changed_cell_accuracy"]
            cells.append("-" if cnn is None else f"{cnn:.2f} / {maj:.2f}")
        lines.append(f"| {NAMES[automaton]} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def by_start_table() -> str | None:
    """Cell accuracy by the generation the input comes from (evaluate_cnn.py --by-start)."""
    path = RUNS / "by-start.json"
    if not path.is_file():
        return None
    rows = json.loads(path.read_text(encoding="utf-8"))["results"]
    starts = sorted({r["t"] for r in rows})
    horizons = sorted({r["n"] for r in rows})
    by = {(r["automaton"], r["n"], r["t"]): r["cell_accuracy"] for r in rows}
    head = "| Automaton | n | " + " | ".join(f"from gen. {t}" for t in starts) + " |"
    lines = [head, "| --- | ---: |" + " ---: |" * len(starts)]
    for automaton in AUTOMATA:
        for n in horizons:
            cells = " | ".join(f"{by[(automaton, n, t)]:.3f}" for t in starts)
            lines.append(f"| {NAMES[automaton]} | {n} | {cells} |")
    return "\n".join(lines)


def main() -> None:
    table = load()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(svg(table), encoding="utf-8", newline="\n")
    print(markdown_table(table))
    if changed := changed_table():
        print("\nChanged cells right (CNN / majority baseline):\n")
        print(changed)
    if starts := by_start_table():
        print("\nCell accuracy by start generation:\n")
        print(starts)
    print(f"\nwrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
