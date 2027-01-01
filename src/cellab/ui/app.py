"""CelLab graphical interface. Run from the repository folder:

    streamlit run src/cellab/ui/app.py

Entry point: page setup, styling, the logo and the top navigation. The pages are scripts in
app_pages/ (Lab: define, run and view an automaton; Saved runs). New areas (the neural-network
results, ...) become new pages here; see DESIGN.md at the repository root.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from cellab.ui.components import inject_css
from cellab.ui.run_panel import settle_growth

HERE = Path(__file__).parent

st.set_page_config(page_title="CelLab", page_icon=str(HERE / "static" / "mark.svg"), layout="wide")
inject_css()
st.logo(str(HERE / "static" / "logo.svg"), size="medium")

page = st.navigation(
    [
        st.Page("app_pages/lab.py", title="Lab", icon=":material/biotech:", default=True),
        st.Page("app_pages/saved_runs.py", title="Saved runs", icon=":material/folder_open:"),
        st.Page("app_pages/experiment.py", title="Experiment", icon=":material/model_training:"),
    ],
    position="top",
)
st.session_state.setdefault("page", None)
st.session_state.previous_page, st.session_state.page = st.session_state.page, page.url_path
settle_growth()
page.run()
