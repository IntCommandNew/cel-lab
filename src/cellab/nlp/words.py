"""Vocabulary shared by the templates: numbers and other words for a state."""

from __future__ import annotations

import re

# fmt: off
_UNITS = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen",
)
_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
# fmt: on
SMALL_NUMBERS = _UNITS  # zero to nineteen: the states of a cyclic automaton
_VALUES = {word: i for i, word in enumerate(_UNITS)}
_VALUES |= {word: 10 * i for i, word in enumerate(_TENS, 2)}

_DIGIT = "|".join(_UNITS[1:10])
_BELOW_100 = rf"(?:(?:{'|'.join(_TENS)})(?:[- ](?:{_DIGIT}))?|{'|'.join(_UNITS)})"
_WORDS = (
    rf"(?:(?:an?|one) thousand"
    rf"|(?:an?|{_DIGIT}) hundred(?:(?: and)? {_BELOW_100})?"
    rf"|{_BELOW_100})"
)

# A whole number, in digits or words, as a piece of a larger pattern (no groups inside).
NUMBER = rf"(?:(?<![\d.])\d+(?!\.?\d)|\b{_WORDS}\b)"
_NUMBER = re.compile(NUMBER)


def read_number(text: str) -> int:
    """The value of something `NUMBER` matched: "12", "twelve", "twenty-five", "a hundred"."""
    if not _NUMBER.fullmatch(text):
        raise ValueError(f"'{text}' is not a whole number.")
    if text.isdecimal():
        return int(text)
    total = 0
    for word in re.split(r"[- ]", text):
        if word in ("hundred", "thousand"):
            total = (total or 1) * (100 if word == "hundred" else 1000)
        else:
            total += _VALUES.get(word, 0)  # "a" and "and" add nothing
    return total


# Words for the same state. Whichever one the user declares, the others mean it too.
STATE_SYNONYMS = (
    ("alive", "live", "living"),
    ("dead", "lifeless"),
    ("empty", "blank", "vacant"),
    ("fire", "burning", "on fire"),
    ("susceptible", "healthy"),
    ("infected", "sick", "ill"),
    ("recovered", "immune"),
)


def _plural(word: str) -> str:
    if re.search(r"[^aeiou]y$", word):
        return word[:-1] + "ies"
    return word + ("es" if re.search(r"(?:s|x|ch|sh)$", word) else "s")


def state_words(names: list[str] | tuple[str, ...]) -> dict[str, str]:
    """Every word that means a declared state -> the state's name.

    A declared name always means itself, and a word that could mean two of the states means
    neither: the parser asks instead of guessing.
    """
    candidates: dict[str, set[str]] = {}
    for name in names:
        words = {name, *(w for group in STATE_SYNONYMS if name in group for w in group)}
        if len(name) > 1:  # not for one-letter states: "as" is not the plural of "a"
            words.add(_plural(name))
        for word in words:
            candidates.setdefault(word, set()).add(name)
    found = {word: next(iter(of)) for word, of in candidates.items() if len(of) == 1}
    return found | {name: name for name in names}
