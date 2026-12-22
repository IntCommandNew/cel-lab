from pathlib import Path

import pytest

from cellab.nlp.normalize import sentences

CORPUS = sorted((Path(__file__).resolve().parents[2] / "examples" / "automata").glob("*.txt"))


def texts(description: str) -> list[str]:
    return [s.text for s in sentences(description)]


@pytest.mark.parametrize(
    "phrase",
    [
        "becomes",
        "become",
        "turns into",
        "Turn  into",
        "turns to",
        "changes to",
        "change into",
        "switches to",
        "will become",
        "will turn into",
        "transforms into",
        "is turned into",
    ],
)
def test_ways_to_say_becomes(phrase):
    assert texts(f"A dead cell {phrase} alive.") == ["a dead cell becomes alive"]


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("Neighbors, neighboring, NEIGHBORHOOD", "neighbours, neighbouring, neighbourhood"),
        ("one gray cell in the center", "one grey cell in the centre"),
        ("the epicenters", "the epicenters"),
        ("The grid doesn't wrap", "the grid does not wrap"),
        ("it can't, cannot, won't", "it can not, can not, will not"),
        (
            "if it's dead and that's all its\n neighbours",
            "if it is dead and that is all its neighbours",
        ),
        ("40 \u00d7 30", "40 x 30"),
        ("\u201clive\u201d cells don\u2019t", '"live" cells do not'),
        ("\u2265 3", ">= 3"),
        ("It turns off", "it turns off"),  # not "becomes": the rule templates read this one
        ("Cells outside will be dead", "cells outside will be dead"),
    ],
)
def test_wording(typed, expected):
    assert texts(typed) == [expected]


def test_number_words_stay_words():
    """They may be state names; the templates decide."""
    text = "a two cell becomes three if at least two neighbours are three"
    assert texts(text) == [text]


def test_sentences_end_at_punctuation_but_not_inside_numbers():
    assert texts("Start with 0.5% fire. It burns; otherwise it dies!") == [
        "start with 0.5% fire",
        "it burns",
        "otherwise it dies",
    ]


def test_a_wrapped_line_continues_the_sentence():
    assert texts("A cell becomes alive if exactly\n3 neighbours are alive,\nOtherwise dead.") == [
        "a cell becomes alive if exactly 3 neighbours are alive, otherwise dead"
    ]


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_lines_without_full_stops(newline):
    lines = ["The grid is 40 by 30", "Cells are dead or alive", "", "edges wrap"]
    assert texts(newline.join(lines)) == [
        "the grid is 40 by 30",
        "cells are dead or alive",
        "edges wrap",
    ]


@pytest.mark.parametrize(
    "marks",
    [
        "- - -",
        "* * *",
        "\u2022 \u2022 \u2022",
        "1. 2. 3.",
        "1) 2) 3)",
    ],
)
def test_lists(marks):
    a, b, c = marks.split()
    text = f"Rules:\n{a} firing becomes dying\n{b} dying becomes off\n  {c} off stays off"
    assert texts(text) == ["rules", "firing becomes dying", "dying becomes off", "off stays off"]


def test_a_number_ending_a_wrapped_sentence_is_not_a_list_item():
    assert texts("The number of alive neighbours is exactly\n3. Then it lives.") == [
        "the number of alive neighbours is exactly 3",
        "then it lives",
    ]


@pytest.mark.parametrize("text", ["", "  \n\n ", "...", "- \n- "])
def test_nothing_to_read(text):
    assert sentences(text) == []


def test_source_points_at_the_users_own_words():
    text = "Edges wrap.  A dead cell  turns\n into alive near 3 Neighbors."
    sentence = sentences(text)[1]

    def original(part: str) -> str:
        at = sentence.text.index(part)
        start, end = sentence.source(at, at + len(part))
        return text[start:end]

    assert original("becomes") == "turns\n into"
    assert original("dead cell") == "dead cell"
    assert original("3 neighbours") == "3 Neighbors"
    assert text[sentence.start : sentence.end] == text[13:-1]
    with pytest.raises(ValueError, match="No text"):
        sentence.source(2, 2)


def test_capitals_can_be_recovered():
    """The voter model's "a A cell": only the original tells the state from the article."""
    text = "An A cell becomes B"
    sentence = sentences(text)[0]
    start, end = sentence.source(3, 4)
    assert sentence.text[3] == "a" and text[start:end] == "A"


def test_characters_that_grow_in_lower_case_do_not_shift_positions():
    text = "\u0130\u0130 cells are Dead"
    sentence = sentences(text)[0]
    at = sentence.text.index("dead")
    start, end = sentence.source(at, at + 4)
    assert text[start:end] == "Dead"


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: p.stem)
def test_no_word_of_the_corpus_is_lost(path):
    text = path.read_text(encoding="utf-8")
    found = sentences(text)
    covered: set[int] = set()
    for s in found:
        assert len(s.text) == len(s.starts) == len(s.ends)
        assert list(s.starts) == sorted(s.starts) and list(s.ends) == sorted(s.ends)
        assert not covered & set(range(s.start, s.end)), "sentences overlap"
        covered |= set(range(s.start, s.end))
        inside = set()
        for a, b in zip(s.starts, s.ends, strict=True):
            inside |= set(range(a, b))
        assert inside == set(range(s.start, s.end))
    assert not [text[i] for i in range(len(text)) if text[i].isalnum() and i not in covered]
