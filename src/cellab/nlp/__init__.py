"""Deterministic natural-language parser (rules, regexes, templates). No AI/LLM calls.

`parse(text)` turns an English description into a `ParseResult`: the automaton, or the reasons
there is none. What it must understand is in examples/automata (tests/nlp/test_corpus.py).
"""

from cellab.nlp.parser import parse
from cellab.nlp.result import UNREAD, ParseResult, Span

# Optional features that work; corpus descriptions marked "needs: ..." are tested once theirs is
# listed (see examples/automata/README.md for the names).
FEATURES: frozenset[str] = frozenset({"shorthand"})

__all__ = ["FEATURES", "UNREAD", "ParseResult", "Span", "parse"]
