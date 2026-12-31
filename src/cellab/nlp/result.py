"""What the parser returns: an automaton or the reasons there is none, and how the text was read."""

from __future__ import annotations

from dataclasses import dataclass, field

from cellab.model import ValidationResult


@dataclass(frozen=True)
class Span:
    """Characters `start` to `end` (exclusive) of the original text, and what they were read as."""

    start: int
    end: int
    kind: str  # what it was read as ("state", "rule", ...) or UNREAD
    label: str = ""  # the value read, for people ("alive", "exactly 3")


@dataclass(frozen=True)
class Offer:
    """A possible answer to the problem `message`: pieces of the original text to replace. Not
    checked yet: `cellab.nlp.questions` only gives out those that settle the problem."""

    message: str
    label: str  # for a button
    edits: tuple[tuple[int, int, str], ...]  # (start, end, new text), not overlapping
    leaves_out: bool = False  # takes the sentence away instead of settling what it means
    note: str = ""  # what to know before choosing it


UNREAD = "unread"  # kind of a span no template matched
PROBLEM = "problem"  # kind of a span that was matched but makes no sense or contradicts another


@dataclass
class ParseResult(ValidationResult):
    """A `ValidationResult` that also remembers the text.

    Any error means no automaton, also when the rest of the text was understood: a description is
    never run half-read.
    """

    text: str = ""
    spans: list[Span] = field(default_factory=list)
    offers: list[Offer] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.errors:
            self.automaton = None
        for span in self.spans:
            if not 0 <= span.start < span.end <= len(self.text):
                raise ValueError(f"{span} is outside the text ({len(self.text)} characters).")

    def quote(self, span: Span) -> str:
        """The user's own words at `span`."""
        return self.text[span.start : span.end]

    @property
    def unread(self) -> list[Span]:
        return [s for s in self.spans if s.kind == UNREAD]
