"""The Experiment page: the Deliverable 3 network's prediction next to the simulation.

Pick one of the six automata the network was trained on and a horizon n; a random world (of the
kind the training data had) is simulated for n generations and, separately, given to the
network, which predicts generation n in one step. The wrong cells are marked in a fourth picture.
The models run with NumPy (cellab.neural); see docs/EXPERIMENTS.md for how they were trained.
"""

from __future__ import annotations

import html
import secrets

import numpy as np
import streamlit as st

from cellab.neural import AUTOMATA, BY_ID, HORIZONS, available_horizons, dataset_automaton
from cellab.neural.compare import Comparison, compare, split_scores
from cellab.neural.models import models_dir
from cellab.ui.components import empty_bench, swatch
from cellab.ui.run_logic import GRID_LINE, LINE_MIN_CELL_PX, cell_size, png_data_uri, render
from cellab.ui.run_panel import keep

STEPS = 64  # the dataset stores 64 generations per run: t + n stays within them
WRONG = (0xB3, 0x26, 0x3A)  # signal-error: a wrong prediction is an error
RIGHT = (0xE6, 0xE9, 0xF0)  # chart-grid: quiet, so the wrong cells stand out
CHANGED = (0xB9, 0xCB, 0xE3)  # a pale accent: right, and the cell changed between t and t + n

CSS = """<style>
.cl-nn-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1rem; }
.cl-nn-grid.cl-nn-1d { grid-template-columns: minmax(0, 1fr); gap: 0.6rem; }
.cl-nn-panel { margin: 0; }
.cl-nn-panel img { display: block; width: 100%; height: auto; image-rendering: pixelated;
  border: 1px solid #D5DAE3; border-radius: 3px; background: #FFFFFF; }
.cl-nn-1d .cl-nn-panel img { height: 1.75rem; }
.cl-nn-panel figcaption { margin-top: 0.35rem; color: #5C6178; font-size: 0.875rem;
  line-height: 1.35; }
.cl-nn-panel figcaption b { color: #2E2A5C; }
@media (max-width: 900px) { .cl-nn-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>"""


def _new_world() -> None:
    ss = st.session_state
    current = ss.get("_saved_nn_seed")
    seed = current
    while seed == current:  # always a different world
        seed = secrets.randbelow(1_000_000)
    ss["_saved_nn_seed"] = seed


def _mistakes_image(cmp: Comparison) -> np.ndarray:
    """Right cells quiet (pale accent where the cell changed), wrong cells in the error colour,
    with the same hairlines as the state pictures."""
    height, width = cmp.truth.shape
    cell = cell_size(width)
    palette = np.array([RIGHT, CHANGED, WRONG], dtype=np.uint8)
    kind = np.where(cmp.wrong, 2, np.where(cmp.changed, 1, 0))
    image = palette[kind].repeat(cell, axis=0).repeat(cell, axis=1)
    if cell >= LINE_MIN_CELL_PX:
        image[::cell, :] = GRID_LINE
        image[:, ::cell] = GRID_LINE
        image[-1, :] = GRID_LINE
        image[:, -1] = GRID_LINE
    return image


def _panel(image: np.ndarray, caption: str, alt: str) -> str:
    return (
        f'<figure class="cl-nn-panel"><img src="{png_data_uri(image)}" alt="{html.escape(alt)}">'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def _percent(x: float) -> str:
    return f"{100 * x:.1f}%"


def _pictures(cmp: Comparison) -> None:
    automaton = dataset_automaton(cmp.automaton_id)
    t, n = cmp.start_generation, cmp.horizon
    wrong = int(cmp.wrong.sum())
    total = cmp.truth.size
    right_changed, changed = cmp.changed_right
    panels = [
        _panel(
            render(automaton, cmp.start),
            f"<b>Generation {t}</b>: what the network sees",
            f"Generation {t}, the start",
        ),
        _panel(
            render(automaton, cmp.truth),
            f"<b>Generation {t + n}</b>, simulated: the right answer",
            f"Generation {t + n} computed by the simulation",
        ),
        _panel(
            render(automaton, cmp.prediction),
            f"<b>Generation {t + n}</b>, predicted in one step",
            f"Generation {t + n} predicted by the network",
        ),
        _panel(
            _mistakes_image(cmp),
            f"{swatch('#B3263A')}<b>{wrong}</b> wrong of {total} cells; "
            f"{swatch('#B9CBE3')}changed and right: {right_changed} of {changed}",
            f"Mistakes: {wrong} wrong cells of {total}",
        ),
    ]
    one_d = " cl-nn-1d" if automaton.is_elementary else ""
    st.html(f'<div class="cl-nn-grid{one_d}">{"".join(panels)}</div>')


def _scores(cmp: Comparison) -> None:
    right_changed, changed = cmp.changed_right
    with st.container(horizontal=True):
        st.metric("Cells right", _percent(cmp.cell_accuracy), border=True)
        st.metric(
            "Changed cells right",
            f"{right_changed} of {changed}" if changed else "none changed",
            border=True,
            help="Cells whose state at the end differs from the start. Most cells of most worlds "
            "do not change, so this shows whether the network predicts the changes or only the "
            "background.",
        )
        st.metric(
            "If nothing changed",
            _percent(cmp.copy_accuracy),
            border=True,
            help="The copy baseline: predict that the world stays as it is.",
        )
        st.metric("Whole world", "exact" if cmp.exact else "not exact", border=True)
    scores = split_scores(cmp.automaton_id, cmp.horizon)
    if scores:
        # Rule 30 never settles down, and 64 generations ahead there is only one start
        settles = cmp.truth.shape[0] > 1 and cmp.horizon < STEPS
        advice = (
            "Fresh random worlds (generation 0) are the hardest; worlds that have settled down "
            "are easier: try a later start. "
            if settles
            else ""
        )
        st.caption(
            f"On the whole test split ({scores['pairs']:,} worlds, from every generation 0 to "
            f"{STEPS - cmp.horizon} of the runs) this model gets "
            f"{_percent(scores['cell_accuracy'])} of the cells and "
            f"{_percent(scores['grid_exact'])} of the worlds exactly right; the better "
            f"baseline ({scores['baseline']}) gets {_percent(scores['baseline_cell_accuracy'])} "
            f"of the cells. {advice}{cmp.parameters:,} parameters."
        )


def experiment_page() -> None:
    ss = st.session_state
    st.html(CSS)
    st.html('<h1 class="cl-step cl-first cl-page">Experiment</h1>')
    st.markdown(
        "A neural network from our Deliverable 3 experiment looks at one generation and "
        "predicts the world **n generations later in one step**, without simulating the "
        "generations in between. Here it gets a new random world and its guess is set next to "
        "what the simulation computes."
    )
    trained = [a.id for a in AUTOMATA if available_horizons(a.id)]
    if not trained:
        empty_bench(
            "dish",
            "No trained models found. They are expected in "
            f"<code>{html.escape(str(models_dir()))}</code>, one <code>weights</code> folder "
            "per automaton.",
        )
        return

    with st.container(horizontal=True, vertical_alignment="bottom"):
        automaton_id = st.segmented_control(
            "Automaton",
            trained,
            format_func=lambda i: BY_ID[i].name,
            required=True,
            **keep("nn_automaton", trained[0], "default"),
        )
    horizons = available_horizons(automaton_id)
    if ss.get("_saved_nn_horizon") not in horizons:
        ss["_saved_nn_horizon"] = horizons[0]
    ss.setdefault("_saved_nn_seed", secrets.randbelow(1_000_000))
    with st.container(horizontal=True, vertical_alignment="bottom"):
        n = st.segmented_control(
            "Generations to predict (n)",
            horizons,
            required=True,
            help="One network per n: each was trained to jump exactly n generations.",
            **keep("nn_horizon", HORIZONS[0], "default"),
        )
        if ss.get("_saved_nn_start", 0) > STEPS - n:
            ss["_saved_nn_start"] = 0
        t = st.number_input(
            "Start at generation",
            min_value=0,
            max_value=STEPS - n,
            width=170,
            step=1,
            help="0 is the random world itself. A later start runs the simulation first; the "
            f"network was trained on generations 0 to {STEPS} of each run.",
            **keep("nn_start", 0),
        )
        st.button("New world", icon=":material/casino:", on_click=_new_world)
    t = min(int(t), STEPS - n)
    seed = ss["_saved_nn_seed"]
    cmp = compare(automaton_id, n, seed, t)
    _pictures(cmp)
    _scores(cmp)
    st.caption(
        f"World {seed}: a random start drawn like the training data "
        f"({BY_ID[automaton_id].size[1]} x {BY_ID[automaton_id].size[0]} cells, edges wrap "
        "around). The network never saw this world."
    )
