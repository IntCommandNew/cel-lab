import re

import pytest

from cellab.nlp.words import NUMBER, read_number, state_words


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("0", 0),
        ("12", 12),
        ("zero", 0),
        ("three", 3),
        ("nineteen", 19),
        ("twenty", 20),
        ("twenty-five", 25),
        ("sixty four", 64),
        ("a hundred", 100),
        ("one hundred and one", 101),
        ("two hundred fifty", 250),
        ("one thousand", 1000),
    ],
)
def test_read_number(text, value):
    assert read_number(text) == value


@pytest.mark.parametrize("text", ["", "alive", "2.5", "one two", "sevens", "-1", "hundred"])
def test_not_a_whole_number(text):
    with pytest.raises(ValueError, match="not a whole number"):
        read_number(text)


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("40x30", ["40", "30"]),
        ("sixty by forty-five", ["sixty", "forty-five"]),
        ("2 or 3, 4", ["2", "3", "4"]),
        ("0.5% of 100", ["100"]),
        ("someone often weighs ten stones", ["ten"]),
        ("b3/s23", ["3", "23"]),
    ],
)
def test_numbers_inside_a_sentence(text, found):
    assert re.findall(NUMBER, text) == found


def test_state_synonyms_and_plurals():
    words = state_words(["empty", "tree", "fire"])
    assert words["burning"] == words["on fire"] == words["fires"] == "fire"
    assert words["trees"] == "tree"
    assert "alive" not in words


def test_synonyms_work_from_whichever_word_was_declared():
    assert state_words(["dead", "live"])["alive"] == "live"


def test_a_declared_name_always_means_itself():
    words = state_words(["burning", "fire"])
    assert words["burning"] == "burning" and words["fire"] == "fire"
    assert "on fire" not in words  # could be either one


def test_one_letter_and_number_states():
    assert state_words(["a", "b"]) == {"a": "a", "b": "b"}
    assert state_words(["one", "two"])["two"] == "two"
