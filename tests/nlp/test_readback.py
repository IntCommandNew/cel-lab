"""Round trips: definition -> canonical English -> parse -> the same automaton."""

from __future__ import annotations

import random

import pytest
from tests.nlp.test_corpus import summary

from cellab.model import Automaton, automaton_from_dict, automaton_to_dict, validate
from cellab.nlp import in_english, parse
from cellab.presets import load_preset, preset_ids

BASE = {
    "name": "Test",
    "grid": {"width": 12, "height": 9, "boundary": "wrap"},
    "states": [
        {"name": "dead", "symbol": "-", "color": "#111111"},
        {"name": "alive", "symbol": "X", "color": "#222222"},
        {"name": "old", "symbol": "?", "color": "#333333"},
    ],
    "default_state": "dead",
    "neighborhood": {"type": "moore", "radius": 1},
    "rules": [{"from": "dead", "to": "alive", "when": {"count": "alive", "eq": 3}}],
}


def build(**changes) -> Automaton:
    result = validate(BASE | changes)
    assert result.ok, result.errors
    return result.automaton


def with_rules(*rules: dict) -> Automaton:
    return build(rules=list(rules))


def states(*names: str) -> list[dict]:
    return [{"name": n, "symbol": "abcdefgh"[i], "color": "#111111"} for i, n in enumerate(names)]


def check(a: Automaton) -> str:
    """The text, after checking it with the corpus's own comparison."""
    english = in_english(a)
    assert english.text, english.reason
    result = parse(english.text)
    assert result.ok, result.errors
    assert result.automaton.name.lower() == a.name.lower()
    assert summary(result.automaton) == summary(a)
    return english.text


@pytest.mark.parametrize("preset", preset_ids())
def test_presets(preset):
    check(load_preset(preset).automaton)


@pytest.mark.parametrize(
    "text",
    [
        "B36/S23",
        "B2/S",
        "B3/S012345678",
        "B/S23",
        "Rule 0",
        "Rule 110 on a row of 31 cells",
        "Cyclic automaton with 3 states",
        "Cyclic automaton with 20 states and threshold 3",
        "Cells are A or B. Each cell takes the state of the majority of its neighbours.",
        "Cells are dead or alive. A live cell survives with 2 or 3 live neighbours, otherwise it "
        "dies. A dead cell with 3 live neighbours becomes alive.",
        "Cells are a, b or c. A becomes b with probability 30% and c with probability 30%.",
    ],
)
def test_described_automata(text):
    check(parse(text).automaton)


ALIVE = {"count": "alive"}


@pytest.mark.parametrize(
    "when",
    [
        "always",
        *(ALIVE | {op: 3} for op in ("eq", "ne", "lt", "le", "gt", "ge")),
        ALIVE | {"eq": 0},
        ALIVE | {"ne": 0},
        ALIVE | {"in": [3]},
        ALIVE | {"in": [2, 3, 6]},
        ALIVE | {"not_in": [3]},
        ALIVE | {"not_in": [2, 3]},
        ALIVE | {"not_in": [0, 1]},
        ALIVE | {"not_in": [2, 4, 5]},
        ALIVE | {"not_in": [7, 8]},
        ALIVE | {"between": [2, 4]},
        {"count": ["alive", "old"], "ge": 2},
        {"not": ALIVE | {"between": [2, 4]}},
        {"not": {"not": ALIVE | {"eq": 3}}},
        {"all": [ALIVE | {"between": [2, 4]}, {"count": "old", "not_in": [1, 2]}]},
        {"any": [ALIVE | {"not_in": [2, 3]}, {"count": "old", "between": [1, 2]}]},
        {"all": [ALIVE | {"ge": 1}, {"all": [ALIVE | {"le": 4}, {"count": "old", "eq": 0}]}]},
        {"not": {"any": [ALIVE | {"eq": 3}, {"not": {"count": "old", "eq": 1}}]}},
    ],
)
@pytest.mark.parametrize("source", ["dead", ["dead", "old"], "any"])
def test_conditions(when, source):
    check(with_rules({"from": source, "to": "alive", "when": when}))


def test_rules_that_are_never_reached_are_left_out():
    text = check(
        with_rules(
            {"from": ["dead", "alive"], "to": "alive"},
            {"from": ["alive", "old"], "to": "dead", "when": ALIVE | {"eq": 1}},
        )
    )
    assert "A dead cell always becomes alive." in text
    assert "An old cell becomes dead if it has exactly 1 alive neighbour." in text


def test_staying_that_changes_nothing_is_left_out():
    text = check(with_rules({"from": ["dead", "alive"], "to": "alive", "probability": 0.5}))
    assert "A dead cell becomes alive with probability 0.5." in text


def test_chances_are_written_as_shares_of_all_cells():
    when = ALIVE | {"ge": 1}
    text = check(
        with_rules(
            {"from": "dead", "to": "alive", "when": when, "probability": 0.2},
            {"from": ["dead", "alive"], "to": "old", "when": when, "probability": 0.5},
        )
    )
    assert "A dead cell becomes old if it has at least 1 alive neighbour, with probability 0.4" in (
        text
    )
    assert (
        "An alive cell becomes old if it has at least 1 alive neighbour, with probability 0.5"
        in (text)
    )


@pytest.mark.parametrize(
    "world",
    [
        {"kind": "centre", "state": "old"},
        {"kind": "random", "probabilities": {"alive": 0.3, "old": 0.0001}, "seed": 7},
        {"kind": "random", "probabilities": {"dead": 0.5, "alive": 0.2}, "seed": 1},
        {"kind": "random", "probabilities": {}, "seed": 3},
        {"kind": "text", "text": "X - ?\n\n- X X"},
        {"kind": "text", "text": "---"},
        {"kind": "text", "text": "?"},
    ],
)
def test_starting_worlds(world):
    check(build(initial_world=world))


@pytest.mark.parametrize(
    ("start", "sentence"),
    [
        ("a glider at row 2, column 3", "Start with a glider of alive cells at row 2, column 3."),
        (
            "an old block at row 1, column 1 and one alive cell at row 9, column 9",
            "Start with a block of old cells at row 1, column 1 and one alive cell at row 9, "
            "column 9.",
        ),
        ("this pattern at row 2, column 3:\n#.#\n..#", None),
        ("this pattern at row 2, column 3:\n#\n.\n#\n#", None),
        ("this pattern at row 2, column 3:\n#.##", None),
    ],
)
def test_patterns_at_a_place(start, sentence):
    """A drawing of the whole grid is told as what is in it, not as all its rows."""
    if sentence:
        start = start.replace("a glider", "a glider of alive cells")
        states = "dead, alive or old"
    else:
        states = "dead or alive"
    a = parse(f"The grid is 20 x 12. Cells are {states}. Start with {start}\n").automaton
    text = in_english(a).text
    assert text.endswith(sentence or f"Start with {start}")
    assert parse(text).automaton.initial_world == a.initial_world


def test_a_pattern_named_like_a_cell_type_is_drawn():
    a = parse("Cells are air or glider. Start with one glider at row 2, column 3.").automaton
    assert "Start with one glider cell at row 2, column 3." in in_english(a).text
    a = parse("Cells are air or glider. Start with this pattern at row 2, column 3:\n.#.\n..#\n###")
    assert (
        "Start with this pattern at row 2, column 3:\n.#.\n..#\n###" in in_english(a.automaton).text
    )


def test_an_empty_drawing_of_the_whole_grid():
    check(
        build(
            grid={"width": 3, "height": 2, "boundary": "wrap"},
            initial_world={"kind": "text", "text": "---\n---"},
        )
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"grid": {"width": 7, "height": 1000, "boundary": {"fixed": "alive"}}},
        {"neighborhood": {"type": "moore", "radius": 3}},
        {"neighborhood": {"type": "von_neumann", "radius": 1}},
        {"neighborhood": {"type": "von_neumann", "radius": 2}},
        {"default_state": "dead", "states": BASE["states"][::-1]},
        {"rules": []},
    ],
)
def test_worlds(changes):
    check(build(**changes))


def test_names_of_several_words_and_capitals():
    rule = {"from": "Bare soil", "to": "Young Tree", "when": {"count": "Young Tree", "ge": 1}}
    a = build(states=states("Bare soil", "Young Tree"), default_state="Bare soil", rules=[rule])
    text = in_english(a).text
    assert "There are 2 cell types: Bare soil and Young Tree." in text
    assert parse(text).automaton.state_names == ("bare soil", "young tree")


def test_a_name_that_is_no_sentence_is_left_out():
    english = in_english(build(name="Life. Again; and again"))
    assert english.text and "Call it" not in english.text


NO_TEXT = [
    (
        {
            "rules": [
                {
                    "from": "dead",
                    "to": "alive",
                    "when": {
                        "any": [
                            ALIVE | {"eq": 3},
                            {"all": [ALIVE | {"eq": 1}, {"count": "old", "eq": 1}]},
                        ]
                    },
                }
            ]
        },
        "two meanings",
    ),
    (
        {
            "rules": [
                {"from": "alive", "to": "alive", "probability": 0.5},
                {"from": "alive", "to": "old", "when": ALIVE | {"eq": 1}},
            ]
        },
        "say what happens to the other alive",
    ),
    ({"states": states("dead"), "rules": []}, "at least two cell types"),
    ({"default_state": "alive"}, "dead would be the default cell type, not alive"),
    ({"states": states("dead", "alive", "the"), "rules": BASE["rules"]}, "the"),
]


@pytest.mark.parametrize("changes,reason", NO_TEXT)
def test_what_can_not_be_said_has_a_reason(changes, reason):
    english = in_english(build(**changes))
    assert english.text is None
    assert reason in english.reason


def _random_definition(rng: random.Random) -> dict:
    names = ["dead", "alive", "old", "fire"][: rng.randint(2, 4)]

    def condition(depth: int = 0) -> dict:
        kind = rng.choice(["count"] * 4 + ["all", "any", "not"]) if depth < 2 else "count"
        if kind in ("all", "any"):
            return {kind: [condition(depth + 1) for _ in range(2)]}
        if kind == "not":
            return {"not": condition(depth + 1)}
        op = rng.choice(["eq", "ne", "lt", "le", "gt", "ge", "in", "not_in", "between"])
        value: object = rng.randint(1, 7)
        if op in ("in", "not_in"):
            value = sorted(rng.sample(range(9), rng.randint(1, 3)))
        elif op == "between":
            value = sorted(rng.sample(range(9), 2))
        return {"count": rng.sample(names, rng.randint(1, 2)), op: value}

    rules = []
    for _ in range(rng.randint(1, 5)):
        rule: dict = {"from": rng.sample(names, rng.randint(1, 2)), "to": rng.choice(names)}
        if rng.random() < 0.8:
            rule["when"] = condition()
        if rng.random() < 0.2:
            rule["probability"] = rng.choice([0.001, 0.25, 0.5, 1 / 3])
        rules.append(rule)
    return BASE | {
        "states": states(*names),
        "neighborhood": {"type": rng.choice(["moore", "von_neumann"]), "radius": 1},
        "rules": rules,
    }


def test_random_automata_come_back_the_same_or_have_a_reason():
    rng = random.Random(2026)
    said = tried = 0
    while tried < 300:
        result = validate(_random_definition(rng))
        if not result.ok:  # e.g. 6 of 4 neighbours
            continue
        tried += 1
        english = in_english(result.automaton)
        if english.text is None:
            assert english.reason
            continue
        said += 1
        assert summary(parse(english.text).automaton) == summary(result.automaton), english.text
    assert said >= 200


def test_the_definition_is_not_changed():
    a = load_preset("sir-epidemic-chances").automaton
    before = automaton_to_dict(a)
    in_english(a)
    assert automaton_to_dict(a) == before and automaton_from_dict(before) == a


def test_names_the_parser_spells_its_own_way():
    gray = build(states=states("White", "Gray"), default_state="White", rules=[])
    assert "Gray" in in_english(gray).text
    color = build(
        states=states("Center", "Color"),
        default_state="Center",
        rules=[{"from": "Center", "to": "Color", "when": {"count": "Color", "eq": 3}}],
    )
    assert in_english(color).text
    assert not in_english(build(states=states("grey", "Gray"), default_state="grey", rules=[])).text


@pytest.mark.parametrize("symbol", [".", "d", "#", "a"])
def test_a_pattern_with_symbols_that_are_taken(symbol):
    others = iter("xyz")
    looks = {"dead": next(others), "alive": next(others), "ash": symbol}
    a = build(
        states=[{"name": n, "symbol": s, "color": "#111111"} for n, s in looks.items()],
        rules=[],
        initial_world={"kind": "text", "text": f"xy{symbol}"},
    )
    text = in_english(a).text
    world = parse(text)
    assert text and world.ok
    name = {s.symbol: s.name for s in world.automaton.states}
    assert [name[c] for c in world.automaton.initial_world.text] == ["dead", "alive", "ash"]


def test_an_unknown_pattern_symbol_names_one_for_every_type():
    text = "Cells are dead, alive or ash.\nStart with this pattern:\n.q."
    (error,) = parse(text).errors
    assert all(f"for {name}" in error.message for name in ("dead", "alive", "ash"))
