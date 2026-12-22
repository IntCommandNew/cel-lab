"""Deterministic natural-language parser (rules, regexes, templates). No AI/LLM calls.

Under construction: `parse` is exported here once it reads the whole corpus in examples/automata
(exporting it switches on the parsing tests in tests/nlp/test_corpus.py).
"""

from cellab.nlp.result import UNREAD, ParseResult, Span

__all__ = ["UNREAD", "ParseResult", "Span"]
