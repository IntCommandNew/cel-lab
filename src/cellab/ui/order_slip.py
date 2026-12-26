"""The Describe source: an automaton described in English, written on a lab order slip.

The slip has two parts, like a real one: the sheet the user writes on and, under the perforation,
the lab's copy, which says how the text was read. Nothing is read silently: every value the parser
filled in is listed, and a description that is not fully understood is not used.
"""

from __future__ import annotations

import html
import re

import streamlit as st

from cellab.model import Automaton, describe_rule
from cellab.model.describe import describe_grid, describe_initial_world, describe_neighborhood
from cellab.nlp import PROBLEM, UNREAD, ParseResult, in_english, parse
from cellab.ui.components import render_issues, swatch

MAX_CHARACTERS = 5000
EXAMPLES = {
    "Game of Life": (
        "Cells are dead or alive, on a 40 by 30 grid whose edges wrap around.\n"
        "Each cell looks at its 8 surrounding cells.\n"
        "A live cell survives with 2 or 3 live neighbours, otherwise it dies.\n"
        "A dead cell with exactly 3 live neighbours comes to life."
    ),
    "Forest fire": (
        "Cells are empty, tree or fire. Cells outside the grid are empty.\n"
        "A tree catches fire if at least one neighbour is burning.\n"
        "Fire always becomes empty.\n"
        "Start with 55% trees and 0.5% fire at random."
    ),
    "Rock, paper, scissors": (
        "The grid is 60 by 45 and wraps around.\n"
        "Cells are rock, paper or scissors.\n"
        "Rock becomes paper if at least 3 neighbours are paper.\n"
        "Paper becomes scissors if at least 3 neighbours are scissors.\n"
        "Scissors becomes rock if at least 3 neighbours are rock."
    ),
}
# What the marks on the text mean: (CSS class, label in the legend, kinds of spans).
MARKS = (
    ("fix", "To fix", (UNREAD, PROBLEM)),
    ("known", "Automaton", ("known", "threshold", "name")),
    ("states", "Cell types", ("states",)),
    ("world", "World", ("size", "edges", "neighbours")),
    ("rule", "Rule", ("rule",)),
    ("when", "Condition", ("condition",)),
    ("chance", "Chance", ("chance",)),
    ("start", "Start", ("start",)),
)
_MARK_OF = {kind: mark for mark, _, kinds in MARKS for kind in kinds}


def _set_text(text: str) -> None:
    st.session_state.describe_text = st.session_state.describe_draft = text


def _on_edit() -> None:
    st.session_state.describe_draft = st.session_state.describe_text


def _reading_html(automaton: Automaton, result: ParseResult) -> str:
    """What the lab understood, in the same words as the catalogue card."""
    states = "".join(f"<li>{swatch(s.color)}{html.escape(s.name)}</li>" for s in automaton.states)
    facts = [
        ("World", html.escape(_sentence(describe_grid(automaton)))),
        ("Neighbours", html.escape(_sentence(describe_neighborhood(automaton)))),
    ]
    if automaton.initial_world is not None:
        facts.append(("Start", html.escape(_sentence(describe_initial_world(automaton)))))
    rows = "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in facts)
    rules = "".join(f"<li>{html.escape(describe_rule(r))}</li>" for r in automaton.rules)
    rules = f"<ol>{rules}</ol>" if rules else "None"
    filled = "".join(f"<li>{html.escape(i.message)}</li>" for i in result.notices)
    filled = f'<div class="cl-slip-filled"><h4>Filled in for you</h4><ul>{filled}</ul></div>'
    return (
        '<div class="cl-slip-reading"><h4>How it was read</h4>'
        f'<dl><dt>Cell types</dt><dd><ul class="cl-slip-states">{states}</ul></dd>'
        f"{rows}<dt>Rules</dt><dd>{rules}</dd></dl>"
        f"{filled if result.notices else ''}</div>"
    )


def marks(result: ParseResult) -> list[tuple[str, str | None]]:
    """The text cut into (piece, mark): what needs fixing wins, then the innermost span."""
    cuts = sorted({0, len(result.text), *(at for s in result.spans for at in (s.start, s.end))})
    pieces: list[tuple[str, str | None]] = []
    for start, end in zip(cuts, cuts[1:], strict=False):
        over = [s for s in result.spans if s.start <= start and end <= s.end]
        over.sort(key=lambda s: (_MARK_OF[s.kind] != "fix", s.end - s.start))
        pieces.append((result.text[start:end], _MARK_OF[over[0].kind] if over else None))
    return pieces


def _marked_html(result: ParseResult) -> str:
    """The user's text, every phrase marked with what it was read as, and the legend."""
    pieces = marks(result)
    text = "".join(
        f'<mark class="cl-mark-{mark}">{html.escape(piece)}</mark>' if mark else html.escape(piece)
        for piece, mark in pieces
    )
    used = {mark for _, mark in pieces}
    legend = "".join(
        f'<li><mark class="cl-mark-{mark}">{label}</mark></li>'
        for mark, label, _ in MARKS
        if mark in used
    )
    return (
        f'<div class="cl-slip-marked"><h4>Your text</h4><p tabindex="0">{text.strip()}</p>'
        f'<ul aria-label="What the marks mean">{legend}<li>Unmarked words change nothing</li></ul>'
        "</div>"
    )


def _full_description(automaton: Automaton) -> None:
    """The complete automaton in sentences, nothing left to fill in, to check or to copy."""
    english = in_english(automaton)
    with st.expander("As a complete description"):
        if english.text is None:
            st.html(
                '<p class="cl-slip-hint">This automaton can run, but not be written as one '
                f"complete description. {html.escape(english.reason)}</p>"
            )
            return
        st.html(
            '<p class="cl-slip-hint">The same automaton with every detail said. It is read the '
            "same way if you copy it into the field above.</p>"
        )
        st.code(english.text, language=None, wrap_lines=True)


def _sentence(text: str) -> str:
    return re.sub(r"^[a-z]", lambda m: m[0].upper(), text)


def order_slip() -> ParseResult | None:
    """Draw the slip; return what was read, or None while nothing is written."""
    ss = st.session_state
    with st.container(key="slip"):
        if ss.get("describe_text") != ss.describe_draft:
            ss.describe_text = ss.describe_draft
        st.text_area(
            "Describe the automaton in English",
            key="describe_text",
            on_change=_on_edit,
            height=230,
            max_chars=MAX_CHARACTERS,
            placeholder="Cells are dead or alive.\nA dead cell becomes alive if ...",
            help="Say which cell types there are and when a cell changes. The grid size, the "
            "edges, the starting world and which neighbours count are optional. Known automata can "
            "be named instead: Game of Life, B36/S23, rule 110, cyclic automaton with 5 states. "
            'Add "Call it ..." to give yours a name.',
        )
        text = ss.describe_draft
        if not text.strip():
            st.html(
                '<p class="cl-slip-hint">Write a few plain sentences, or start from one of these:'
                "</p>"
            )
            with st.container(horizontal=True, key="slip_examples"):
                for name, example in EXAMPLES.items():
                    st.button(name, on_click=_set_text, args=(example,), key=f"example_{name}")
            return None
        with st.container(horizontal=True, vertical_alignment="center"):
            # leaving the field already reads the text: the button is where people look for it
            st.button("Read the description")
            st.html('<p class="cl-slip-hint">or press Ctrl+Enter</p>', width="content")
        result = parse(text)
        with st.container(key="slip_copy"):
            render_issues(result, "This description can't be used yet")
            st.html(_marked_html(result))
            if result.automaton is not None:
                st.html(_reading_html(result.automaton, result))
                _full_description(result.automaton)
    return result
