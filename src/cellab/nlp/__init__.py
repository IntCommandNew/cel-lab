"""Deterministic natural-language parser (rules, regexes, templates). No AI/LLM calls.

`parse(text)` turns an English description into a `ParseResult`: the automaton, or the reasons
there is none. `in_english(automaton)` is the way back. What `parse` must understand is in
examples/automata (tests/nlp/test_corpus.py). `read_question(text, automaton, last_generation)`
reads a question about a run.
"""

from cellab.nlp.ask import Asked, example_questions, read_question
from cellab.nlp.parser import parse
from cellab.nlp.questions import Answer, Question, questions
from cellab.nlp.readback import English, in_english
from cellab.nlp.result import PROBLEM, UNREAD, ParseResult, Span

# Optional features that work; corpus descriptions marked "needs: ..." are tested once theirs is
# listed (see examples/automata/README.md for the names).
FEATURES: frozenset[str] = frozenset({"shorthand", "initial-world"})

__all__ = [
    "FEATURES",
    "PROBLEM",
    "UNREAD",
    "Answer",
    "Asked",
    "English",
    "ParseResult",
    "Question",
    "Span",
    "example_questions",
    "in_english",
    "parse",
    "questions",
    "read_question",
]
