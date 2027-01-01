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
from cellab.model.looks import looks_of, with_looks
from cellab.nlp import PROBLEM, UNREAD, English, ParseResult, Question, in_english, parse, questions
from cellab.nlp.normalize import normal_name
from cellab.ui.components import plain, render_issues, showing, swatch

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


# Session keys besides the text ("describe_draft"): "describe_looks", the symbols and colours of
# the automaton the text was written from, which sentences do not say; "describe_written", that
# text as it was written; "describe_replaced", the user's own (text, looks) it took the place of;
# "describe_answers", the (text before, text after) of every answer that was clicked.


def _set_text(text: str, looks: dict | None = None) -> None:
    ss = st.session_state
    ss.describe_text = ss.describe_draft = text
    ss.describe_looks = looks or {}


def _on_edit() -> None:
    ss = st.session_state
    ss.describe_draft = ss.describe_text
    if not ss.describe_draft.strip():  # what comes next is another automaton
        ss.describe_looks = {}


@st.cache_data(max_entries=50)
def english_of(automaton: Automaton) -> English:
    english = in_english(automaton)
    if english.text and len(english.text) > MAX_CHARACTERS:  # the field could not be edited
        return English(None, f"The text would be longer than {MAX_CHARACTERS:,} characters.")
    return english


def _keep_own_text() -> None:
    """Remember the text in the field if the user wrote or changed it."""
    ss = st.session_state
    text = ss.describe_draft
    own = text.strip() and text != ss.get("describe_written")
    ss.describe_replaced = (text, ss.get("describe_looks", {})) if own else None


def write_description(automaton: Automaton, text: str) -> None:
    """Put an automaton made elsewhere into the field, as the sentences `text`."""
    ss = st.session_state
    if text != ss.describe_draft:
        earlier = ss.get("describe_replaced")
        _keep_own_text()
        ss.describe_replaced = ss.describe_replaced or earlier
    ss.describe_written = text
    _set_text(text, looks_of(automaton, normal_name))


def _bring_back() -> None:
    text, looks = st.session_state.describe_replaced
    _keep_own_text()  # changes made since are not lost either
    _set_text(text, looks)


@st.cache_data(max_entries=50)
def _questions(text: str) -> list[Question]:
    return questions(parse(text))


def _answer(text: str) -> None:
    ss = st.session_state
    ss.setdefault("describe_answers", []).append((ss.describe_draft, text))
    _set_text(text, ss.get("describe_looks"))


def _undo_answer() -> None:
    before, _ = st.session_state.describe_answers.pop()
    _set_text(before, st.session_state.get("describe_looks"))


def _ask(asked: list[Question], result: ParseResult) -> None:
    """Each question as a message tag with its answers under it."""
    errors = {i.message for i in result.errors}
    for n, question in enumerate(asked):
        titles = ("Can't read this sentence", "Quick fix", "Which do you mean?")
        title = titles[min(len(question.answers), 2)]
        without = question.leave_out
        answers = [*question.answers, *([without] if without else [])]
        message = f"{question.message} {without.note}" if without else question.message
        with st.container(key=f"slip_question_{n}", gap="small"):
            show = st.error if question.message in errors else st.warning
            show(plain(message.strip()), title=title)
            with st.container(horizontal=True, gap="small"):
                for m, answer in enumerate(answers):
                    st.button(
                        plain(answer.label),
                        key=f"answer_{n}_{m}",
                        on_click=_answer,
                        args=(answer.text,),
                        help="Takes the sentence out of your text above. You can undo it."
                        if answer is without
                        else "Changes your text above. You can undo it.",
                    )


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
    filled = f'<div class="cl-slip-filled"><h3>Filled in for you</h3><ul>{filled}</ul></div>'
    return (
        '<div class="cl-slip-reading"><h3>How it was read</h3>'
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
        f'<div class="cl-slip-marked"><h3>Your text</h3><p tabindex="0">{text.strip()}</p>'
        f'<ul aria-label="What the marks mean">{legend}<li>Unmarked words change nothing</li></ul>'
        "</div>"
    )


def _full_description(automaton: Automaton) -> None:
    """The complete automaton in sentences, nothing left to fill in, to check or to copy."""
    english = english_of(automaton)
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
        st.text_area(
            "Describe the automaton in English",
            **showing("describe_text", ss.describe_draft),
            on_change=_on_edit,
            height=230,
            max_chars=MAX_CHARACTERS,
            placeholder="Cells are dead or alive.\nA dead cell becomes alive if ...",
            help="Say which cell types there are and when a cell changes. The grid size, the "
            "edges, the starting world and which neighbours count are optional. Known automata can "
            "be named instead: Game of Life, B36/S23, rule 110, cyclic automaton with 5 states. "
            'Add "Call it ..." to give yours a name.',
        )
        if ss.get("describe_replaced"):
            st.button(
                "Bring back my text",
                icon=":material/undo:",
                on_click=_bring_back,
                help="Put back the description you had here before this one.",
            )
        text = ss.describe_draft
        answered = ss.get("describe_answers")
        if answered and answered[-1][1] == text:
            st.button(
                "Undo the last answer",
                icon=":material/undo:",
                on_click=_undo_answer,
                help="Put your text back as it was before the change.",
            )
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
        if result.automaton is not None and ss.get("describe_looks"):
            result.automaton = with_looks(result.automaton, ss.describe_looks)
        with st.container(key="slip_copy"):
            asked = _questions(text) if result.offers else []
            _ask(asked, result)
            render_issues(result, "This description can't be used yet", {q.message for q in asked})
            st.html(_marked_html(result))
            if result.automaton is not None:
                st.html(_reading_html(result.automaton, result))
                _full_description(result.automaton)
    return result
