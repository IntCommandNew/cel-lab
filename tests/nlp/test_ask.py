"""Questions about a run in English (cellab.nlp.ask), asked about runs of 50 generations."""

import pytest

from cellab.analysis import QUESTIONS
from cellab.model import automaton_from_dict, automaton_to_dict
from cellab.nlp import example_questions, read_question
from cellab.nlp.ask import MAX_LENGTH
from cellab.presets import load_preset, preset_ids

LIFE = load_preset("game-of-life").automaton
FOREST = load_preset("forest-fire").automaton
CYCLIC = load_preset("cyclic-4").automaton  # zero, one, two, three
LAST = 50


def read(text, automaton=LIFE, last=LAST):
    return read_question(text, automaton, last)


def renamed(*names):
    data = automaton_to_dict(LIFE)
    for state, new in zip(data["states"], names, strict=True):
        state["name"] = new
    data["rules"] = []
    data["default_state"] = names[0]
    data.pop("initial_world", None)
    result = automaton_from_dict(data)
    return getattr(result, "automaton", result)


@pytest.mark.parametrize(
    "text,state,n",
    [
        ("How many alive cells after 50 steps?", "alive", 50),
        ("how many cells are alive at the end", "alive", 50),
        ("After 1,000 generations, how many living cells are there?", "alive", 1000),
        ("What's the number of dead cells in generation 7?", "dead", 7),
        ("How many cells of type dead are there at step 3?", "dead", 3),
        ("How many alive cells will there be after a hundred iterations?", "alive", 100),
        ("how many alive cells after the 20th generation", "alive", 20),
        ("how many alive cells are there in 100 steps", "alive", 100),
        ("How many cells are alive at the start?", "alive", 0),
        ("How many alive cells does the world start with?", "alive", 0),
        ("Tell me how many cells are dead in the final generation.", "dead", 50),
        ("how many alive cells after 50 steps from the start", "alive", 50),
        ("Count the alive cells after 5 steps", "alive", 5),
    ],
)
def test_counting(text, state, n):
    asked = read(text)
    assert (asked.question, asked.inputs, asked.notes) == ("count", {"n": n, "state": state}, ())


@pytest.mark.parametrize(
    "text,automaton,state",
    [
        ("How many trees are left after 9 steps?", FOREST, "tree"),
        ("How many cells are on fire after 9 steps?", FOREST, "fire"),
        ("How many burning cells after 9 steps?", FOREST, "fire"),
        ("How many two cells after 9 steps?", CYCLIC, "two"),
        ("How many cells are in state 2 after 9 steps?", CYCLIC, "two"),
        ("How many gray cells after 9 steps?", renamed("White", "Gray"), "Gray"),
        ("How many cells are left after 9 steps?", renamed("right", "left"), "left"),
        ("How many old wood cells after 9 steps?", renamed("new", "Old Wood"), "Old Wood"),
    ],
)
def test_other_cell_types_and_words(text, automaton, state):
    assert read(text, automaton).inputs == {"n": 9, "state": state}


@pytest.mark.parametrize(
    "text,n",
    [
        ("What does the world look like after 100 generations?", 100),
        ("show me generation 7", 7),
        ("What is the state after 20 iterations?", 20),
        ("How will the grid look after twenty-five steps?", 25),
        ("What will it look like in the end?", 50),
        ("What is the initial state?", 0),
    ],
)
def test_the_world_after_n(text, n):
    asked = read(text)
    assert (asked.question, asked.inputs, asked.notes) == ("state_after", {"n": n}, ())


@pytest.mark.parametrize(
    "question,text,limit",
    [
        ("stable", "When does it stop changing?", None),
        ("stable", "When does the system reach a stable state?", None),
        ("stable", "Does the world ever settle down?", None),
        ("stable", "How many generations until it is stable?", None),
        ("stable", "After how many steps does it stabilize?", None),
        ("stable", "Does it become stable within 5000 steps?", 5000),
        ("stable", "Does it stabilise by generation 300?", 300),
        ("cycle", "Does the simulation enter a cycle?", None),
        ("cycle", "Does it repeat?", None),
        ("cycle", "What is the period?", None),
        ("cycle", "How often does it repeat?", None),
        ("cycle", "Is there a cycle in the first 2,000 generations?", 2000),
    ],
)
def test_searches(question, text, limit):
    asked = read(text)
    assert (asked.question, asked.notes) == (question, ())
    assert asked.inputs == ({} if limit is None else {"limit": limit})


@pytest.mark.parametrize(
    "text,inputs,note",
    [
        ("How many alive cells?", {"n": 50, "state": "alive"}, "No generation was named"),
        ("How many cells are alive now?", {"n": 50, "state": "alive"}, "Read as the end"),
        ("How many alive cells after 50 more steps?", {"n": 100, "state": "alive"}, "is gener"),
        ("Does it repeat in the next 200 steps?", {"limit": 250}, "generation 250"),
        ("Does it repeat within 10 steps?", {"limit": 10}, "already has 50 generations"),
    ],
)
def test_what_is_filled_in_is_said(text, inputs, note):
    asked = read(text)
    assert asked.inputs == inputs
    assert len(asked.notes) == 1 and note in asked.notes[0]


@pytest.mark.parametrize(
    "text,labels",
    [
        ("How many cells after 5 steps?", ["dead", "alive", "All cell types"]),
        ("How many alive and dead cells after 5 steps?", ["alive", "dead", "All cell types"]),
        ("How many zombies are there after 5 steps?", ["dead", "alive"]),
        ("How many alive cells after 5 steps and after 9 steps?", None),
        ("How many alive cells within 5 steps?", ["After 5 generations"]),
        ("How many alvie cells after 5 steps?", ["How many alive cells after 5 steps"]),
        ("When does it become stabel?", ["When does it become stable"]),
        ("Is it stable after 5 steps?", None),
        ("Does it become stable or repeat?", None),
    ],
)
def test_unclear_questions_have_answers_that_work(text, labels):
    asked = read(text)
    assert asked.question is None and asked.problem
    assert asked.answers if labels is None else [a.label for a in asked.answers] == labels
    assert all(read(a.text).question for a in asked.answers)


def test_an_answer_keeps_the_generation():
    asked = read("How many cells after 5 steps?")
    assert [read(a.text).inputs for a in asked.answers] == [
        {"n": 5, "state": "dead"},
        {"n": 5, "state": "alive"},
        {"n": 5},
    ]


@pytest.mark.parametrize(
    "text,said",
    [
        ("How many alive cells in the top row after 5 steps?", '"top row"'),
        ("How many cells are not alive?", '"not"'),
        ("How many cells become alive after 5 steps?", '"become"'),
        ("How many alive cells have 3 neighbours?", '"3 neighbours"'),
        ("How many alive cells after 2.5 steps?", '"after 2.5 steps"'),
        ("How many alive cells after 10-20 steps?", '"after 10-20 steps"'),
        ("How many alive cells after -5 steps?", '"after -5 steps"'),
        ("How many alive cells after 5k steps?", '"after 5k steps"'),
        ("How many alive cells after two hundred thousand steps?", '"thousand steps"'),
        ("How many alive cells when it is stable?", '"when"'),
        ("What is the state of the cell at row 3 after 5 steps?", '"cell"'),
        ("Show the alive cells after 5 steps", '"alive cells"'),
        ("Does it repeat every 2 generations?", '"2"'),
        ("Does it never become stable?", '"never"'),
        ("Is it unstable?", "not understood"),
        ("When do the alive cells die out?", "can not answer this"),
        ("Are there more alive cells than dead cells?", "can not answer this"),
        ("Hello", "not understood"),
        ("How many alive cells? When does it stop changing?", "one question at a time"),
        ("??", "Write a question"),
        ("How many alive cells " + "x" * MAX_LENGTH, "at most"),
    ],
)
def test_a_question_is_never_half_read(text, said):
    asked = read(text)
    assert asked.question is None and said in asked.problem
    assert all(read(a.text).question for a in asked.answers)


@pytest.mark.parametrize(
    "text", ["Does a glider appear?", "Does this pattern ever occur?", "Does the pattern repeat?"]
)
def test_patterns_are_asked_for_in_the_form(text):
    asked = read(text)
    assert asked.question is None and "Choose Pattern below" in asked.problem


def test_names_that_differ_only_in_capitals_are_not_mixed_up():
    assert read("How many a cells after 5 steps?", renamed("A", "a")).question is None


@pytest.mark.parametrize("preset", preset_ids())
@pytest.mark.parametrize("last", [0, 1, 50, 12_000])
def test_the_examples_are_read(preset, last):
    automaton = load_preset(preset).automaton
    asked = [read(q, automaton, last) for q in example_questions(automaton, last)]
    assert [a.question for a in asked] == ["count", "state_after", "stable", "cycle"]
    assert {a.question for a in asked} < set(QUESTIONS) and not any(a.notes for a in asked)


def test_the_article_is_not_a_cell_type():
    voter = load_preset("voter").automaton  # a and b
    asked = read("How many cells are there in a world?", voter)
    assert asked.question is None and "Which cell type" in asked.problem
    assert read("How many cells have a b state after 5 steps?", voter).inputs["state"] == "b"
    for text in ("How many a cells after 5 steps?", "How many cells are in state a after 5 steps?"):
        assert read(text, voter).inputs == {"n": 5, "state": "a"}
