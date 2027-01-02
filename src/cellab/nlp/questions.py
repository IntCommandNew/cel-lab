"""Problems of a description that can be settled by choosing an answer.

An answer is the whole description with a few words changed, so nothing is remembered outside the
text. Each one is parsed before it is given out: it has to settle its problem.
"""

from __future__ import annotations

from dataclasses import dataclass

from cellab.nlp.parser import parse
from cellab.nlp.result import UNREAD, Offer, ParseResult

MAX_TRIED = 12  # answers of each sort; each is one more reading of the whole text


@dataclass(frozen=True)
class Answer:
    label: str
    text: str  # the description once this is chosen
    note: str = ""  # what to know before choosing it


@dataclass(frozen=True)
class Question:
    message: str  # of the issue it settles
    answers: tuple[Answer, ...]
    leave_out: Answer | None = None  # do without the sentence


def _edited(text: str, offer: Offer) -> str:
    for start, end, new in sorted(offer.edits, reverse=True):
        text = text[:start] + new + text[end:]
    return text


def _trouble(result: ParseResult) -> tuple[int, int]:
    return len(result.errors), len(result.warnings)


def _unread(result: ParseResult) -> int:
    return sum(span.kind == UNREAD for span in result.spans)


def questions(result: ParseResult) -> list[Question]:
    """The questions the text leaves open, in the order of its issues."""
    before = _trouble(result)
    found: dict[str, list[Answer]] = {}
    without: dict[str, Answer] = {}
    settling = [offer for offer in result.offers if not offer.leaves_out]
    leaving = [offer for offer in result.offers if offer.leaves_out]
    for offer in settling[:MAX_TRIED] + leaving[:MAX_TRIED]:
        text = _edited(result.text, offer)
        tried = parse(text, explain=not offer.leaves_out)
        if _trouble(tried) < before and _unread(tried) <= _unread(result):
            answer = Answer(offer.label, text, offer.note)
            if offer.leaves_out:
                without.setdefault(offer.message, answer)
            else:
                found.setdefault(offer.message, []).append(answer)
    return [
        Question(message, tuple(found.get(message, ())), without.get(message))
        for message in (issue.message for issue in result.issues)
        if message in found or message in without
    ]
