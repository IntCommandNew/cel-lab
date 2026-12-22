"""From a description to an automaton: sentences -> world -> rules -> definition -> validation."""

from __future__ import annotations

from cellab.model import validate
from cellab.nlp.assemble import build_definition
from cellab.nlp.normalize import sentences
from cellab.nlp.result import UNREAD, ParseResult, Span
from cellab.nlp.rules import read_rules
from cellab.nlp.world import read_world


def parse(text: str) -> ParseResult:
    world = read_world(text, sentences(text))
    rules, unread = read_rules(world)
    for sentence in unread:
        world.problem(f'Not understood: "{world.quote(sentence.start, sentence.end)}".')
        world.spans.append(Span(sentence.start, sentence.end, UNREAD))
    definition, notices = build_definition(world, rules)
    checked = validate(definition) if definition else None
    return ParseResult(
        checked.automaton if checked else None,
        world.issues + notices + (checked.issues if checked else []),
        text,
        sorted(world.spans, key=lambda s: (s.start, -s.end)),
    )
