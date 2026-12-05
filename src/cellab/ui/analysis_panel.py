"""Lab page, Analysis tab: ask the five questions about the run shown in the World tab.

Answers are added to the run (`Run.analyses`), so they are listed here and saved with Save run.
Asking never changes the run: generations after its last one come from a private continuation.
"""

from __future__ import annotations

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
from cellab.engine import Run, SimulationError
from cellab.model import Automaton
from cellab.ui.run_panel import (
    keep,
    show_grid,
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


def heading(answer: Answer, strong: bool) -> str:
    """The question, then its status as a badge, on one line (Markdown)."""
    title = question_title(answer)
    line = f"**{title}**" if strong else title
    line += f" :{STATUS_BADGES.get(answer.status, 'gray')}-badge[{status_label(answer)}]"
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
        with st.spinner("Working out the answer..."):
            answer = ASK[question](run, **kwargs)
    except (AnalysisError, SimulationError) as exc:
        return str(exc)
    run.analyses.append(answer)
    return None


# --- the tab --------------------------------------------------------------------------------


def _latest(run: Run, answer: Answer) -> None:
    with st.container(key="answer", gap="xsmall"):
        st.markdown(heading(answer, strong=True))
        st.markdown(answer.text)
        if answer.grid is not None and answer.generation not in view_options(run):
            # computed past the end of the run: not in the World tab, so shown here
            show_grid(
                run.automaton,
                answer.grid,
                alt=f"{run.automaton.name} at generation {answer.generation}",
            )
            st.caption(
                f"Generation {answer.generation:,} is after the end of the run, so it is shown "
                "here. Continue the run to browse it."
            )
        _show_button(run, answer, key="answer_show")


def _earlier(run: Run) -> None:
    earlier = run.analyses[:-1]
    if not earlier:
        return
    st.markdown(f"**Earlier answers**, newest first ({len(earlier)})")
    for i in range(len(earlier) - 1, -1, -1):
        answer = earlier[i]
        with st.container(key=f"earlier_{i}", gap="xxsmall"):
            st.markdown(heading(answer, strong=False))
            st.caption(answer.text)
            _show_button(run, answer, key=f"show_earlier_{i}")


def analysis_tab(automaton: Automaton | None, setting: dict | None) -> None:
    ss = st.session_state
    if not showing_run(automaton, setting):
        if ss.get("run") is None:
            st.markdown("Questions are about a run. Run the automaton, then ask them here.")
        else:
            st.markdown(
                "The settings have changed since the last run. Run again to ask about the new "
                "world, or return to the run's settings to see its answers."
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
    if run.analyses:
        _latest(run, run.analyses[-1])
        _earlier(run)
        if run.meta.get("folder"):
            st.caption("Answers are saved with the run the next time you press Save run.")
        else:
            st.caption("Answers are saved with the run when you press Save run.")
