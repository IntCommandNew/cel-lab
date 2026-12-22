"""Reads the transition rules: "a dead cell becomes alive if it has exactly 3 alive neighbours".

Every clause says what happens to cells of some states, under some condition: they change, or they
stay. "Otherwise it dies" and "all other live cells die" are about the cells no other clause of
that state speaks of, so they are worked out last. No rule is ever added that was not said: a cell
nothing is said about keeps its state.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from cellab.nlp.conditions import (
    NEIGHBOUR_TOTAL,
    Condition,
    ConditionReader,
    counts_allowed,
    negate,
)
from cellab.nlp.every_state import CycleSentence, MajoritySentence, Moves
from cellab.nlp.normalize import Sentence
from cellab.nlp.result import Span
from cellab.nlp.words import read_number, state_words
from cellab.nlp.world import World, neighbourhood_of

# Verbs that name the new state themselves -> a word for that state.
_VERBS = {
    r"dies?|is killed|are killed": "dead",
    r"(?:is|are) born|comes? (?:to life|alive)|lives?": "alive",
    r"(?:catch(?:es)?|goes up in) fire|ignites?": "fire",
    r"recovers?": "recovered",
    r"crystalli[sz]es?": "crystal",
}
_KEEP = (
    r"(?:survives?|lives? on|(?:does|do) not change|(?:stays?|remains?)"
    r"(?: (?:the same|unchanged|as (?:it is|they are)))?|(?:is|are) unchanged"
    r"|keeps? (?:its|their)(?: (?:own|current))? state)"
)
_TIME = r"(?:,? (?:(?:in|at|on|to|after) )+(?:the |one )(?:next )?(?:generation|step|turn|tick))?"
_IF = r"(?:only )?(?:if|when|whenever|as long as|provided(?: that)?)"
_LEAD = r"(?:(?:similarly|also|finally|then|and|but),? )*"
# A longer sentence is not a rule, and matching one could take minutes.
MAX_LENGTH = 500  # characters
_CLAUSE_JOINT = re.compile(r",? (?:and|but|while|whereas) |, (?=otherwise\b)")


@dataclass(frozen=True)
class _Event:
    """What happens to cells in `state`: they become `to` (`to == state`: they stay)."""

    state: str
    to: str
    when: Condition
    other: bool  # "otherwise", "all other ...": only when no other event of the state applies
    explicit: bool  # the clause names this state, or says that it stays
    words: str  # the user's


class RuleReader:
    def __init__(self, world: World) -> None:
        self.world = world
        self.names = world.state_names
        self.words = state_words(self.names)
        self.size = self._neighbours()
        self.conditions = ConditionReader(self.words, self.names, self.size)
        self.events: list[_Event] = []
        self.subject: list[str] | None = None  # what "it" is
        self.clause, self.if_first = self._patterns()
        self.majority = MajoritySentence(self.names, self.size)
        self.cycle = CycleSentence(self.words, self.names, self.conditions)

    def _neighbours(self) -> int:
        """Cells in the neighbourhood; "any of its four neighbours" tells it too."""
        for sentence in self.world.rest:
            for match in NEIGHBOUR_TOTAL.finditer(sentence.text):
                start, end = sentence.source(*match.span())
                facts = neighbourhood_of(read_number(match["total"]))
                if isinstance(facts, str):
                    self.world.problem(f'"{self.world.quote(start, end)}": {facts}.')
                else:
                    self.world.tell(facts, start, end)
        return self.world.neighbourhood_shape().size

    def _patterns(self) -> tuple[re.Pattern, re.Pattern]:
        state = "|".join(re.escape(w) for w in sorted(self.words, key=len, reverse=True))
        one = rf"(?:(?:an?|the) )?(?:{state})"
        other = r"(?:all |any |every |the )?(?:other|remaining)"
        det = rf"(?:(?P<other>{other} )|(?:an?|any|every|each|all|the) )?"
        cells = "cells?" if "one" in self.words else "cells?|ones?"  # "one becomes two"
        subject = (
            rf"{det}(?:cells? (?:with (?:opinion|state|value|colour)|in(?: the)?(?: state)?"
            rf"|(?:that|which) (?:is|are)) (?P<with>{state})"
            rf"|(?P<any>{cells})|(?P<states>(?:{state})(?:(?:, ?|,? (?:or|and) )(?:{state}))*)"
            rf"(?: cells?| ones?)?|(?P<it>it|they))"
        )
        verbs = "|".join(_VERBS)
        action = (
            r"(?:(?:always|immediately|also) )?(?:"
            rf"(?P<verb>{verbs})"
            rf"|(?:stays?|remains?) (?P<stay>{one})(?: cells?)?"
            rf"|(?P<keep>{_KEEP})"
            rf"|(?:(?:burns? (?:out|down) and )?becomes|turns?|gets?|goes|go|starts?|(?P<be>is|are)"
            rf"|will be|switch(?:es)?)(?: (?:opinion|state))? (?P<to>{one})(?: cells?| ones?)?"
            r")"
        )
        having = r"(?:with|having|(?:that|which) (?:has|have)|surrounded by)"
        tail = rf"{_TIME}(?:,? (?:(?P<unless>unless)|{_IF}|with) (?P<c2>.+?))?{_TIME}"
        clause = (
            rf"{_LEAD}(?:(?P<otherwise>otherwise),? )?(?:{subject}(?:,? {having} (?P<c1>.+?),?)? )?"
            rf"{action}{tail}(?P<late> otherwise)?"
        )
        if_first = (
            rf"{_LEAD}(?:if|when|whenever) {subject} (?P<c1>(?:has|have|is|are) .+?),? "
            rf"(?:then )?(?:it|they) {action}{_TIME}"
        )
        return re.compile(clause), re.compile(if_first)

    # --- Reading ----------------------------------------------------------------------------

    def read(self, sentence: Sentence) -> bool:
        """Read a sentence of one or more clauses; False when any part is not understood."""
        if len(sentence.text) > MAX_LENGTH:
            return False
        if moves := self.majority.read(sentence.text) or self.cycle.read(sentence.text):
            self._add_moves(sentence, moves)
            return True
        before = len(self.events), self.subject
        clauses = self._clauses(sentence, 0)
        if clauses is None:
            del self.events[before[0] :]
            self.subject = before[1]
            return False
        self.world.spans += clauses
        return True

    def _add_moves(self, sentence: Sentence, moves: Moves) -> None:
        """One sentence about every state ("... the state of the majority of its neighbours")."""
        start, end = sentence.source(0, len(sentence.text))
        words = self.world.quote(start, end)
        for state, to, when in moves.changes:
            self.events.append(_Event(state, to, when, False, False, words))
        self.world.spans.append(Span(start, end, "rule"))
        if moves.changes:
            self.subject = list(self.names)

    def _clauses(self, sentence: Sentence, start: int) -> list[Span] | None:
        text = sentence.text
        if spans := self._read_clause(sentence, start, len(text)):
            return spans
        for joint in _CLAUSE_JOINT.finditer(text, start):
            before = len(self.events), self.subject
            if spans := self._read_clause(sentence, start, joint.start()):
                if rest := self._clauses(sentence, joint.end()):
                    return spans + rest
                del self.events[before[0] :]
                self.subject = before[1]
        return None

    def _subjects(self, match: re.Match) -> list[str] | None:
        """The states the clause is about; None = "it" with nothing before it."""
        if match["with"]:
            return [self.words[match["with"]]]
        if match["states"]:
            found = re.split(r",? (?:or|and) |, ?", match["states"])
            return list(dict.fromkeys(self.words[w] for w in found))
        if match["any"]:
            return list(self.names)
        return self.subject

    def _read_clause(self, sentence: Sentence, start: int, end: int) -> list[Span] | None:
        text = sentence.text[start:end]
        match = self.clause.fullmatch(text) or self.if_first.fullmatch(text)
        if match is None:
            return None
        groups = match.groupdict()
        other = bool(match["other"] or groups.get("otherwise") or groups.get("late"))
        states = self._subjects(match)
        if states is None:
            return None

        conditions = []
        spans = [Span(*sentence.source(start, end), "rule")]
        for group in ("c1", "c2"):
            if groups.get(group):
                condition = self.conditions.read(groups[group])
                if condition is None:
                    return None
                unless = group == "c2" and groups["unless"]
                conditions.append(negate(condition) if unless else condition)
                a, b = match.span(group)
                spans.append(Span(*sentence.source(start + a, start + b), "condition"))
        if match["be"] and not conditions and not other:
            return None  # "a cell is dead" says nothing about change
        when: Condition = {"all": conditions} if len(conditions) > 1 else "always"
        if len(conditions) == 1:
            when = conditions[0]

        general = bool(match["any"])
        target: str | None = None
        words = self.world.quote(*sentence.source(start, end))
        if match["to"] or match["stay"]:
            target = self.words[re.sub(r"^(?:an?|the) (?=\S)", "", match["to"] or match["stay"])]
            if match["stay"] and general:
                states = [target]
        elif match["verb"]:
            word = next(w for p, w in _VERBS.items() if re.fullmatch(p, match["verb"]))
            target = self.words.get(word)
            if target is None:
                self.world.problem(f'"{words}" needs a cell type called {word}.')
                return spans
            others = [s for s in states if s != target]
            if general and others and match["verb"] in ("live", "lives") and not other:
                self.world.problem(
                    f'"{words}" also brings {" and ".join(others)} cells to life. If only {target} '
                    f'cells should stay {target}, write "survives".',
                    "warning",
                )
        elif general and match["keep"].startswith(("surviv", "live")) and "alive" in self.words:
            states = [self.words["alive"]]
        explicit = not (general and (match["to"] or match["verb"]))
        self.events += [_Event(s, target or s, when, other, explicit, words) for s in states]
        self.subject = states
        return spans

    # --- From events to rules ---------------------------------------------------------------

    def rules(self, complete: bool = True) -> list[tuple[dict, str]]:
        """The ordered rules, each with the words it comes from; the first one that applies to a
        cell decides. Nothing is called missing when some sentence was not read (`complete`)."""
        for notice in (self.majority.notice(), self.cycle.notice()):
            if notice:
                self.world.problem(notice, "info")
        rules: list[tuple[dict, str]] = []
        for event in [e for e in self.events if not e.other]:
            self._add(rules, event, self._stays_before(event))
        for state in self.names:
            of_state = [e for e in self.events if e.state == state]
            others = [e for e in of_state if e.other]
            if len({e.to for e in others}) > 1:
                self.world.problem(f'"{others[0].words}" contradicts "{others[1].words}".')
            stays = [e for e in of_state if not e.other and e.to == state and e.when != "always"]
            if others:
                self._add(rules, others[0], [e.when for e in stays])
            elif (
                complete and any(e.explicit for e in stays) and all(e.to == state for e in of_state)
            ):
                self.world.problem(
                    f'"{stays[0].words}": nothing says what happens to other {state} cells, so '
                    f'they stay {state} too. You can add "otherwise it ...".',
                    "warning",
                )
        return self._merged(rules)

    def _stays_before(self, event: _Event) -> list[Condition]:
        """Conditions under which an earlier clause keeps the cell; warns when clauses disagree."""
        stays = []
        mine = counts_allowed(event.when, self.size)
        for earlier in self.events[: self.events.index(event)]:
            about_same = earlier.state == event.state and not earlier.other
            if not about_same or earlier.to == event.to:
                continue
            if earlier.when == "always":  # "dead cells stay dead" only says what is the default
                if event.to == event.state:
                    self.world.problem(
                        f'"{event.words}" never counts: "{earlier.words}" is said about every '
                        f"{event.state} cell.",
                        "warning",
                    )
                continue
            theirs = counts_allowed(earlier.when, self.size)
            if mine and theirs and mine[0] == theirs[0]:
                both = sorted(mine[1] & theirs[1])
                if not both:
                    continue
                self.world.problem(
                    f'"{earlier.words}" and "{event.words}" disagree about '
                    f"{', '.join(map(str, both))}: the first one counts.",
                    "warning",
                )
            if earlier.to == earlier.state:
                stays.append(earlier.when)
        return stays

    def _add(self, rules: list[tuple[dict, str]], event: _Event, stays: list[Condition]) -> None:
        if event.to == event.state:
            return
        when = event.when
        if stays:
            stay = stays[0] if len(stays) == 1 else {"any": stays}
            when = negate(stay) if when == "always" else {"all": [when, negate(stay)]}
        rule: dict = {"from": event.state, "to": event.to}
        if when != "always":
            rule["when"] = when
        if all(rule != other for other, _ in rules):
            rules.append((rule, event.words))

    def _merged(self, rules: list[tuple[dict, str]]) -> list[tuple[dict, str]]:
        """Neighbouring rules that differ only in their starting state become one."""
        result: list[tuple[dict, str]] = []
        for rule, words in rules:
            last = result[-1][0] if result else None
            if last and last["to"] == rule["to"] and last.get("when") == rule.get("when"):
                states = [last["from"]] if isinstance(last["from"], str) else last["from"]
                if rule["from"] not in states:
                    last["from"] = [*states, rule["from"]]
                continue
            result.append((dict(rule), words))
        return result


def read_rules(world: World) -> tuple[list[tuple[dict, str]], list[Sentence]]:
    """The rules in the sentences `world` left over, each with the user's words for it, and the
    sentences nothing could read."""
    if not world.state_names:
        return [], world.rest
    reader = RuleReader(world)
    unread = [sentence for sentence in world.rest if not reader.read(sentence)]
    return reader.rules(complete=not unread), unread
