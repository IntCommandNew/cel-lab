"""Lab page: initial world (step 2), the run toolbar and the World tab; the Saved runs page."""

from __future__ import annotations

import html
import math
import os
import re
import secrets
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from threading import Lock

import numpy as np
import streamlit as st
from streamlit.runtime.scriptrunner import RerunException, StopException

from cellab.engine import (
    Run,
    RunSettings,
    SimulationError,
    WorldError,
    empty_world,
    needs_rng,
    simulate,
    world_from_text,
)
from cellab.model import Automaton
from cellab.storage import (
    DEFAULT_ROOT,
    StorageError,
    delete_run,
    list_runs,
    load_run,
    save_run,
)
from cellab.ui.components import empty_bench, no_spellcheck, plain, showing, swatch
from cellab.ui.draw_widget import draw_widget
from cellab.ui.recorder import recorder_html
from cellab.ui.run_gif import SPEEDS, gif_generations, gif_name, gif_note, run_gif
from cellab.ui.run_logic import (
    DEFAULT_PLAY_DELAY,
    PLAY_DELAYS,
    apply_strokes,
    build_world,
    chart_colors,
    default_world,
    dish_png,
    drawing_text,
    drawing_world,
    example_pattern,
    friendly_date,
    generations_label,
    match_runs,
    neighbour_view,
    next_view,
    png_data_uri,
    render,
    run_dish,
    run_label,
    scale_cells,
    short_name,
    space_time,
)
from cellab.ui.specimen import stain_chips

WORLD_KINDS = {"random": "Random", "centre": "Centre cell", "text": "Text", "draw": "Draw"}
# a pictogram for each way to inoculate the slide: scattered cells, one cell, typed rows, a brush
WORLD_ICONS = {
    "random": ":material/grain:",
    "centre": ":material/filter_center_focus:",
    "text": ":material/keyboard:",
    "draw": ":material/brush:",
}
HISTORY = {"all": "Every generation", "every": "Every k-th", "final": "Only the last"}
MAX_GUI_GENERATIONS = 10_000
PROGRESS_AFTER = 0.7  # seconds; a shorter run only shows the spinner
PROGRESS_EVERY = 0.25  # seconds between two updates of the progress bar


# --- keeping widget values while the widget is hidden ----------------------------------------


def _save(key: str) -> None:
    st.session_state[f"_saved_{key}"] = st.session_state[key]


def keep(key: str, default, arg: str = "value", options: Sequence | None = None) -> dict:
    """Widget kwargs that keep the value across reruns where the widget is not drawn. `arg` and
    `options` are for `showing`."""
    saved = f"_saved_{key}"
    value = st.session_state.setdefault(saved, default)
    return {"on_change": _save, "args": (key,), **showing(key, value, arg, options)}


def _world_owner(automaton: Automaton) -> str:
    # the name and the suggested world: editing a definition's initial_world resets the settings
    return f"{automaton.name}|{default_world(automaton)}"


def _reset_world_settings(automaton: Automaton, edited: bool) -> None:
    """A different automaton gets its own default world (e.g. a centre cell for Rule 30). One
    that is only `edited` (renamed, a new state) keeps a world the user typed or drew; if its
    symbols are no longer all known, step 2 says which."""
    ss = st.session_state
    text, kind = ss.get("_saved_w_text", ""), ss.get("_saved_w_kind")
    typed = edited and text.strip() and text != ss.get("_world_text")
    for key in [k for k in ss if str(k).startswith("_saved_w_")]:
        del ss[key]
    if typed:
        ss["_saved_w_text"] = text
        if kind in ("text", "draw"):
            ss["_saved_w_kind"] = kind
    ss._world_for = _world_owner(automaton)
    ss._world_text = default_world(automaton).get("text", "")  # the suggested one, not typed


def runs_root() -> str:
    return os.environ.get("CELLAB_RUNS_DIR") or str(DEFAULT_ROOT)


# --- step 2: initial world ------------------------------------------------------------------


def _default_shares(automaton: Automaton, default: dict) -> dict[str, float]:
    others = [s for s in automaton.state_names if s != automaton.default_state]
    if "probabilities" in default:  # empty: every cell in the default state
        return default["probabilities"] or dict.fromkeys(others, 0.0)
    return dict.fromkeys(others, round(0.3 / max(len(others), 1), 3))


def _centre_state(automaton: Automaton, default: dict) -> str:
    """The centre cell's state: the saved choice if still valid, else the suggested one."""
    ss = st.session_state
    names = [s for s in automaton.state_names if s != automaton.default_state]
    names = names or [automaton.default_state]
    first = default["state"] if default.get("state") in names else names[-1]
    if ss.get("_saved_w_centre") not in names:
        ss["_saved_w_centre"] = first
    return first


def _saved_setting(automaton: Automaton, kind: str, default: dict) -> dict:
    """The Random or Centre cell setting as last entered, also when its widgets are hidden."""
    ss = st.session_state
    if kind == "random":
        shares = _default_shares(automaton, default)
        probabilities = {n: ss.get(f"_saved_w_p_{n}", float(v)) for n, v in shares.items()}
        seed = int(ss.get("_saved_w_seed", default.get("seed", 1)))
        return {"kind": "random", "probabilities": probabilities, "seed": seed}
    _centre_state(automaton, default)
    return {"kind": "centre", "state": ss["_saved_w_centre"]}


def key_class(key: str) -> str:
    """The CSS class Streamlit gives a keyed widget (other characters become '-')."""
    return "st-key-" + re.sub(r"[^a-zA-Z0-9_-]", "-", key.strip())


def _share_label_css(automaton: Automaton, names: list[str]) -> str:
    """Each share field's label starts with its state's stain swatch."""
    colors = {s.name: s.color for s in automaton.states}
    rules = "".join(
        f".{key_class(f'w_p_{n}')} [data-testid='stWidgetLabel'] p::before "
        f"{{ background: {colors[n]}; }}"
        for n in names
    )
    return f"<style>{rules}</style>"


def _mix_html(automaton: Automaton, shares: dict[str, float]) -> str:
    """The inoculum as a strip of stain, one band per state in proportion to its share, and the
    same mix in words. Over 100 % there is no strip: the error under it says why."""
    colors = {s.name: s.color for s in automaton.states}
    rest = 1.0 - sum(shares.values())
    parts = [(n, v) for n, v in shares.items() if v > 0]
    if rest < -1e-9:
        return ""
    parts.append((automaton.default_state, max(rest, 0.0)))
    bands = "".join(
        f'<span style="flex:{v:.4f};background:{colors[n]}"></span>' for n, v in parts if v > 0
    )
    words = " ".join(
        f'<span class="cl-item">{swatch(colors[n])}{html.escape(n)} <b>{v * 100:.3g}%</b>'
        f"{',' if i < len(parts) else ''}</span>"
        for i, (n, v) in enumerate(parts, 1)
    )
    return (
        f'<div class="cl-mix"><div class="cl-mix-strip" aria-hidden="true">{bands}</div>'
        f'<p class="cl-world-note">{words}</p></div>'
    )


def _new_seed(current: int) -> None:
    seed = current
    while seed == current:
        seed = secrets.randbelow(10_000)
    st.session_state["w_seed"] = st.session_state["_saved_w_seed"] = seed


# --- Draw: the drawing is the Text option's text, kept as the whole grid of symbols ----------

DRAW_KEY = "w_draw"  # the drawing widget's state: the chosen brush and the last stroke
START_FROM = {"empty": "Empty world", "random": "Random world", "centre": "Centre cell"}


def _set_drawing(automaton: Automaton, world: np.ndarray) -> None:
    st.session_state["_saved_w_text"] = drawing_text(automaton, world)


def _on_stroke(automaton: Automaton) -> None:
    ss = st.session_state
    sent = ss[DRAW_KEY].stroke
    if not sent:
        return
    ss["_saved_w_text"], ss["_draw_ack"] = apply_strokes(
        automaton, ss.get("_saved_w_text", ""), sent.get("strokes") or [], ss.get("_draw_ack", 0)
    )


def _start_drawing_from(automaton: Automaton, default: dict) -> None:
    choice = st.session_state.get("w_draw_from")
    if choice == "empty":
        world = empty_world(automaton)
    elif choice in ("random", "centre"):
        world = build_world(automaton, _saved_setting(automaton, choice, default))
    else:
        return
    _set_drawing(automaton, world)
    st.session_state.draw_edit = True


def _clear_drawing(automaton: Automaton) -> None:
    _set_drawing(automaton, empty_world(automaton))
    st.session_state.draw_edit = True


def _edit_drawing() -> None:
    st.session_state.draw_edit = True
    show_world_tab()


def _draw_section(automaton: Automaton, default: dict) -> str:
    """Step 2 for Draw: hints and the button back to the canvas; returns the drawing's text."""
    ss = st.session_state
    text = ss["_saved_w_text"]
    world = drawing_world(automaton, text)
    if text.strip():
        try:
            world_from_text(automaton, text)
        except WorldError:
            st.warning(
                "The text world could not be read, so the drawing starts from an empty world. "
                "Painting replaces the text."
            )
    st.caption(
        "Paint on the grid in the World tab: drag to paint, or use the keyboard (arrow keys "
        "move, Space paints). The drawing is kept as text, so the Text option shows it too."
    )
    return drawing_text(automaton, world)


def draw_stage(automaton: Automaton, world: np.ndarray, default: dict | None = None) -> None:
    """The drawing widget on the stage, with Clear and Start from below it."""
    ss = st.session_state
    default = default or default_world(automaton)
    names = automaton.state_names
    others = [i for i, n in enumerate(names) if n != automaton.default_state]
    brush = (ss.get(DRAW_KEY) or {}).get("brush")
    if not isinstance(brush, int) or not 0 <= brush < len(names):
        brush = others[0] if others else 0
    draw_widget(
        automaton,
        world,
        brush,
        ss.get("_draw_ack", 0),
        key=DRAW_KEY,
        on_stroke=lambda: _on_stroke(automaton),
        on_brush=lambda: None,
    )
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button(
            "Clear",
            icon=":material/ink_eraser:",
            help=f"Set every cell to {plain(automaton.default_state)}.",
            on_click=_clear_drawing,
            args=(automaton,),
        )
        st.menu_button(
            "Start from",
            list(START_FROM),
            format_func=START_FROM.get,
            key="w_draw_from",
            help="Replace the drawing with another initial world (Random and Centre cell use "
            "their current settings), then paint on it.",
            on_click=_start_drawing_from,
            args=(automaton, default),
        )


def world_section(automaton: Automaton, form: int | None = None) -> tuple[np.ndarray | None, dict]:
    """Draw the initial-world settings; return generation 0 (None if invalid) and the setting.
    `form`: which automaton the Build form holds, None when it comes from elsewhere."""
    ss = st.session_state
    if ss.get("_world_for") != _world_owner(automaton):
        edited = form is not None and form == ss.get("_world_form")
        _reset_world_settings(automaton, edited)
    ss._world_form = form
    default = default_world(automaton)
    kind = st.segmented_control(
        "How the world starts",
        list(WORLD_KINDS),
        format_func=lambda k: f"{WORLD_ICONS[k]} {WORLD_KINDS[k]}",
        required=True,
        label_visibility="collapsed",
        **keep("w_kind", default["kind"], "default"),
    )
    others = [s for s in automaton.state_names if s != automaton.default_state]
    setting: dict = {"kind": kind}
    ss.setdefault("_saved_w_text", default.get("text", ""))  # shared by Text and Draw
    if kind == "random":
        shares = _default_shares(automaton, default)
        st.html(_share_label_css(automaton, others))
        with st.container(horizontal=True, vertical_alignment="bottom", key="inoculum"):
            probabilities = {}
            for name in others:
                probabilities[name] = st.number_input(
                    f"Share of {plain(name)}",
                    min_value=0.0,
                    max_value=1.0,
                    step=0.05,
                    format="%g",  # 0.005 stays 0.005 instead of showing as 0.01
                    width=150,
                    **keep(f"w_p_{name}", float(shares.get(name, 0.0))),
                )
            seed = st.number_input(
                "Seed",
                min_value=0,
                step=1,
                width=150,
                help="Same seed, same world.",
                **keep("w_seed", int(default.get("seed", 1))),
            )
            st.button(
                "New seed",
                icon=":material/casino:",
                help="Another random world with the same shares.",
                on_click=_new_seed,
                args=(int(seed),),
            )
        if mix := _mix_html(automaton, probabilities):
            st.html(mix)
        setting |= {"probabilities": probabilities, "seed": int(seed)}
    elif kind == "centre":
        names = others or [automaton.default_state]
        first = _centre_state(automaton, default)
        state = st.selectbox(
            "State of the centre cell", names, **keep("w_centre", first, "index", names)
        )
        colors = {s.name: s.color for s in automaton.states}
        st.html(
            f'<p class="cl-world-note">One {swatch(colors[state])}<b>{html.escape(state)}</b> '
            f"cell in the centre; the rest are {swatch(colors[automaton.default_state])}"
            f"<b>{html.escape(automaton.default_state)}</b>.</p>"
        )
        setting["state"] = state
    elif kind == "draw":
        setting["text"] = _draw_section(automaton, default)
    else:
        text = no_spellcheck("text_field").text_area(
            "World as text",
            height=150,
            placeholder=example_pattern(automaton),  # one symbol per square of the paper
            help="One row per line, one symbol per cell; spaces are optional. Smaller than the "
            "grid is fine: it is placed in the centre.",
            **keep("w_text", default.get("text", "")),
        )
        st.html(f'<div class="cl-chips cl-world-key">{stain_chips(automaton)}</div>')
        setting["text"] = text
        if not text.strip():
            # nothing typed yet is a blank page, not a mistake: say what to do, no error tag
            st.html(
                '<p class="cl-world-note cl-world-hint">Type the world here: one row per line, '
                "one symbol per square, as in the example. A smaller pattern is placed in the "
                f"centre; the cells around it are <b>{html.escape(automaton.default_state)}</b>."
                "</p>"
            )
            return None, setting
    try:
        return build_world(automaton, setting), setting
    except WorldError as exc:
        st.error(plain(str(exc)))
        return None, setting


# --- step 3: run ----------------------------------------------------------------------------


def showing_run(automaton: Automaton | None, setting: dict | None) -> bool:
    """The run is shown only for the automaton and world settings it was made with; after a
    change, the World tab previews the new initial world instead."""
    ss = st.session_state
    return ss.get("run") is not None and ss.get("run_context") == (automaton, setting)


def adopt_opened_run(automaton: Automaton | None, setting: dict | None) -> None:
    """A run opened on the Saved runs page is shown until the Lab's settings are changed."""
    if st.session_state.pop("adopt_run", False):
        st.session_state.run_context = (automaton, setting)


def _run_options(automaton: Automaton) -> RunSettings:
    """Rarely changed settings, kept in a popover so the toolbar stays one row."""
    with st.popover(
        "Options",
        icon=":material/tune:",
        help="Which generations are stored"
        + (" and the seed for random rules." if needs_rng(automaton) else "."),
    ):
        history = st.segmented_control(
            "Keep",
            list(HISTORY),
            format_func=HISTORY.get,
            required=True,
            help="Which generations are stored. Counts per state are recorded for every "
            "generation either way.",
            **keep("r_history", "all", "default"),
        )
        every = 1
        if history == "every":
            every = st.number_input("k", min_value=1, step=1, **keep("r_every", 10))
        seed = None
        if needs_rng(automaton):
            seed = int(
                st.number_input(
                    "Seed for random rules",
                    min_value=0,
                    step=1,
                    help="Same seed, same run.",
                    **keep("r_seed", 1),
                )
            )
    return RunSettings(history, int(every), seed)


def _mark_saved(run) -> None:
    """Remember that the run on the stage is on disk as it is now (see `run_status`)."""
    st.session_state.saved_mark = _run_mark(run)


def _run_mark(run) -> tuple:
    return run.meta.get("folder"), run.last_generation, len(run.analyses)


def _saved_as_it_is(run) -> bool:
    # a run without a folder was never saved, or its folder was discarded
    in_folder = run.meta.get("folder") is not None
    return in_folder and st.session_state.get("saved_mark") == _run_mark(run)


def run_status(automaton: Automaton | None, setting: dict | None) -> tuple[str, str]:
    """What the stage holds, for the control panel's status lamp: (kind, sentence)."""
    ss = st.session_state
    run = ss.get("run")
    if run is None:
        return "idle", "Not grown yet"
    if not showing_run(automaton, setting):
        return "changed", "Settings changed since the last run"
    grown = f"Grown to generation {run.last_generation:,}"
    if run.automaton != automaton:  # opened from Saved runs: not what step 1 holds
        grown = f"{run.automaton.name}: grown to generation {run.last_generation:,}"
    if _saved_as_it_is(run):
        return "saved", f"{grown}, saved"
    return "grown", f"{grown}, not saved"


def _status_lamp(kind: str, sentence: str) -> None:
    st.html(
        f'<div class="cl-status" role="status"><span class="cl-lamp cl-lamp-{kind}" '
        f'aria-hidden="true"></span>{html.escape(sentence)}</div>'
    )


def run_toolbar(
    automaton: Automaton | None, world: np.ndarray | None, setting: dict | None
) -> None:
    """The incubator's control panel above the stage: a status line with Options, then the
    generation counter, Run, Continue, Save run and GIF. Without an automaton in step 1 it is
    there for an opened run, which can still be continued."""
    ss = st.session_state
    with st.container(key="run_bar", gap="small"):
        with st.container(horizontal=True, vertical_alignment="center", key="run_bar_head"):
            status = st.empty()  # filled again last: Run, Continue or Save may change it
            with status:
                _status_lamp(*run_status(automaton, setting))
            with st.container(horizontal=True, horizontal_alignment="right"):
                settings = _run_options(automaton or ss.run.automaton)
        keys = dict(horizontal=True, vertical_alignment="center", gap="small", width="content")
        with st.container(horizontal=True, vertical_alignment="center", key="run_bar_keys"):
            start, pair = st.container(**keys), st.container(**keys)
        growing = st.empty()  # how far Run or Continue is, and Stop
        with start:
            # the label printed on the plate beside the counter window, as on an instrument;
            # the field keeps "Generations" as its accessible name
            st.html('<span class="cl-plate-label" aria-hidden="true">Generations</span>')
            # no min_value or max_value: a browser field outside its limits keeps showing the
            # typed number while Streamlit silently keeps the old one; explained below instead
            generations = st.number_input(
                "Generations",
                step=10,
                width=148,  # room for 10000 between the counter's buttons
                label_visibility="collapsed",
                **keep("r_generations", 50),
            )
            too_many = int(generations) > MAX_GUI_GENERATIONS
            too_few = int(generations) < 1
            _run_buttons(
                *(automaton, world, setting, settings, int(generations)),
                too_many or too_few,
                pair,
                growing,
            )
        with status:
            _status_lamp(*run_status(automaton, setting))
    if too_many:
        st.error(
            f"Enter {MAX_GUI_GENERATIONS:,} generations or fewer. For a longer run, press "
            "Continue after it, as often as you like."
        )
    if too_few:
        st.error("Enter 1 generation or more. The World tab shows the world before the first one.")
    if ss.get("run_error"):
        st.error(plain(ss.pop("run_error")))
    stopped, at = ss.get("run_stopped") or (None, 0)
    still_there = stopped is not None and stopped is ss.run and at == stopped.last_generation
    if still_there and showing_run(automaton, setting):
        st.info(f"Stopped at generation {at:,}. Continue goes on from there.")
    if ss.get("run_notice"):  # "Saved", "Opened": true until the run or the settings change
        if showing_run(automaton, setting) and _saved_as_it_is(ss.run):
            st.success(ss.run_notice)
        else:
            ss.run_notice = None
    if ss.pop("focus_run", False):
        _focus_run_bar()


def _focus_run_bar() -> None:
    """After *Open run* the browser is at the top of a new page with nothing focused: a keyboard
    or screen reader user goes on at the run that was opened."""
    st.html(
        """<script>
        const bar = document.querySelector(".st-key-run_bar");
        if (bar) { bar.tabIndex = -1; bar.focus({ preventScroll: true }); }
        </script>""",
        unsafe_allow_javascript=True,
    )


@dataclass
class Growth:
    """A run being computed. A click elsewhere meanwhile starts the script again in another
    thread, and the one that computes ends without reaching the session state; so it leaves its
    run here, where the new one waits for it instead of showing half of it."""

    lock: Lock = field(default_factory=Lock)
    done: tuple | None = None  # (the run, its run_context)
    stop: bool = False  # Stop was pressed
    stopped: bool = False  # ... before the last generation


def _growth() -> Growth:
    return st.session_state.setdefault("growth", Growth())


def _stop_growing() -> None:
    """Runs while the run is still being computed, in the script that the click started."""
    _growth().stop = True


def _watcher(growth: Growth, total: int) -> Callable[[int], bool]:
    """For a run that takes a while: a progress bar and Stop. The computing goes on when a click
    elsewhere has ended its script, only without the bar."""
    began = shown = time.monotonic()
    bar, ended = None, False

    def watch(done: int) -> bool:
        nonlocal shown, bar, ended
        now = time.monotonic()
        if not ended and now - began > PROGRESS_AFTER and now - shown > PROGRESS_EVERY:
            shown = now
            try:
                if bar is None:
                    bar = st.progress(0.0)
                    st.button(
                        "Stop",
                        key="stop_growing",
                        icon=":material/stop_circle:",
                        help="End the run here and keep the generations it has.",
                        on_click=_stop_growing,
                    )
                bar.progress(done / total, text=f"{done:,} of {total:,} generations")
            except (StopException, RerunException):
                ended = True
        return not growth.stop

    return watch


def _grow(
    message: str,
    total: int,
    place,
    work: Callable[[Callable[[int], bool]], Run],
    context: tuple,
) -> None:
    """Run or Continue: compute `total` generations, then show the last one in the World tab."""
    growth = _growth()
    try:
        with place.container(), st.spinner(message), growth.lock:
            growth.stop, done = False, 0
            watch = _watcher(growth, total)

            def counted(n: int) -> bool:
                nonlocal done
                done = n
                return watch(n)

            run = work(counted)
            growth.stopped = done < total
            growth.done = (run, context)
        place.empty()
        settle_growth()
        show_world_tab()
    except SimulationError as exc:
        place.empty()
        st.session_state.run_error = str(exc)


def settle_growth() -> None:
    """Put the run that was computed on the stage, after waiting for it if need be. Called at
    the start of every page too, for a run whose own script was ended by a click."""
    ss = st.session_state
    growth = _growth()
    with growth.lock:
        if growth.done is None:
            return
        ss.run, ss.run_context = growth.done
        ss.run_stopped = (ss.run, ss.run.last_generation) if growth.stopped else None
        growth.stopped = False
        ss.draw_edit = False
        stop_playback()
        ss.view_gen = None  # the last generation
        ss.run_notice = None
        growth.done = None


def _run_buttons(
    automaton: Automaton | None,
    world: np.ndarray | None,
    setting: dict | None,
    settings: RunSettings,
    generations: int,
    blocked: bool,
    pair,
    growing,
) -> None:
    """Run beside the counter (the caller's container); Continue and Save as a pair after it,
    so a narrow panel wraps them together onto the next line."""
    ss = st.session_state
    label = generations_label(generations)
    if st.button(f"Run {label}", type="primary", disabled=world is None or blocked):
        _grow(
            f"Growing {label}...",
            generations,
            growing,
            lambda watch: simulate(automaton, world, generations, settings, setting, watch),
            (automaton, setting),
        )
    if not showing_run(automaton, setting):
        return
    run = ss.run  # may have been replaced by the Run button just above
    with pair:
        if st.button(
            "Continue",
            disabled=blocked,
            help=f"Run {label} more, starting from the last one.",
        ):
            _grow(
                f"Growing {label} more...",
                generations,
                growing,
                lambda watch: run.advance(generations, watch),
                ss.run_context,
            )
        if st.button("Save run"):
            try:
                save_run(run, run.meta.get("folder"), root=runs_root())
                _mark_saved(run)
                name = run_label(
                    plain(run.automaton.name), run.last_generation, run.meta["created"]
                )
                ss.run_notice = f"Saved: {name}. Find it under Saved runs."
            except OSError as exc:
                ss.run_error = f"The run could not be saved: {exc}"
        _gif_menu(run)


def _gif_menu(run) -> None:
    """The run as an animation, for slides and documents."""
    with st.popover("GIF", icon=":material/animation:", help="Save the run as an animation."):
        speed = st.segmented_control(
            "Speed", list(SPEEDS), required=True, **keep("r_gif_speed", "Normal", "default")
        )
        available = view_options(run)
        shown, every = gif_generations(run, available)
        st.caption(gif_note(run, available, shown, every))
        # a function, so that the file is only made when it is asked for
        st.download_button(
            "Download GIF",
            lambda: run_gif(run, shown, SPEEDS[speed]),
            file_name=gif_name(run),
            mime="image/gif",
            icon=":material/download:",
            on_click="ignore",
        )


# --- World tab ------------------------------------------------------------------------------


def _stage_head(name: str, status: str) -> None:
    st.html(
        f'<div class="cl-stage-head"><span class="cl-name">{html.escape(name)}</span>'
        f'<span class="cl-gen">{html.escape(status)}</span></div>'
    )


def _counts_line(automaton: Automaton, counts) -> None:
    """Legend and counts in one line: swatch (the real cell colour), state, number of cells."""
    parts = " ".join(
        f'<span class="cl-item">{swatch(s.color)}{html.escape(s.name)}<b>{int(n):,}</b></span>'
        for s, n in zip(automaton.states, counts, strict=True)
    )
    st.html(f'<div class="cl-counts">Cells: {parts}</div>')


def _recorder(run, g: int) -> None:
    """Cells per generation for the non-default states (the default is the large remainder),
    as a chart recorder's strip with the pen at the generation on the stage."""
    a = run.automaton
    shown = [i for i, st_ in enumerate(a.states) if st_.name != a.default_state] or [0]
    colors = chart_colors(a)
    st.html(
        recorder_html(
            run.population_table()[:, shown],
            [a.states[i].name for i in shown],
            [colors[i] for i in shown],
            g,
        )
    )


def show_grid(automaton: Automaton, grid: np.ndarray, alt: str) -> None:
    image = render(automaton, grid)
    height, width = image.shape[:2]
    st.html(
        f'<img class="cl-grid" src="{png_data_uri(image)}" width="{width}" height="{height}" '
        f'alt="{html.escape(alt)}">'
    )


def show_scope(
    automaton: Automaton, grid: np.ndarray, *, alt: str, status: str, rows: int | None = None
) -> None:
    """The world as seen through the eyepiece: a round lit field on the dark microscope body,
    the grid inside it, the name and generation in the top corners and a scale bar under it.

    `rows` reserves room for a 1D space-time picture that grows downwards during playback, so
    the slide keeps its size and position instead of zooming out with every generation. The
    grid comes into focus once each time a new automaton is placed on the stage.
    """
    ss = st.session_state
    height, width = grid.shape
    rows = max(rows or height, height)
    focus = ss.get("_scope_focused") != automaton.name
    ss._scope_focused = automaton.name
    image = render(automaton, grid)
    fit = width / math.hypot(width, rows)  # the slide's corners touch the edge of the field
    bar = scale_cells(width)
    size = f"{width} cells wide" if automaton.is_elementary else f"{width} x {height} cells"
    st.html(
        f'<div class="cl-scope{" cl-focus" if focus else ""}"><div class="cl-view" '
        f'style="--kw:{fit:.4f};--ar:{width}/{rows};--bar:{bar / width:.4f}">'
        f'<div class="cl-stage-head"><span class="cl-name" title="{html.escape(automaton.name)}">'
        f"{html.escape(automaton.name)}</span>"
        f'<span class="cl-gen">{html.escape(status)}</span></div>'
        '<div class="cl-field"><div class="cl-slide">'
        f'<img class="cl-grid" src="{png_data_uri(image)}" width="{image.shape[1]}" '
        f'height="{image.shape[0]}" alt="{html.escape(alt)}"></div></div>'
        f'<div class="cl-foot"><span class="cl-scale"><span class="cl-bar"></span>'
        f"{bar} {'cell' if bar == 1 else 'cells'}</span><span>{size}</span></div>"
        "</div></div>"
    )


def show_world_tab() -> None:
    """Switch the right column to the World tab (runs before the tab bar is drawn)."""
    st.session_state.result_tab = "World"


def stop_playback() -> None:
    st.session_state.play_state = "stopped"


def view_options(run) -> list[int]:
    # random runs: generations that were not stored cannot be recomputed
    if run.is_deterministic:
        return list(range(run.last_generation + 1))
    return run.stored_generations


# Play / Pause / Skip change whether the player's timer runs, which needs a full rerun. They are
# handled from the button's return value with st.rerun() in the script body, not from on_click
# callbacks: calling st.rerun() inside a callback sometimes lost the click in the browser (after
# the delay had been changed).


def _toggle_play() -> None:
    ss = st.session_state
    if ss.play_state == "playing":
        ss.play_state = "paused"
    else:
        options = view_options(ss.run)
        if ss.view_gen == options[-1]:  # at the end: play again from the start
            ss.view_gen = options[0]
        ss.play_state = "playing"


def _skip_to_end() -> None:
    ss = st.session_state
    ss.view_gen = view_options(ss.run)[-1]
    ss.play_state = "stopped"


def _step(step: int) -> None:
    ss = st.session_state
    ss.view_gen = neighbour_view(view_options(ss.run), ss.view_gen, step)


def _on_slider() -> None:
    ss = st.session_state
    # On a large world the browser can still send the slider's old position after Play was
    # pressed; it would end the playback at once.
    if ss.play_state != "playing":
        ss.view_gen = ss.run_view


def _knob(label: str, icon: str, key: str, help: str, shortcut: str, **kwargs) -> bool:
    """A round control on the microscope's base: icon only on screen, the label stays the
    button's accessible name (hidden by CSS), the key and its shortcut are in the tooltip."""
    return st.button(
        label, icon=icon, key=key, help=f"{help} ({shortcut})", shortcut=shortcut, **kwargs
    )


def _stage_controls(options: list[int], g: int, playing: bool) -> None:
    """Playback in one row under the eyepiece, as the microscope's base: knobs, the generation
    slider as the focus track, the delay in a popover."""
    ss = st.session_state
    with st.container(
        horizontal=True, vertical_alignment="center", gap="small", key="scope_controls"
    ):
        _knob(
            "Previous",
            ":material/chevron_left:",
            "view_prev",
            "Previous generation",
            "j",
            on_click=_step,
            args=(-1,),
            disabled=playing or g == options[0],
        )
        label = {"playing": "Pause", "paused": "Resume"}.get(ss.play_state, "Play")
        icon = ":material/pause:" if playing else ":material/play_arrow:"
        if _knob(label, icon, "play_pause", label, "k"):
            _toggle_play()
            st.rerun()  # full rerun, so the player's timer starts or stops
        _knob(
            "Next",
            ":material/chevron_right:",
            "view_next",
            "Next generation",
            "l",
            on_click=_step,
            args=(1,),
            disabled=playing or g == options[-1],
        )
        if _knob(
            "Skip to the end",
            ":material/skip_next:",
            "skip_end",
            "Skip to the end",
            "End",
            disabled=g == options[-1],
        ):
            _skip_to_end()
            st.rerun()
        if playing:
            # No slider widget while playing: the browser would send back its own, older
            # position with the next click (e.g. Skip) and undo the server's change.
            st.progress(options.index(g) / (len(options) - 1), width="stretch")
        else:
            # always set: a slider that was hidden during playback is drawn anew and would
            # otherwise start at its default position (generation 0) in the browser
            ss.run_view = g
            st.select_slider(
                "Generation",
                options,
                key="run_view",
                on_change=_on_slider,
                label_visibility="collapsed",
            )
        delay = ss.get("_saved_play_delay", DEFAULT_PLAY_DELAY)
        with st.popover(
            f"{delay:g} s",
            icon=":material/timer:",
            disabled=playing,
            help="Time between generations while playing. Change it before playing or "
            "while paused.",
            key="delay_menu",
        ):
            st.segmented_control(
                "Time between generations",
                PLAY_DELAYS,
                format_func=lambda d: f"{d:g} s",
                required=True,
                disabled=playing,
                **keep("play_delay", DEFAULT_PLAY_DELAY, "default"),
            )


def _player() -> None:
    """Grid, playback controls and slider; reruns on its own timer while playing."""
    ss = st.session_state
    run = ss.run
    a = run.automaton
    options = view_options(run)
    if ss.get("view_gen") not in options:
        ss.view_gen = options[-1]
    playing = ss.play_state == "playing"
    if playing:
        ss.view_gen, at_end = next_view(options, ss.view_gen)
        if at_end:
            ss.play_state = "stopped"
            st.rerun()  # stop the timer
    g = ss.view_gen
    last = run.last_generation

    status = f"Generation {g} of {last}"
    if a.is_elementary:
        show_scope(
            a,
            space_time(run, g),
            alt=f"{a.name}, generations 0 to {g}, time downwards",
            status=status,
            rows=options[-1] + 1,
        )
    else:
        show_scope(a, run.generation(g), alt=f"{a.name} at generation {g}", status=status)

    if len(options) > 1:
        _stage_controls(options, g, playing)
    if a.is_elementary:
        st.caption("Each row is one generation; time runs downwards.")

    _counts_line(a, run.population_table()[g])
    _recorder(run, g)


def _empty_slide_message(automaton: Automaton | None, setting: dict | None) -> str:
    """What to do next when there is no world to show, by which step is missing."""
    if automaton is None:
        return "Choose an automaton in step 1, or fix its errors there, to see its world here."
    if setting and setting.get("kind") == "text" and not setting.get("text", "").strip():
        return "Type the initial world in step 2 to see it here."
    return "Fix the initial world in step 2, as its message says, to see it here."


def world_tab(
    automaton: Automaton | None, preview: np.ndarray | None, setting: dict | None
) -> None:
    ss = st.session_state
    ss.setdefault("play_state", "stopped")
    drawing = setting is not None and setting.get("kind") == "draw"
    if not showing_run(automaton, setting) or (drawing and ss.get("draw_edit")):
        stop_playback()
        if automaton is None or preview is None:
            empty_bench("slide", _empty_slide_message(automaton, setting))
            return
        with st.container(key="stage"):
            if ss.get("run") is None:
                status = "Initial world, not run yet"
            else:
                status = "Initial world for the current settings"
            if drawing:
                _stage_head(automaton.name, status)
                draw_stage(automaton, preview)
            else:
                show_scope(
                    automaton, preview, alt=f"Initial world of {automaton.name}", status=status
                )
            _counts_line(automaton, np.bincount(preview.ravel(), minlength=len(automaton.states)))
        if ss.get("run") is not None:
            st.caption(
                "Run to simulate this world. The previous run comes back if you return to its "
                "settings."
            )
        return

    run = ss.run
    a = run.automaton
    if automaton is not None and a != automaton:
        st.info(
            "This run used a different automaton than the one on the left. Continue extends this "
            "run; Run starts the one on the left."
        )
    delay = ss.get("_saved_play_delay", DEFAULT_PLAY_DELAY)
    with st.container(key="stage"):
        st.fragment(_player, run_every=delay if ss.play_state == "playing" else None)()
    if drawing:
        st.button("Edit the drawing", icon=":material/brush:", on_click=_edit_drawing)
    if not run.is_deterministic and run.settings.history != "all":
        st.caption("This automaton has random rules, so only the stored generations can be shown.")


# --- Saved runs page ------------------------------------------------------------------------

LAB_PAGE = "app_pages/lab.py"  # relative to the entry point, app.py


def _open_run(folder: str) -> bool:
    ss = st.session_state
    try:
        ss.run = load_run(folder)
    except StorageError as exc:
        ss.run_notice = None
        st.error(plain(str(exc)))
        return False
    ss.focus_run = True
    ss.adopt_run = True  # shown with the Lab's current settings until they are changed
    _mark_saved(ss.run)
    stop_playback()
    show_world_tab()
    ss.view_gen = None
    run = ss.run
    label = run_label(plain(run.automaton.name), run.last_generation, run.meta.get("created", ""))
    ss.run_notice = f"Opened: {label}."
    return True


@st.cache_data(max_entries=200)
def _shelf_dish(folder: str, saved: float) -> str | None:
    """The picture in a saved run's dish: its last generation grown on the agar (`saved`, the
    folder's modification time, renews it when the run is saved again). None for a run that
    cannot be read: its dish stays empty, its label says so and opening it shows why."""
    try:
        run = load_run(folder)
    except StorageError:
        return None
    return dish_png(run.automaton, run_dish(run))


def _shelf_dish_css(position: int, picture: str) -> str:
    return (
        f".st-key-open_choice [role=radiogroup] > div:nth-child({position}) label::before "
        f'{{ --culture: url("{picture}"); }}'
    )


def _saved_time(folder) -> float:
    try:
        return max(p.stat().st_mtime for p in folder.iterdir())
    except (OSError, ValueError):
        return 0.0


def shelf_labels(runs, unreadable=()) -> dict[str, str]:
    """Each saved run's name on the shelf: automaton (bold, for the CSS), generations and date on
    separate lines, and
    a word on the runs whose folder is in `unreadable`.
    The browser tells options apart by their text, so a repeated label gets a number."""
    labels: dict[str, str] = {}
    for r in runs:
        label = (
            f"**{plain(short_name(r.automaton))}**  \n{generations_label(r.last_generation)}  \n"
            f"{friendly_date(r.created)}"
        )
        if str(r.folder) in unreadable:
            label += "  \nDamaged"
        n, unique = 2, label
        while unique in labels.values():
            unique, n = f"{label} ({n})", n + 1
        labels[str(r.folder)] = unique
    return labels


def kind_labels(names: list[str]) -> dict[str, str]:
    """The automata's names on the shelf's chips. Names that look the same once shortened also
    show their end, and get a number if that is the same too: the browser tells chips apart by
    their text."""
    short = {name: short_name(name) for name in names}
    alike = [name for name in names if list(short.values()).count(short[name]) > 1]
    for name in alike:
        short[name] = f"{name[:18].rstrip()}...{name[-19:].lstrip()}"
    labels: dict[str, str] = {}
    for name in names:
        n, label = 2, short[name]
        while label in labels.values():
            label, n = f"{short[name]} ({n})", n + 1
        labels[name] = label
    return {name: plain(label) for name, label in labels.items()}


def _discard(folder: str, label: str) -> None:
    """Delete a saved run (after the confirmation in its popover). A run open in the Lab that
    came from this folder stays in memory but is saved to a new folder next time."""
    ss = st.session_state
    ss.discard_menu = False  # closed: it would go on with the next run on the shelf
    try:
        delete_run(folder)
    except StorageError as exc:
        ss.shelf_notice = ("error", plain(str(exc)))
        return
    run = ss.get("run")
    if run is not None and str(run.meta.get("folder")) == folder:
        run.meta.pop("folder", None)
    ss.shelf_notice = ("success", f"Discarded: {label}.")


def _shelf_tools(runs) -> list:
    """Search and automaton chips above the shelf; returns the runs that match."""
    kinds = kind_labels(sorted({r.automaton for r in runs}))
    with st.container(horizontal=True, vertical_alignment="bottom", key="shelf_tools"):
        query = st.text_input(
            "Find a run",
            key="shelf_query",
            placeholder="Automaton or date, e.g. life 6 dec",
            icon=":material/search:",
            width=320,
        )
        picked = (
            st.pills(
                "Automaton",
                list(kinds),
                format_func=kinds.get,
                selection_mode="multi",
                key="shelf_kinds",
            )
            if len(kinds) > 1
            else []
        )
    return match_runs(runs, query, picked)


def saved_runs_page() -> None:
    ss = st.session_state
    stop_playback()
    # the page's heading, in the Lab's step style but unnumbered: the shelf is not a step
    st.html('<h1 class="cl-step cl-first cl-page">Saved runs</h1>')
    if notice := ss.pop("shelf_notice", None):
        (st.error if notice[0] == "error" else st.success)(notice[1])
    runs = list_runs(runs_root())
    if not runs:
        empty_bench(
            "dish",
            "No saved runs yet. Run an automaton on the Lab page and press <b>Save run</b>; "
            f"runs are stored in <code>{html.escape(str(runs_root()))}</code>.",
        )
        st.page_link(LAB_PAGE, label="Go to the Lab", icon=":material/arrow_back:")
        return
    shown = _shelf_tools(runs)
    place = plain(str(runs_root()))
    st.caption(
        f"{len(shown)} of {len(runs)} saved runs, newest first, in {place}. Each dish "
        "shows the run's last generation. Pick one and open it on the Lab page to continue it "
        "and save it again."
        if len(shown) != len(runs)
        else f"{len(runs)} saved, newest first, in {place}. Each dish shows the run's "
        "last generation. Pick one and open it on the Lab page to continue it and save it again."
    )
    if not shown:
        st.markdown("No saved run matches. Clear the search or pick other automata.")
        return
    dishes = {str(r.folder): _shelf_dish(str(r.folder), _saved_time(r.folder)) for r in shown}
    labels = shelf_labels(shown, [folder for folder, picture in dishes.items() if not picture])
    if ss.get("open_choice") not in labels:  # filtered out, or just discarded
        ss.open_choice = next(iter(labels))
    choice = st.radio(
        "Saved run",
        list(labels),
        format_func=labels.get,
        key="open_choice",
        horizontal=True,
        label_visibility="collapsed",
    )
    st.html(
        "<style>"
        + "".join(
            _shelf_dish_css(i, picture) for i, picture in enumerate(dishes.values(), 1) if picture
        )
        + "</style>"
    )
    chosen = next(r for r in shown if str(r.folder) == choice)
    label = run_label(plain(chosen.automaton), chosen.last_generation, chosen.created)
    with st.container(horizontal=True, vertical_alignment="center"):
        if st.button("Open run", type="primary") and _open_run(choice):
            st.switch_page(LAB_PAGE)
        # on_change: its open state can then be set, so that `_discard` can close it
        with st.popover(
            "Discard run", icon=":material/delete:", key="discard_menu", on_change="rerun"
        ):
            st.markdown(
                f"Delete **{label}** from the disk? Its folder is removed and this cannot be "
                "undone."
            )
            st.button(
                "Discard run",
                type="primary",
                key=f"discard_run_{chosen.folder.name}",  # a double click is for one run only
                on_click=_discard,
                args=(choice, label),
            )
