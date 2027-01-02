"""Questions with answers: every answer must lead to the automaton it promises."""

from __future__ import annotations

import pytest
from tests.nlp.test_corpus import CORPUS_DIR, all_blocks, behaviour

from cellab.model import describe_rule
from cellab.model.describe import describe_grid, describe_neighborhood
from cellab.nlp import parse, questions

LIFE = "Cells are dead or alive.\n"
BIRTH = "A dead cell becomes alive if it has exactly 3 alive neighbours.\n"
FOREST = "Cells are empty, tree or fire.\n"


def ask(text: str) -> dict[str, str]:
    """The answers to the only question: label -> new text."""
    (question,) = questions(parse(text))
    assert question.message in [i.message for i in parse(text).issues]
    return {a.label: a.text for a in question.answers}


def rules(text: str) -> list[str]:
    result = parse(text)
    assert result.ok, result.errors
    return [describe_rule(r) for r in result.automaton.rules]


@pytest.mark.parametrize(
    "sentence",
    [
        "Only adjacent cells count as neighbours.",
        "Neighbours are the adjacent cells.",
        "Each cell looks at its neighbouring cells.",
        "Neighbours are the 6 surrounding cells.",
    ],
)
def test_which_neighbours(sentence):
    answers = ask(LIFE + BIRTH + sentence)
    assert list(answers) == ["The 8 surrounding cells", "The 4 orthogonal cells"]
    found = [describe_neighborhood(parse(t).automaton) for t in answers.values()]
    assert found == ["the 8 surrounding cells", "the 4 cells above, below, left and right"]


def test_and_with_or_has_two_readings():
    text = (
        "A dead cell becomes alive if it has 3 alive neighbours and 1 dead neighbour "
        "or 5 alive neighbours."
    )
    answers = ask(LIFE + text)
    assert list(answers) == [
        "(3 alive neighbours and 1 dead neighbour) or 5 alive neighbours",
        "3 alive neighbours and (1 dead neighbour or 5 alive neighbours)",
    ]
    first, second = (rules(t) for t in answers.values())
    a, b, c = (
        f"it has exactly {n} neighbour{s}"
        for n, s in (("3 alive", "s"), ("1 dead", ""), ("5 alive", "s"))
    )
    start = "A dead cell becomes alive if "
    assert first == [f"{start}{a} and {b}.", f"{start}{c}."]
    assert second == [f"{start}{a} and {b}.", f"{start}{a} and {c}."]


def test_and_with_or_the_other_way_round_and_with_lists_of_numbers():
    text = (
        "A tree becomes fire if it has 2 or 3 fire neighbours or 1 tree neighbour "
        "and no empty neighbours."
    )
    answers = ask(FOREST + text)
    assert list(answers) == [
        "2 or 3 fire neighbours or (1 tree neighbour and no empty neighbours)",
        "(2 or 3 fire neighbours or 1 tree neighbour) and no empty neighbours",
    ]
    first, second = (rules(t) for t in answers.values())
    assert first[0] == "A tree cell becomes fire if it has exactly 2 or 3 fire neighbours."
    assert all(r.endswith("and it has exactly 0 empty neighbours.") for r in second)


@pytest.mark.parametrize(
    "sentence",
    [
        "A dead cell becomes alive unless it has 3 alive neighbours and 1 dead neighbour or 5 "
        "alive neighbours.",
        "A dead cell becomes alive if it has 3 alive neighbours and 1 dead neighbour or 5 alive "
        "neighbours with probability 0.5.",
    ],
)
def test_no_answer_where_separate_sentences_would_mean_something_else(sentence):
    result = parse(LIFE + sentence)
    assert result.errors and not any(q.answers for q in questions(result))


@pytest.mark.parametrize(
    "text",
    [
        "A tree becomes fire with probability 0.3 if it has a fire neighbour, otherwise empty.",
        "A tree becomes fire with probability 0.3 if it has a fire neighbour, otherwise it becomes "
        "empty.",
        "A tree becomes fire with probability 0.3 if it has a fire neighbour. Otherwise it becomes "
        "empty.",
        "A tree becomes fire with probability 0.3 if it has a fire neighbour, and otherwise it "
        "becomes empty. Fire always becomes empty.",
    ],
)
def test_which_otherwise(text):
    answers = ask(FOREST + text)
    assert list(answers) == ["When the condition does not hold", "When the draw fails"]
    fails, draw = (parse(t).automaton for t in answers.values())
    burns = {"from": "tree", "to": "fire", "probability": 0.3}
    near = "A tree becomes empty if it has {} fire neighbour."
    ash = "Fire always becomes empty." if "Fire always" in text else ""
    chance = "A tree becomes fire with probability 0.3 if it has a fire neighbour."
    assert burns["probability"] == fails.rules[0].probability == draw.rules[0].probability
    for automaton, quantity in ((fails, "no"), (draw, "a")):
        same = parse(f"{FOREST}{chance} {near.format(quantity)} {ash}").automaton
        assert behaviour(automaton) == behaviour(same)


def test_contradictions_keep_one_or_the_other():
    answers = ask(f"{LIFE}{BIRTH}The grid is 40 by 30.\nThe grid is 50 by 50.")
    assert list(answers) == ['Keep "40 by 30"', 'Use "50 by 50"']
    grids = [describe_grid(parse(t).automaton) for t in answers.values()]
    assert grids == ["40 x 30, edges wrap around", "50 x 50, edges wrap around"]


def test_a_contradiction_never_drops_something_else():
    result = parse(f"{LIFE}{BIRTH}The grid is 40 by 30. The grid is 60 wide.")
    assert result.errors and not any(q.answers for q in questions(result))


@pytest.mark.parametrize(
    "text,label,new",
    [
        (
            LIFE + "A dead cell becomes alvie if exactly 3 neighbours are alive.",
            'Change "alvie" to "alive"',
            LIFE + "A dead cell becomes alive if exactly 3 neighbours are alive.",
        ),
        (
            LIFE + BIRTH + "The gird is 50 by 50.",
            'Change "gird" to "grid"',
            LIFE + BIRTH + "The grid is 50 by 50.",
        ),
        (
            LIFE + BIRTH + "Start with 12 alive cells.",
            "Use 1% alive cells",
            LIFE + BIRTH + "Start with 1% alive cells.",
        ),
        (
            LIFE + BIRTH + "A live cell survives with 2 or 3 live neighbours.",
            'Add "otherwise it dies"',
            LIFE + BIRTH + "A live cell survives with 2 or 3 live neighbours, otherwise it dies.",
        ),
        (
            "Cells are on or off. An on cell stays on if it has 2 on neighbours.",
            'Add "otherwise it becomes off"',
            "Cells are on or off. An on cell stays on if it has 2 on neighbours, otherwise it "
            "becomes off.",
        ),
    ],
)
def test_quick_fixes(text, label, new):
    assert ask(text) == {label: new}
    assert parse(new).ok and not parse(new).warnings


@pytest.mark.parametrize(
    "text",
    [
        LIFE + "A dead cell sometimes becomes alive.",  # how likely?
        LIFE + BIRTH + "Start with some alive cells.",  # how many?
        LIFE + "A dead cell becomes burning if it has 3 alive neighbours.",
        FOREST + "A tree stays a tree if it has 2 tree neighbours.",  # what do the others do?
        LIFE + BIRTH + "Start with 5000 alive cells.",  # more than there are
    ],
)
def test_what_only_the_user_knows_is_not_guessed(text):
    result = parse(text)
    assert (result.errors or result.warnings) and not any(q.answers for q in questions(result))


def test_answers_settle_one_problem_at_a_time():
    text = f"{LIFE}{BIRTH}Only adjacent cells count. The grid is 40 by 30. The grid is 50 by 50."
    result = parse(text)
    asked = questions(result)
    assert [len(q.answers) for q in asked] == [2, 2]
    for question in asked:
        for answer in question.answers:
            assert len(parse(answer.text).errors) == 1


def test_words_with_one_meaning_ask_nothing():
    assert CORPUS_DIR.exists()
    for block in all_blocks(unsupported=False):
        assert all(o.leaves_out for o in parse(block.text).offers), block.text


def test_every_answer_to_an_unsupported_description_helps():
    for block in all_blocks(unsupported=True):
        result = parse(block.text)
        for question in questions(result):
            for answer in (*question.answers, *filter(None, [question.leave_out])):
                assert len(parse(answer.text).errors) < max(1, len(result.errors))


@pytest.mark.parametrize(
    "typed,label",
    [
        ("onfire", 'Change "onfire" to "on fire"'),
        ("f re", None),
        ("f\nre", None),
    ],
)
def test_a_typo_can_be_one_word_for_two(typed, label):
    text = f"{FOREST}A tree cell becomes {typed} if it has 1 fire neighbour."
    assert parse(text).errors  # and no exception
    if label:
        assert parse(ask(text)[label]).ok


def test_otherwise_is_only_added_for_the_cells_it_is_about():
    text = (
        "Cells are dead, alive or dying.\nAlive and dying cells survive with 2 alive neighbours.\n"
        + BIRTH
    )
    fixed = ask(text)['Add "All other alive cells become dead."']
    assert [r for r in rules(fixed) if "dead if" in r] == [
        "An alive cell becomes dead if it has a number of alive neighbours other than 2."
    ]


@pytest.mark.parametrize("joint", [", otherwise they die.", ". Otherwise they die."])
def test_which_otherwise_after_surviving_with_a_chance(joint):
    text = f"{LIFE}Alive cells survive with 2 alive neighbours with probability 0.8{joint}\n{BIRTH}"
    answers = ask(text)
    draw = "An alive cell becomes dead if it has exactly 2 alive neighbours, with probability 0.2."
    other = "An alive cell becomes dead if it has a number of alive neighbours other than 2."
    assert {label: rules(new)[:-1] for label, new in answers.items()} == {
        "Only when the draw fails": [draw],
        "Also when the condition does not hold": [draw, other],
    }


def test_no_answer_swaps_two_kinds_of_start():
    told = FOREST + "Start with fire in the top left corner and trees at random."
    assert all(not question.answers for question in questions(parse(told)))
