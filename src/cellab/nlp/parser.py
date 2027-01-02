"""From a description to an automaton: sentences -> world -> rules -> definition -> validation."""

from __future__ import annotations

import re

from cellab.model import Issue, validate
from cellab.nlp.assemble import build_definition
from cellab.nlp.combine import combine
from cellab.nlp.families import known_definition
from cellab.nlp.leave_out import leave_out
from cellab.nlp.normalize import Sentence, sentences
from cellab.nlp.result import UNREAD, ParseResult, Span
from cellab.nlp.rules import read_rules
from cellab.nlp.start import pattern_note
from cellab.nlp.suggest import Explainer, not_here, out_of_scope
from cellab.nlp.world import World, read_world

MAX_EXPLAINED_LENGTH = 200  # characters; every trial reads the sentence again
MAX_EXPLAINED = 10  # unread sentences that get a tried-out suggestion; the rest are only quoted


def _explain(world: World, found: list[Sentence], unread: list[Sentence], explained: int) -> None:
    """Report the sentences nothing could read, the first `explained` with a suggestion."""
    names = world.state_names
    known_types = f"States: {', '.join(names)}.\n" if len(names) > 1 else ""

    def may_leave_out(sentence: Sentence) -> None:
        """After its message was added: the user can also do without the sentence."""
        offer = leave_out(world.text, world.issues[-1].message, sentence, found, names)
        if names and offer:  # without cell types it would not help
            world.offers.append(offer)

    for number, sentence in enumerate(unread):
        world.spans.append(Span(sentence.start, sentence.end, UNREAD))
        words = world.quote(sentence.start, sentence.end)
        if len(sentence.text) > MAX_EXPLAINED_LENGTH:
            world.problem(f'Not understood: "{words[:80]}...". Try splitting it into sentences.')
            may_leave_out(sentence)
            continue
        if number >= explained:
            world.problem(f'Not understood: "{words}".')
            continue
        if missing := not_here(sentence):
            why, instead = missing
            place = sentence.start, sentence.end
            offers = [(f"Use {name}", [(*place, name)]) for name in instead] if not names else ()
            world.problem(f'"{words}": {why}.', offers=offers)
            world.refused = world.refused or not names  # the cell types are not what is missing
            may_leave_out(sentence)
            continue
        # "Otherwise it dies" is only readable after the sentence it continues.
        at = found.index(sentence)
        before = world.quote(found[at - 1].start, found[at - 1].end) + ".\n" if at else ""

        def readable(text: str, context: str = known_types + before) -> bool:
            tried = context + text
            left = read_rules(read_world(tried, sentences(tried)))[1]
            return all(s.end <= len(context) for s in left)

        explainer = Explainer(world.text, names, readable)
        if names:
            world.problem(explainer.explain(sentence), offers=explainer.offers(sentence))
            may_leave_out(sentence)
        elif fixed := explainer.correction(sentence):
            message = f'Not understood: "{words}". Did you mean "{fixed}"?'
            world.problem(message, offers=explainer.offers(sentence))
        elif reason := out_of_scope(sentence):
            world.problem(f'Not understood: "{words}". {reason}.')
        # Without cell types no rule can be read: that is the problem to report, once.


def _in_the_users_words(issues: list[Issue], sources: list[str]) -> list[Issue]:
    """The validator speaks of "Rule 1" and JSON fields; the user wrote sentences."""
    result = []
    for issue in issues:
        message = issue.message
        if match := re.match(r"rules\[(\d+)\]", issue.path):
            index = int(match[1])
            if index < len(sources):
                message = re.sub(r"^Rule \d+", lambda _, i=index: f'"{sources[i]}"', message)
        result.append(Issue(issue.level, "", message))
    return result


def parse(text: str, explain: bool = True) -> ParseResult:
    """`explain=False` is quicker: unread sentences are only quoted, without a suggestion."""
    found = sentences(text)
    world = read_world(text, found)
    rules, unread = read_rules(world)
    _explain(world, found, unread, MAX_EXPLAINED if explain else 0)
    definition, notices = build_definition(world, [rule for rule, _ in rules])
    sources = [words for _, words in rules]
    if definition is not None and world.known:  # its rules come from the words that named it
        known_words = world.said.get("threshold", world.said["known"])
        known_name = known_definition(world.known)["name"] if world.name else definition["name"]
        sources = combine(definition, known_name, known_words, rules, world.told, world.problem)
    issues = world.issues + notices
    automaton = None
    if definition is not None:
        checked = validate(definition)
        automaton = checked.automaton
        found_wrong = [
            i for i in checked.issues if not (unread and not rules and i.path == "rules")
        ]  # "there are no rules" is no news when the rules could not be read
        issues += _in_the_users_words(found_wrong, sources)
    if automaton and (note := pattern_note(world, automaton)):
        issues.append(Issue("info", "", note))
    spans = sorted(world.spans, key=lambda s: (s.start, -s.end))
    return ParseResult(automaton, issues, text, spans, world.offers)
