"""The guide for users, docs/LANGUAGE.md: every example in it is read exactly as it says.

Fenced `text` blocks are complete descriptions. A comment before a table says how to check it:
`<!-- examples: KIND; sentences every row needs -->`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from cellab.analysis import DEFAULT_LIMIT
from cellab.model import Automaton, describe_rule
from cellab.model.describe import describe_grid, describe_initial_world, describe_neighborhood
from cellab.nlp import parse, read_question
from cellab.nlp.assemble import BACKGROUND, DEFAULT_HEIGHT, DEFAULT_WIDTH
from cellab.nlp.words import STATE_SYNONYMS
from cellab.presets import load_preset

GUIDE = (Path(__file__).resolve().parents[2] / "docs" / "LANGUAGE.md").read_text(encoding="utf-8")
BLOCKS = re.findall(r"^```text\n(.*?)^```$", GUIDE, re.MULTILINE | re.DOTALL)
TABLE = re.compile(r"<!-- examples: (\w+)(?:; (.+?))? -->\n\n((?:\|.*\n)+)")
NO_RULES = "no rules"  # the warning a sentence gets that is no rule itself
CODE = re.compile(r"`([^`]+)`")
SAYS = {
    "states": lambda a: ", ".join(a.state_names),
    "grid": describe_grid,
    "neighbours": describe_neighborhood,
    "rules": lambda a: " ".join(describe_rule(r) for r in a.rules),
    "known": lambda a: a.name,
    "start": describe_initial_world,
}


def rows(*kinds: str) -> list[tuple[str, str, str, str]]:
    """(kind, context, sentence, second column) of every row in the tables of these kinds."""
    found = []
    for kind, context, table in TABLE.findall(GUIDE):
        if kind in kinds:
            for line in table.splitlines()[2:]:
                sentence, meaning = (cell.strip() for cell in line.strip("| ").split(" | "))
                found.append((kind, context, CODE.fullmatch(sentence)[1], meaning))
    return found


def read(context: str, sentence: str) -> Automaton:
    result = parse(f"{context}\n{sentence}")
    assert result.ok, result.errors
    assert all(w.path == "" and NO_RULES in w.message for w in result.warnings), result.warnings
    return result.automaton


def test_every_table_with_examples_is_checked():
    kinds = {kind for kind, _, _ in TABLE.findall(GUIDE)}
    assert kinds == {*SAYS, "conditions", "refused", "questions", "unanswered"}
    assert len(TABLE.findall(GUIDE)) == GUIDE.count("<!-- examples:")
    unchecked = re.sub(TABLE, "", GUIDE)
    assert not re.findall(r"^\| `", unchecked, re.MULTILINE)


@pytest.mark.parametrize("text", BLOCKS)
def test_complete_descriptions(text):
    result = parse(text)
    assert result.ok and not result.warnings, result.issues


def test_the_example_in_the_readme():
    readme = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
    result = parse(re.search(r"^```text\n(Cells are .*?)^```$", readme, re.M | re.S)[1])
    assert result.ok and not result.warnings, result.issues
    assert describe_grid(result.automaton) == "60 x 40, cells outside the grid count as dead"
    assert "gun at row 3, column 3" in describe_initial_world(result.automaton)


@pytest.mark.parametrize("kind,context,sentence,meaning", rows(*SAYS))
def test_a_sentence_means_what_the_guide_says(kind, context, sentence, meaning):
    assert SAYS[kind](read(context, sentence)) == meaning


@pytest.mark.parametrize("kind,context,phrase,meaning", rows("conditions"))
def test_conditions(kind, context, phrase, meaning):
    text = f"A dead cell becomes alive if it has {phrase} alive neighbours."
    rule = describe_rule(read("Cells are dead or alive.", text).rules[0])
    assert re.fullmatch(rf"A dead cell .* if it has {meaning} alive neighbours?\.", rule), rule


@pytest.mark.parametrize("kind,context,sentence,instead", rows("refused"))
def test_what_it_can_not_do_is_refused_and_the_alternative_works(kind, context, sentence, instead):
    assert parse(f"{context}\n{sentence}").errors
    for alternative in CODE.findall(instead):
        read(context, alternative)


def test_what_is_filled_in():
    assert f"| Grid size | {DEFAULT_WIDTH} x {DEFAULT_HEIGHT} |" in GUIDE
    assert (
        "| Default cell type | {} or {} if".format(
            ", ".join(f"*{n}*" for n in BACKGROUND[:-1]), f"*{BACKGROUND[-1]}*"
        )
        in GUIDE
    )
    a = read("", "Cells are dead or alive.")
    assert describe_grid(a) == "40 x 30, edges wrap around"
    assert describe_neighborhood(a) == "the 8 surrounding cells"


def test_other_words_for_cell_types():
    for name, *others in STATE_SYNONYMS:
        assert f"| {name} | {', '.join(others)} |" in GUIDE


@pytest.mark.parametrize(
    "verb,state",
    [
        ("dies", "dead"),
        ("is born", "alive"),
        ("comes to life", "alive"),
        ("catches fire", "fire"),
        ("ignites", "fire"),
        ("recovers", "recovered"),
        ("crystallises", "crystal"),
    ],
)
def test_verbs_that_name_the_new_type(verb, state):
    assert f"*{verb}*" in GUIDE
    (rule,) = read(f"Cells are old or {state}.", f"An old cell {verb}.").rules
    assert (rule.from_states, rule.to) == (("old",), state)


def test_survival_alone_and_rule_order():
    alone = parse("Cells are dead or alive. A live cell survives with 2 or 3 live neighbours.")
    assert alone.ok and alone.automaton.rules == ()
    both = parse(
        "Cells are a, b or c. An a cell becomes b if it has 1 c neighbour. "
        "An a cell becomes c if it has 1 c neighbour."
    )
    assert both.automaton.rules[0].to == "b"
    assert any("the first one counts" in w.message for w in both.warnings)


def test_naming():
    assert "`Call it Night Sky.`" in GUIDE
    assert read("Cells are dead or alive.", "Call it Night Sky.").name == "Night Sky"


def ask(text):
    return read_question(text, load_preset("game-of-life").automaton, last_generation=50)


@pytest.mark.parametrize("kind,context,text,meaning", rows("questions"))
def test_questions_about_a_run(kind, context, text, meaning):
    asked = ask(text)
    said = {
        "count": "count of {state} in generation {n}",
        "state_after": "world in generation {n}",
        "stable": "stability",
        "cycle": "cycle",
    }[asked.question]
    if "limit" in asked.inputs:
        said += ", searched up to generation {limit}"
    assert said.format(**asked.inputs) == meaning


@pytest.mark.parametrize("kind,context,text,why", rows("unanswered"))
def test_questions_without_an_answer(kind, context, text, why):
    assert ask(text).question is None and ask(text).problem


def test_questions_without_a_limit():
    assert f"looks at the first {DEFAULT_LIMIT:,} generations" in GUIDE
