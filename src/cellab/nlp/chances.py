"""Chances in rules: "a tree catches fire with probability 0.01", "trees have a 1% chance of dying".

The chance is taken out of the clause, so the rule templates read the rest as usual.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from cellab.nlp.normalize import Sentence
from cellab.nlp.start import DECIMAL, PERCENT, SHARE, read_share

_ODDS = r"(?:probability|chance|likelihood)"
_EACH_TIME = r"(?: (?:per|(?:(?:in|at) )?(?:each|every)) (?:generation|step|turn|tick))?"
_VALUE = rf"(?:{SHARE}|{DECIMAL})"


def _odds(n: int) -> str:
    """ "a 5% chance", "a probability of 0.05", "probability 0.05"."""
    return rf"(?:an? )?(?:(?P<p{n}>{_VALUE}) {_ODDS}|{_ODDS}(?: of| is)? (?P<p{n + 1}>{_VALUE}))"


# (pattern, what takes its place in the clause)
_PHRASES = tuple(
    (re.compile(pattern), instead)
    for pattern, instead in (
        (rf"^(?:with|at) {_odds(1)}{_EACH_TIME},? (?=\w)", ""),
        (rf"^there is {_odds(1)}{_EACH_TIME} (?:that|for) ", ""),
        (rf" (?:has|have) {_odds(1)}{_EACH_TIME} (?:of|to) ", " "),
        (rf",? (?:(?:but )?only )?(?:with|at) {_odds(1)}{_EACH_TIME}(?![\w%])", ""),
        # "becomes b with 30%", not "with 30% alive neighbours"
        (rf",? with (?P<p1>{PERCENT})(?=$|,| (?:and|or|if|when|otherwise)\b)", ""),
        (rf",? (?:in )?(?P<p1>{SHARE}) of (?:the time|(?:the |all )?cases)\b", ""),
        # "5% of the empty cells become trees"
        (rf"^(?P<p1>{SHARE}) of (?:(?:the|all) )*(?=\w)", ""),
    )
)
# After "a chance of": the form of the verb the rule templates know.
_VERBS = (
    ("becoming", "becomes"),
    ("turning into", "becomes"),
    ("turning", "turns"),
    ("changing to", "becomes"),
    ("getting", "gets"),
    ("being", "is"),
    ("catching", "catches"),
    ("igniting", "ignites"),
    ("dying", "dies"),
    ("recovering", "recovers"),
    ("surviving", "survives"),
    ("staying", "stays"),
    ("remaining", "remains"),
    ("coming", "comes"),
)
VAGUE = re.compile(
    r"\b(?:sometimes|rarely|seldom|occasionally|often|usually|maybe|might|may|perhaps|randomly"
    r"|at random|by chance|now and then)\b"
)
MENTIONED = re.compile(rf"\b{_ODDS}\b|%")


@dataclass(frozen=True)
class Chance:
    value: float
    place: tuple[int, int]  # in the original text


def _spliced(sentence: Sentence, start: int, end: int, new: str) -> Sentence:
    """The sentence with `start:end` replaced; the new characters point at the old ones."""
    a, b = sentence.source(start, end)
    return Sentence(
        sentence.text[:start] + new + sentence.text[end:],
        sentence.starts[:start] + (a,) * len(new) + sentence.starts[end:],
        sentence.ends[:start] + (b,) * len(new) + sentence.ends[end:],
    )


def take_chance(sentence: Sentence) -> tuple[Sentence, Chance] | None:
    """The clause without its chance, and the chance; None when it has none (or two)."""
    for pattern, instead in _PHRASES:
        match = pattern.search(sentence.text)
        if match is None:
            continue
        said = next(v for v in match.groupdict().values() if v is not None)
        start, end = match.span()
        while sentence.text[start] in ", ":
            start += 1
        while sentence.text[end - 1] in ", ":
            end -= 1
        chance = Chance(read_share(said), sentence.source(start, end))
        rest = _spliced(sentence, *match.span(), instead)
        if instead == " ":
            at = match.start() + 1
            for form, known in _VERBS:
                if re.match(rf"{form}\b", rest.text[at:]):
                    rest = _spliced(rest, at, at + len(form), known)
                    break
        if not rest.text or any(p.search(rest.text) for p, _ in _PHRASES):
            return None
        return rest, chance
    return None
