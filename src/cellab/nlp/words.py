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
# The sign of a negative number is not skipped: "-20" is no 20, but "2-3" has two numbers.
POSITIVE = r"(?<![\d.])(?<!\s-)(?<!^-)"
NUMBER = rf"(?:{POSITIVE}\d+(?!\.?\d)|\b{_WORDS}\b)"
_NUMBER = re.compile(NUMBER)
MAX_DIGITS = 18  # a longer number is too large for everything, and slow or refused by Python


def read_number(text: str) -> int:
    """The value of something `NUMBER` matched: "12", "twelve", "twenty-five", "a hundred"."""
    if not _NUMBER.fullmatch(text):
        raise ValueError(f"'{text}' is not a whole number.")
    if text.isdecimal():
        return int(text) if len(text) <= MAX_DIGITS else 10**MAX_DIGITS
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
    ("wire", "conductor"),
)


def _plural(word: str) -> str:
    if re.search(r"[^aeiou]y$", word):
        return word[:-1] + "ies"
    return word + ("es" if re.search(r"(?:s|x|ch|sh)$", word) else "s")


def _singular(word: str) -> set[str]:
    """What a state declared in the plural is called alone: "tree" for "trees"."""
    if len(word) <= 3 or not re.search(r"[^aius]s$", word):
        return set()
    return {word[:-1], word[:-3] + "y"} if re.search(r"[^aeiou]ies$", word) else {word[:-1]}


def state_words(names: list[str] | tuple[str, ...]) -> dict[str, str]:
    """Every word that means a declared state -> the state's name.

    A declared name always means itself, and a word that could mean two of the states means
    neither: the parser asks instead of guessing.
    """
    candidates: dict[str, set[str]] = {}
    for name in names:
        words = {name, *_singular(name)}
        words |= {w for group in STATE_SYNONYMS if words.intersection(group) for w in group}
        if len(name) > 1:  # not for one-letter states: "as" is not the plural of "a"
            words.add(_plural(name))
        for word in words:
            candidates.setdefault(word, set()).add(name)
    # A burning tree is a fire cell, not a tree.
    if len(fires := candidates.get("burning", set())) == 1 and "tree" in candidates:
        for word in ("burning tree", "burning trees", "tree on fire", "trees on fire"):
            candidates.setdefault(word, set()).update(fires)
    found = {word: next(iter(of)) for word, of in candidates.items() if len(of) == 1}
    return found | {name: name for name in names}
