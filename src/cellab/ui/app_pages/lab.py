# Lab page: define an automaton and its initial world on the left; run it and look at the result
# on the right (run toolbar above the World / Analysis / Definition / JSON tabs). See DESIGN.md.

import streamlit as st

from cellab.ui.analysis_panel import analysis_tab
from cellab.ui.components import step_heading
from cellab.ui.definition_panel import (
    automaton_section,
    current_source,
    definition_tab,
    edited_form,
    enter_lab,
    init_state,
    json_tab,
)
from cellab.ui.run_panel import (
    adopt_opened_run,
    run_toolbar,
    showing_run,
    world_section,
    world_tab,
)

ss = st.session_state
init_state()
if ss.get("previous_page") != ss.get("page"):  # opened from another page (or first visit)
    enter_lab()

st.html('<h1 class="cl-sr">Lab</h1>')  # the steps are the visible headings

# building needs room for the tables; otherwise the result gets the wider column
ratio = [3, 2] if current_source() == "build" else [2, 3]
left, right = st.columns(ratio, gap="large")

with left:
    mark_automaton = step_heading(1, "Automaton")
    result = automaton_section()
    automaton = result.automaton if result is not None else None
    mark_automaton(automaton is not None)
    mark_world = step_heading(2, "Initial world")
    world, setting = None, None
    if automaton is None:
        st.caption("Choose a valid automaton first.")
    else:
        world, setting = world_section(automaton, edited_form())
    mark_world(world is not None)

adopt_opened_run(automaton, setting)

with right:
    if automaton is not None or showing_run(automaton, setting):
        run_toolbar(automaton, world, setting)
    # a keyed tab bar: code can switch to the World tab (after Run, Continue, Open run)
    ss.setdefault("result_tab", "World")
    world_view, analysis_view, definition_view, json_view = st.tabs(
        ["World", "Analysis", "Definition", "JSON"], key="result_tab", on_change="rerun"
    )
    with world_view:
        world_tab(automaton, world, setting)
    with analysis_view:
        analysis_tab(automaton, setting)
    with definition_view:
        definition_tab(result)
    with json_view:
        json_tab(result)
