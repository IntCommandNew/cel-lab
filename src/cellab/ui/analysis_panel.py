"""Lab page, Analysis tab: ask the five questions about the run shown in the World tab.

Answers are added to the run (`Run.analyses`), so they are listed here and saved with Save run.
Asking never changes the run: generations after its last one come from a private continuation.
"""

from __future__ import annotations

import html

import streamlit as st

from cellab.analysis import (
    DEFAULT_LIMIT,
    AnalysisError,
    Answer,
    count_cells,
    cycle_answer,
    find_pattern,
    stable_answer,
    state_after,
)
from cellab.analysis.answer import plural
from cellab.engine import Run, SimulationError
from cellab.model import Automaton
from cellab.ui.answer_view import (
    answer_grid,
    highlight_state,
    match_mask,
    outline_match,
    page_header,
    split_headline,
    thumb_cell,
    timeline_svg,
)
from cellab.ui.components import empty_bench
from cellab.ui.run_logic import png_data_uri, render
from cellab.ui.run_panel import (
    keep,
    show_world_tab,
    showing_run,
    stop_playback,
    view_options,
)

QUESTIONS = {
    "state_after": "State after N",
    "stable": "Stability",
    "pattern": "Pattern",
    "count": "Cell count",
    "cycle": "Cycle",
}
WHAT = {  # one line under the picker: what the chosen question asks
    "state_after": "What does the world look like after N generations?",
    "stable": "Does the world stop changing, and from which generation?",
    "pattern": "Does a pattern of cells occur, and first in which generation?",
    "count": "How many cells are in a given state after N generations?",
    "cycle": "Does the world repeat itself? From when, and every how many generations?",
}
STATUS_BADGES = {"confirmed": "green", "not_found": "orange", "not_applicable": "gray"}


def question_title(answer: Answer) -> str:
    """The question as it was asked, for the list of answers."""
    p = answer.params
    if answer.question == "state_after":
        return f"State after {p.get('n', 0):,} generations"
    if answer.question == "count":
        return f"Cells in state '{p.get('state', '?')}' after {p.get('n', 0):,} generations"
    if answer.question == "pattern":
        turned = ", also rotated or reflected" if p.get("transforms") else ""
        return f"Does the pattern occur{turned}?"
    if answer.question == "stable":
        return "Does the world become stable?"
    return "Does the world enter a cycle?"


def status_label(answer: Answer) -> str:
    if answer.status == "confirmed":
        return "Answered"
    if answer.status == "not_found":
        limit = f" within {answer.limit:,} generations" if answer.limit is not None else ""
        return f"Not found{limit}"
    return "Not applicable"


def badges_line(answer: Answer) -> str:
    """The answer's status as a badge (Markdown), and a second one for random rules."""
    line = f":{STATUS_BADGES.get(answer.status, 'gray')}-badge[{status_label(answer)}]"
    if answer.observed:  # random rules: the text explains it, the badge makes it scannable
        line += " :gray-badge[This seed only]"
    return line


def _show_generation(g: int) -> None:
    ss = st.session_state
    stop_playback()
    ss.view_gen = g
    show_world_tab()


def _show_button(run: Run, answer: Answer, key: str) -> None:
    g = answer.generation
    if g is None or g not in view_options(run):
        return
    st.button(
        f"Show generation {g:,} in the World tab",
        key=key,
        type="tertiary",
        on_click=_show_generation,
        args=(g,),
    )


# --- asking ---------------------------------------------------------------------------------


def _pattern_inputs(run: Run) -> dict:
    symbols = ", ".join(f"{s.symbol} {s.name}" for s in run.automaton.states)
    text = st.text_area(
        "Pattern",
        height=110,
        placeholder=". # .\n. . #\n# # #",
        help="One row per line, one symbol per cell; spaces are optional. A pattern as big "
        "as the world is compared with the whole world.",
        **keep("q_pattern", ""),
    )
    st.caption(f"Symbols: {symbols}, and ? for any state.")
    turned = st.checkbox("Also look for it rotated or reflected", **keep("q_turn", False))
    return {"text": text, "transforms": turned}


def _inputs(run: Run, question: str) -> tuple[dict, bool]:
    """Draw the question's inputs and the Ask button: (keyword arguments, Ask pressed)."""
    a = run.automaton
    kwargs: dict = _pattern_inputs(run) if question == "pattern" else {}
    with st.container(horizontal=True, vertical_alignment="bottom"):
        if question in ("state_after", "count"):
            kwargs["n"] = int(
                st.number_input(
                    "Generation N",
                    min_value=0,
                    step=1,
                    width=170,
                    **keep("q_n", run.last_generation),
                )
            )
        if question == "count":
            names = a.state_names
            first = next((s for s in reversed(names) if s != a.default_state), names[0])
            if st.session_state.get("_saved_q_state") not in names:
                st.session_state["_saved_q_state"] = first
            kwargs["state"] = st.selectbox("State", names, width=200, **keep("q_state", first))
        kwargs["limit"] = int(
            st.number_input(
                "Search up to generation",
                min_value=0,
                step=1000,
                width=200,
                help="How far a question may compute past the run. The generations the run "
                "already has are always included.",
                **keep("q_limit", DEFAULT_LIMIT),
            )
        )
        asked = st.button("Ask", key="ask")
    return kwargs, asked


ASK = {
    "state_after": state_after,
    "stable": stable_answer,
    "pattern": find_pattern,
    "count": count_cells,
    "cycle": cycle_answer,
}


def _ask(run: Run, question: str, kwargs: dict) -> str | None:
    """Answer the question and add the answer to the run; the error message if it can't be."""
    try:
        with st.spinner("Looking through the generations..."):
            answer = ASK[question](run, **kwargs)
    except (AnalysisError, SimulationError) as exc:
        return str(exc)
    run.analyses.append(answer)
    return None


# --- the tab --------------------------------------------------------------------------------


def _figure(run: Run, answer: Answer) -> None:
    """The entry's slide: the generation it is about, with the counted state or the pattern's
    match picked out, if it can be shown."""
    grid = answer_grid(run, answer) if answer.status == "confirmed" else None
    if grid is None:
        return
    alt = f"{run.automaton.name} at generation {answer.generation:,}"
    if answer.question == "count":
        state = run.automaton.state_names.index(answer.params.get("state", ""))
        image = highlight_state(run, grid, state)
        alt += f", cells in state '{answer.params.get('state')}' picked out"
    elif answer.question == "pattern":
        mask = match_mask(run, answer, grid.shape)
        if mask is None:  # "No, never": nothing to point at
            return
        image = outline_match(run, grid, mask)
        alt += ", the first match outlined"
    else:
        image = render(run.automaton, grid, thumb_cell(grid.shape[1]))
    height, width = image.shape[:2]
    st.html(  # a print of the slide, taped into the notebook
        f'<figure class="cl-taped"><img class="cl-grid" src="{png_data_uri(image)}" '
        f'width="{width}" height="{height}" alt="{html.escape(alt)}"></figure>'
    )
    if answer.generation is not None and answer.generation > run.last_generation:
        st.caption(
            f"Generation {answer.generation:,} is after the end of the run, so it is shown "
            "here. Continue the run to browse it."
        )


def _entry(run: Run, index: int) -> None:
    """One notebook entry: its number and question, the answer's first sentence set large,
    the rest of the answer, and its figure: a slide beside the text or a timeline under it."""
    answer = run.analyses[index]
    lead, rest = split_headline(answer.text)
    timeline = timeline_svg(answer)
    with st.container(key=f"entry_{index}"):
        if timeline:  # a wide diagram under the text
            text, figure = st.container(), None
        else:  # a slide beside the text
            text, figure = st.columns([3, 2], gap="medium", vertical_alignment="top")
        with text:
            st.markdown(
                f'<span class="cl-step-n">{index + 1}</span> **{question_title(answer)}** '
                f"{badges_line(answer)}",
                unsafe_allow_html=True,
            )
            st.html(f'<p class="cl-entry-lead">{html.escape(lead)}</p>')
            if rest:
                st.markdown(rest)
            if timeline:
                st.html(timeline)
            key = "answer_show" if index == len(run.analyses) - 1 else f"show_earlier_{index}"
            _show_button(run, answer, key=key)
        if figure is not None:
            with figure:
                _figure(run, answer)


def _notebook(run: Run) -> None:
    with st.container(key="notebook"):
        count = len(run.analyses)
        experiment, run_line, date = (
            f'<span class="cl-page-field"><span>{label}</span> <b>{html.escape(value)}</b></span>'
            for label, value in page_header(run)
        )
        st.html(  # Experiment and Date on the first line, Run and the count on the second
            f'<div class="cl-page-head">{experiment}{date}{run_line}'
            f'<span class="cl-notebook-n">{plural(count, "answer")}, newest first</span></div>'
        )
        if not count:
            st.markdown(
                "Nothing written yet. Pick a question above and press **Ask**: each answer is "
                "written here, with the generation it is about."
            )
            return
        for i in range(count - 1, -1, -1):
            _entry(run, i)
        if run.meta.get("folder"):
            st.caption("Answers are saved with the run the next time you press Save run.")
        else:
            st.caption("Answers are saved with the run when you press Save run.")


def analysis_tab(automaton: Automaton | None, setting: dict | None) -> None:
    ss = st.session_state
    if not showing_run(automaton, setting):
        if ss.get("run") is None:
            empty_bench(
                "notebook", "Questions are about a run. Run the automaton, then ask them here."
            )
        else:
            empty_bench(
                "notebook",
                "The settings have changed since the last run. Run again to ask about the new "
                "world, or return to the run's settings to see its answers.",
            )
        return
    run: Run = ss.run
    question = st.segmented_control(
        "Question",
        list(QUESTIONS),
        format_func=QUESTIONS.get,
        required=True,
        **keep("q_kind", "state_after"),
    )
    st.caption(WHAT[question])
    kwargs, asked = _inputs(run, question)
    if asked and (error := _ask(run, question, kwargs)):
        st.error(error)  # shown once, next to the inputs it is about
    _notebook(run)
