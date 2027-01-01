"""Step 1 of the Lab page (where the automaton comes from) and the Definition / JSON tabs.

Every way of getting a definition (English text, known automaton, form, JSON) ends in
the same JSON and the same validator.
"""

from __future__ import annotations

import codecs
import json
import re

import streamlit as st

from cellab.model import (
    Automaton,
    ValidationResult,
    automaton_to_dict,
    to_json,
    validate_json,
)
from cellab.presets import preset_ids, preset_path
from cellab.ui.build_form import (
    builder_section,
    clear_form_control,
    init_form_state,
    load_form,
    reopen_form,
)
from cellab.ui.builder import WORLD_PATH, definition_from_form, form_from_definition
from cellab.ui.components import empty_bench, no_spellcheck, plain, render_issues, showing
from cellab.ui.order_slip import english_of, order_slip, write_description
from cellab.ui.run_logic import culture_png
from cellab.ui.specimen import specimen_html

SOURCES = {"describe": "Describe", "preset": "Known automata", "build": "Build", "json": "JSON"}
DEFAULT_PRESET = "game-of-life"
JSON_PLACEHOLDER = """{
  "name": "My automaton",
  "grid": { "width": 40, "height": 30 },
  ...
}"""


@st.cache_data
def preset_text(preset_id: str) -> str:
    return preset_path(preset_id).read_text(encoding="utf-8")


@st.cache_data
def preset_name(preset_id: str) -> str:
    result = validate_json(preset_text(preset_id))
    return result.automaton.name if result.ok else preset_id


@st.cache_data
def dish_css(preset_ids: tuple[str, ...]) -> str:
    """Each known automaton's petri dish in the picker: a picture of its culture, grown from its
    default world, as the background of its radio option (the rest is in components.CSS)."""
    rules = []
    for i, preset_id in enumerate(preset_ids, 1):
        automaton = validate_json(preset_text(preset_id)).automaton
        if automaton is not None:
            rules.append(
                f".st-key-preset_id [role=radiogroup] > div:nth-child({i}) label::before "
                f'{{ --culture: url("{culture_png(automaton)}"); }}'
            )
    return "<style>" + "".join(rules) + "</style>"


# --- state ----------------------------------------------------------------------------------
# Streamlit forgets a widget's value while the widget is not shown (e.g. the JSON editor while a
# known automaton is selected, or every Lab widget while another page is open). The user's
# choices therefore live in plain keys ("source_choice", "preset_choice", "json_draft");
# `showing()` puts them back into the widget keys ("source", "preset_id", "json_text") when the
# widget is drawn.


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("source_choice", "preset")
    ss.setdefault("preset_choice", DEFAULT_PRESET)
    ss.setdefault("json_draft", "")
    ss.setdefault("describe_draft", "")
    init_form_state()


def current_source() -> str:
    return st.session_state.source_choice


def edited_form() -> int | None:
    """Which automaton is being edited in the form; None while it comes from somewhere else."""
    ss = st.session_state
    return ss.get("form_loads", 0) if current_source() == "build" else None


def enter_lab() -> None:
    """Called when the Lab page is opened from another page: the form's widgets and tables were
    forgotten there, so the form is loaded again from its saved values."""
    if current_source() == "build":
        reopen_form(st.session_state.form)


def _set_source(source: str) -> None:
    st.session_state.source = st.session_state.source_choice = source


def _set_json(text: str) -> None:
    st.session_state.json_text = st.session_state.json_draft = text


# --- callbacks (run before the script reruns, so they may set widget state) -----------------


def _edit_preset_as_json() -> None:
    _set_json(preset_text(st.session_state.preset_choice))
    _set_source("json")


def _edit_in_form(definition: dict) -> None:
    form, _ = form_from_definition(definition)
    load_form(form)
    _set_source("build")


def _edit_preset_in_form() -> None:
    _edit_in_form(json.loads(preset_text(st.session_state.preset_choice)))


def _edit_json_in_form() -> None:
    _edit_in_form(json.loads(st.session_state.json_draft))


def _edit_as_json(text: str) -> None:
    _set_json(text)
    _set_source("json")


def _edit_form_as_json() -> None:
    data, _ = definition_from_form(st.session_state.form)
    _set_json(json.dumps(data, indent=2) + "\n")
    _set_source("json")


def _edit_in_english(automaton: Automaton, text: str) -> None:
    write_description(automaton, text)
    _set_source("describe")


def _on_source_change() -> None:
    source = st.session_state.source_choice = st.session_state.source
    if source == "json" and not st.session_state.json_draft.strip():
        _set_json(preset_text(st.session_state.preset_choice))
    elif source == "build":
        reopen_form(st.session_state.form)


def _on_preset_change() -> None:
    st.session_state.preset_choice = st.session_state.preset_id


def _on_json_edit() -> None:
    st.session_state.json_draft = st.session_state.json_text


def decoded(data: bytes) -> str:
    """The text of an uploaded file: UTF-8, or UTF-16 as some Windows programs save it."""
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    return data.decode("utf-16" if utf16 else "utf-8-sig", errors="replace")


def _on_upload() -> None:
    uploaded = st.session_state.get("upload")
    if uploaded is not None:
        _set_json(decoded(uploaded.getvalue()))


# --- step 1 ---------------------------------------------------------------------------------


def _english_button(result: ValidationResult) -> None:
    english = english_of(result.automaton) if result.ok else None
    if english is None:
        reason = "Fix the definition first."
    elif english.text is None:
        reason = f"This automaton can not be written in sentences. {english.reason}"
    else:
        reason = None
    st.button(
        "Edit in English",
        on_click=_edit_in_english,
        args=(result.automaton, english.text if english else None),
        disabled=reason is not None,
        help=reason or "Write this automaton as sentences in Describe to change it there.",
    )


def automaton_section() -> ValidationResult | None:
    """Draw the source picker and the chosen source; return the checked definition."""
    with st.container(horizontal=True, vertical_alignment="center"):
        source = st.segmented_control(
            "Where the automaton comes from",
            options=list(SOURCES),
            format_func=SOURCES.get,
            required=True,
            **showing("source", st.session_state.source_choice, "default"),
            on_change=_on_source_change,
            label_visibility="collapsed",
        )
        if source == "build":
            st.space("stretch")
            clear_form_control()

    if source == "describe":
        result = order_slip()
        if result is not None and result.ok:
            definition = automaton_to_dict(result.automaton)
            _, reason = form_from_definition(definition)
            with st.container(horizontal=True):
                st.button(
                    "Edit in the form",
                    on_click=_edit_in_form,
                    args=(definition,),
                    disabled=reason is not None,
                    help=reason or "Copy what was read to the form builder to change it.",
                )
                st.button(
                    "Edit as JSON",
                    on_click=_edit_as_json,
                    args=(to_json(result.automaton),),
                    help="Copy what was read to the JSON editor to change it.",
                )
        return result

    if source == "preset":
        known = preset_ids()
        st.radio(
            "Known automaton",
            known,
            format_func=preset_name,
            **showing("preset_id", st.session_state.preset_choice, "index", known),
            on_change=_on_preset_change,
            horizontal=True,
        )
        st.html(dish_css(tuple(preset_ids())))
        result = validate_json(preset_text(st.session_state.preset_choice))
        with st.container(horizontal=True):
            st.button(
                "Edit in the form",
                on_click=_edit_preset_in_form,
                help="Copy this definition to the form builder to change it.",
            )
            st.button(
                "Edit as JSON",
                on_click=_edit_preset_as_json,
                help="Copy this definition to the JSON editor to change it.",
            )
            _english_button(result)
        return result

    if source == "build":
        # drawn as a protocol sheet held on a clipboard: the board, the paper on it
        with st.container(key="clipboard"), st.container(key="protocol"):
            result, _ = builder_section()
        render_issues(result, warnings=False)  # next to the form, whatever tab is open
        if result.ok:  # it changes step 2 below, so it is not left to the Definition tab
            for issue in (i for i in result.warnings if i.path == WORLD_PATH):
                st.warning(plain(issue.message))
        with st.container(horizontal=True):
            st.button(
                "Edit as JSON",
                on_click=_edit_form_as_json,
                help="Copy what the form produces to the JSON editor.",
            )
            _english_button(result)
        return result

    st.file_uploader(
        "Upload a definition", type="json", key="upload", on_change=_on_upload, max_upload_size=1
    )
    no_spellcheck("json_field").text_area(
        "Definition (JSON)",
        **showing("json_text", st.session_state.json_draft),
        on_change=_on_json_edit,
        height=380,
        placeholder=JSON_PLACEHOLDER,
        help="Edit freely: the definition is checked every time you leave the field "
        "(or press Ctrl+Enter).",
    )
    text = st.session_state.json_draft
    if not text.strip():
        return None
    result = validate_json(text)
    render_issues(result, warnings=False)
    if result.ok:
        _, reason = form_from_definition(json.loads(text))
        with st.container(horizontal=True):
            st.button(
                "Edit in the form",
                on_click=_edit_json_in_form,
                disabled=reason is not None,
                help=reason or "Copy this definition to the form builder.",
            )
            _english_button(result)
    return result


# --- Definition and JSON tabs ---------------------------------------------------------------


@st.cache_data(max_entries=50)
def _specimen(automaton: Automaton) -> str:
    """The slide and its catalogue card (cached: growing the culture runs a short simulation)."""
    return specimen_html(automaton, culture_png(automaton, 240))


def definition_tab(result: ValidationResult | None) -> None:
    if result is None:
        empty_bench(
            "slide",
            "No definition yet. Describe an automaton in English, pick a known one, build one with "
            "the form, or paste or upload a JSON definition in step 1.",
        )
        return
    if current_source() != "describe":  # the order slip shows them, next to the text
        render_issues(result)
    elif not result.ok:
        empty_bench("slide", "Fix the description in step 1, as the messages under it say.")
    if result.ok:
        st.html(_specimen(result.automaton))


def json_tab(result: ValidationResult | None) -> None:
    if result is None or not result.ok:
        empty_bench("printout", "The checked definition appears here once it has no errors.")
        return
    text = to_json(result.automaton)
    slug = re.sub(r"[^a-z0-9]+", "-", result.automaton.name.lower()).strip("-") or "automaton"
    st.download_button("Download JSON", text, file_name=f"{slug}.json", mime="application/json")
    lines = len(text.splitlines())
    with st.container(key="printout"):  # the definition as a printout on continuous paper
        st.html(
            '<div class="cl-print-head"><span>CelLab definition printout</span>'
            f"<span>{slug}.json, {lines} lines</span></div>"
        )
        st.code(text, language="json", wrap_lines=True)
