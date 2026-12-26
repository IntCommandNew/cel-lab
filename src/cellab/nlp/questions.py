"""Problems of a description that can be settled by choosing an answer.

An answer is the whole description with a few words changed, so nothing is remembered outside the
text. Each one is parsed before it is given out: it has to settle its problem.
"""

from __future__ import annotations

from dataclasses import dataclass

from cellab.nlp.parser import parse
from cellab.nlp.result import Offer, ParseResult

MAX_TRIED = 12  # answers; each is one more reading of the whole text


@dataclass(frozen=True)
class Answer:
    label: str
    text: str  # the description once this is chosen


@dataclass(frozen=True)
class Question:
    message: str  # of the issue it settles
    answers: tuple[Answer, ...]


def _edited(text: str, offer: Offer) -> str:
    for start, end, new in sorted(offer.edits, reverse=True):
        text = text[:start] + new + text[end:]
    return text


def _trouble(result: ParseResult) -> tuple[int, int]:
    return len(result.errors), len(result.warnings)


def questions(result: ParseResult) -> list[Question]:
    """The questions the text leaves open, in the order of its issues."""
    before = _trouble(result)
    found: dict[str, list[Answer]] = {}
    for offer in result.offers[:MAX_TRIED]:
        text = _edited(result.text, offer)
        if _trouble(parse(text)) < before:
            found.setdefault(offer.message, []).append(Answer(offer.label, text))
    return [
        Question(issue.message, tuple(found[issue.message]))
        for issue in result.issues
        if issue.message in found
    ]
