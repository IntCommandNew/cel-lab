"""Reads the transition rules: "a dead cell becomes alive if it has exactly 3 alive neighbours".

Every clause says what happens to cells of some states, under some condition: they change, or they
stay. "Otherwise it dies" and "all other live cells die" are about the cells no other clause of
that state speaks of, so they are worked out last. No rule is ever added that was not said: a cell
nothing is said about keeps its state.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from cellab.model import Not, Rule, describe_rule
from cellab.model.definition import condition_from_dict
from cellab.nlp.assemble import as_declared
from cellab.nlp.chances import Chance, take_chance
from cellab.nlp.combine import RulesTold, Said
from cellab.nlp.conditions import (
    NEIGHBOUR_TOTAL,
    Condition,
    ConditionReader,
    counts_allowed,
    negate,
    read_quantity,
)
from cellab.nlp.every_state import CycleSentence, MajoritySentence, Moves
from cellab.nlp.families import known_definition
from cellab.nlp.normalize import Sentence
from cellab.nlp.result import PROBLEM, Span
from cellab.nlp.words import NUMBER, read_number, state_words
from cellab.nlp.world import World, neighbourhood_of

# Verbs that name the new state themselves -> a word for that state.
_VERBS = {
    r"dies?|is killed|are killed": "dead",
    r"(?:is|are) (?:also )?born|comes? (?:to life|alive)|lives?": "alive",
    r"(?:catch(?:es)?|goes up in) fire|ignites?|burns?|starts? to burn": "fire",
    r"recovers?": "recovered",
    r"crystalli[sz]es?": "crystal",
    r"freezes?": "frozen",
    r"fires?": "firing",
    r"wakes? up|awakens?": "awake",
    r"falls? asleep": "asleep",
}
_BIRTH = re.compile(r"(?:is|are) (?:also )?born|comes? (?:to life|alive)")
_KEEP = (
    r"(?:survives?|lives? on|(?:does|do) not change|never changes?|(?:stays?|remains?)"
    r"(?: (?:the same|unchanged|as (?:it is|they are)))?|(?:is|are) unchanged"
    r"|keeps? (?:its|their)(?: (?:own|current))? state)"
)
_TIME = (
    r"(?:,? (?:(?:in|at|on|to|after) )+(?:the |one )(?:next )?(?:generation|step|turn|tick)"
    r"|,? (?:per|(?:(?:in|at) )?(?:each|every)) (?:generation|step|turn|tick))?"
)
_IF = r"(?:only )?(?:if|when|whenever|as long as|provided(?: that)?)"
_ONLY = re.compile(r"\bonly (?:if|when|whenever|as long as|provided)\b")
_THEN = r"(?:then|later(?: on)?|afterwards?|after (?:that|this)|eventually)"
_LEAD = (
    r"(?:(?:(?:the )?rules?(?: are)?|births?|survival|deaths?) ?: ?)?"
    rf"(?:(?:similarly|also|finally|{_THEN}|and|but"
    r"|(?:(?:in|at) )?(?:each|every) (?:generation|step|turn|tick)),? )*"
)
# A longer sentence is not a rule, and matching one could take minutes.
MAX_LENGTH = 500  # characters
_CLAUSE_JOINT = re.compile(
    r",? (?:and|but|while|whereas) |,? (?=otherwise\b)"
    r"|,? or (?=(?:an? |the )?[\w-]+(?: cells?)? with )"  # "... or c with probability 0.3"
    r"|, (?=(?:an? |the )?[\w-]+(?: cells?)? becomes )"  # "a -> b, b -> c"
    rf"|,? (?={_THEN} )"
    r"|, (?=(?:all others|the others|everything else|all other cells) )"
)
# "It becomes fire and then ...", "then it ...", "it then ...": about what the cell has become.
_AFTER = re.compile(
    rf"(?:(?:and|but|also|finally),? )*{_THEN}\b"
    rf"|(?:(?:and|but),? )*(?:it|they|the cells?) {_THEN}\b"
)
_THE_CELL = re.compile(rf"(?:(?:and|but|{_THEN}),? )*the cells?\b")
# Why something happens, for people: skipped, because the rule itself is already said.
_WHY = (
    r"(?:loneliness|isolation|under-?population|over-?population|over-?crowding|crowding"
    r"|starvation|reproduction|exposure|suffocation)"
)
_COMMENT = re.compile(
    rf",? (?:as if|as though) (?:by|of|from|through|due to) {_WHY}\b"
    rf"|,? (?:by|of|from|through|due to|because of) {_WHY}\b| ?\({_WHY}\)"
)


# "Live cells never die", "a dead cell does not become alive if ..."; then a verb or a cell type.
_NOT = r" (?:(?:will |can )?never|(?:does|do|will|can) not) "
_NOT_VERBS = {
    r"dies?|be killed": "dead",
    r"be born|comes? (?:to life|alive)": "alive",
    r"(?:catch(?:es)?|goes? up in) fire|ignites?|burns?": "fire",
    r"recovers?": "recovered",
    r"freezes?": "frozen",
}
_TOO = re.compile(r",? (?:too|as well)(?=$|,| (?:if|when|whenever|with)\b)")  # "it dies too"


@dataclass(frozen=True)
class _Event:
    """What happens to cells in `state`: they become `to` (`to == state`: they stay)."""

    state: str
    to: str
    when: Condition
    other: bool  # "otherwise", "all other ...": only when no other event of the state applies
    explicit: bool  # the clause names this state, or says that it stays
    words: str  # the user's
    chance: float | None = None  # None = certain
    place: tuple[int, int] = (0, 0)  # of the words, in the original text
    # "a cell is born if ...", for a cell that lives already: only says that it is not one of the
    # cells of an "otherwise it dies", and nothing next to a clause about living cells
    alive_already: bool = False
    only: bool = False  # "only if ...": never otherwise


class RuleReader:
    def __init__(self, world: World) -> None:
        self.world = world
        self.names = world.state_names
        self.words = state_words(self.names)
        self.size = self._neighbours()
        self.conditions = ConditionReader(self.words, self.names, self.size)
        self.events: list[_Event] = []
        self.drawn: list[_Event] = []  # by the clause before, if it had a chance (same sentence)
        self.subject: list[str] | None = None  # what "it" is
        self.became: list[str] = []  # what the clause before made of its cells
        self.counted: str | list[str] | None = None  # by the condition before (same sentence)
        self.whole = False  # one sentence was the rule of every state
        self.known_from = self._known_from()
        self.clause, self.if_first = self._patterns()
        self.majority = MajoritySentence(self.names, self.size)
        self.cycle = CycleSentence(self.words, self.names, self.conditions)

    def _known_from(self) -> set[str]:
        """The states a known automaton, if one is named, has rules for."""
        world = self.world
        if not world.known:
            return set()
        definition = known_definition(world.known)
        names = [s["name"] for s in definition["states"]]
        if set(names) != set(world.state_names) and (declared := as_declared(world, names)):
            definition = known_definition(world.known, declared[0])
        return {rule["from"] for rule in definition["rules"] if isinstance(rule.get("from"), str)}

    def _neighbours(self) -> int:
        """Cells in the neighbourhood; "any of its four neighbours" tells it too."""
        for sentence in self.world.rest:
            for match in NEIGHBOUR_TOTAL.finditer(sentence.text):
                start, end = sentence.source(*match.span())
                facts = neighbourhood_of(read_number(match["total"]))
                if match["four"] and read_number(match["total"]) != 4:
                    facts = "There are 4 orthogonal neighbours"
                if isinstance(facts, str):
                    self.world.problem(f'"{self.world.quote(start, end)}": {facts}.')
                else:
                    self.world.tell(facts, start, end)
        return self.world.neighbourhood_shape().size

    def _patterns(self) -> tuple[re.Pattern, re.Pattern]:
        state = "|".join(re.escape(w) for w in sorted(self.words, key=len, reverse=True))
        one = rf"(?:(?:an?|the) )?(?:{state})"
        other = r"(?:all |any |every |the )?(?:other|remaining)"
        # "A cells become B": with a cell type called "a" that is no article
        an = r"an?(?! (?:cells|ones)\b)" if {"a", "an"} & self.words.keys() else "an?"
        det = rf"(?:(?P<other>{other} )|(?:{an}|any|every|each|all|the) )?"
        cells = "cells?" if "one" in self.words else "cells?|ones?"  # "one becomes two"
        subject = (
            rf"{det}(?:cells? (?:with (?:opinion|state|value|colour)|in(?: the)?(?: state)?"
            rf"|(?:that|which) (?:is|are)) (?P<with>{state})"
            rf"|(?P<any>{cells})|(?P<states>(?:{state})(?:(?:, ?|,? (?:or|and) )(?:{state}))*)"
            rf"(?: cells?| ones?)?|(?P<it>it|they)"
            r"|(?P<rest>everything else|anything else|all others|the others))"
        )
        verbs = "|".join(_VERBS)
        action = (
            rf"(?:(?:always|immediately|also|{_THEN}) )?(?:"
            rf"(?P<verb>{verbs})"
            rf"|(?:stays?|remains?) (?P<stay>{one})(?: cells?)?(?: forever)?"
            rf"|(?P<keep>{_KEEP}(?: forever)?)"
            rf"|(?:(?:burns? (?:out|down) and )?becomes|turns?|gets?|goes|go|starts?|(?P<be>is|are)"
            rf"|grows?(?: into)?|will be|switch(?:es)?)(?: (?:opinion|state))?"
            rf" (?P<to>{one})(?: cells?| ones?)?"
            r")"
        )
        having = r"(?:with|having|(?:that|which) (?:has|have)|surrounded by)"
        tail = rf"{_TIME}(?:,? (?:(?P<unless>unless)|{_IF}|with) (?P<c2>.+?))?{_TIME}"
        clause = (
            rf"{_LEAD}(?:(?P<otherwise>otherwise),? )?(?:{subject}(?:,? {having} (?P<c1>.+?),?"
            r"| (?P<c3>(?:next|adjacent) to .+?|touching .+?),?)? )?"
            rf"{action}{tail}(?P<late> otherwise)?"
        )
        # "if a cell is dead and has 3 alive neighbours, ..."
        subject = subject.replace(
            "(?:that|which) (?:is|are)", "(?:(?:that|which) )?(?:is|are)(?: an?)?"
        )
        if_first = (
            rf"{_LEAD}(?:if|when|whenever) {subject}(?:,?(?: and)? "
            r"(?P<c1>(?:has|have|is|are|(?:does|do) not) .+?)"
            r"|(?P<alone>)),? "
            rf"(?:then )?(?:it|they) {action}{_TIME}"
        )
        self.short = re.compile(
            rf"(?:(?P<otherwise>otherwise),? )?(?:to |into )?(?:(?:an?|the) )?(?P<short>{state})"
            r"(?: cells?)?"
        )
        self.then_short = re.compile(
            rf"(?:and )?{_THEN},? (?:(?:to|into|back to) )?(?:(?:an?|the) )?(?P<state>{state})"
            r"(?: cells?)?(?: again)?"
        )
        self.grows = re.compile(
            rf"(?:(?:an?|new) )?(?P<new>{state})(?: cells?)?"
            r" (?:grows?(?: back)?|appears?|sprouts?) (?:on|in|at)"
            rf" (?:(?:an?|the) )?(?P<old>{state})(?: cells?)?"
        )
        self.about_it = re.compile(rf"{_LEAD}(?:{_IF} )?(?:it|they)\b")
        self.never = re.compile(
            rf"(?P<who>{_LEAD}{det}(?:(?P<state>{state})(?: cells?)?|(?P<it>it|they))"
            rf"(?:,? {having} .+?,?)?){_NOT}"
            rf"(?:(?P<verb>{'|'.join(_NOT_VERBS)})"
            rf"|(?:becomes|turns?|gets?|changes?(?: to)?) (?:(?:an?|the) )?(?P<to>{state})"
            r"(?: cells?)?)\b"
        )
        self.or_else = re.compile(rf"otherwise,? (?:(?:an?|the) )?(?P<else>{state})(?: cells?)?")
        return re.compile(clause), re.compile(if_first)

    # --- Reading ----------------------------------------------------------------------------

    def read(self, sentence: Sentence) -> bool:
        """Read a sentence of one or more clauses; False when any part is not understood."""
        if len(sentence.text) > MAX_LENGTH:
            return False
        for comment in reversed(list(_COMMENT.finditer(sentence.text))):
            sentence = sentence.spliced(*comment.span(), "")
        if not sentence.text.strip():
            return True  # "(Overcrowding)": only a reason
        self.drawn = []
        if not self.about_it.match(sentence.text):  # else "it dies with 4" counts the same cells
            self.counted = None
        for text, chance in ((sentence, None), take_chance(sentence) or (None, None)):
            if text and (moves := self.majority.read(text.text) or self.cycle.read(text.text)):
                self._add_moves(sentence, moves, chance)
                return True
        before = len(self.events), self.subject, self.became
        clauses = self._clauses(sentence, 0)
        if clauses is None:
            del self.events[before[0] :]
            self.subject, self.became = before[1:]
            return False
        self.world.spans += clauses
        return True

    def _value(self, chance: Chance | None) -> float | None:
        """The chance as stored; a problem when it is none."""
        if chance is None:
            return None
        if not 0 < chance.value <= 1:
            words = self.world.quote(*chance.place)
            self.world.problem(f'"{words}": a chance is more than 0% and at most 100%.')
            self.world.spans.append(Span(*chance.place, PROBLEM))
            return None
        return None if chance.value == 1 else chance.value

    def _add_moves(self, sentence: Sentence, moves: Moves, chance: Chance | None) -> None:
        """One sentence about every state ("... the state of the majority of its neighbours")."""
        start, end = sentence.source(0, len(sentence.text))
        words = self.world.quote(start, end)
        value = self._value(chance)
        for state, to, when in moves.changes:
            self.events.append(_Event(state, to, when, False, False, words, value, (start, end)))
        self.world.spans.append(Span(start, end, "rule"))
        if chance:
            self.world.spans.append(Span(*chance.place, "chance"))
        if moves.changes:
            self.subject, self.whole, self.became = list(self.names), True, []

    def _clauses(self, sentence: Sentence, start: int) -> list[Span] | None:
        text = sentence.text
        if spans := self._read_clause(sentence, start, len(text)):
            return spans
        drawn = self.drawn
        for joint in _CLAUSE_JOINT.finditer(text, start):
            before = len(self.events), self.subject, self.counted, self.became
            self.drawn = drawn
            if spans := self._read_clause(sentence, start, joint.start()):
                if rest := self._clauses(sentence, joint.end()):
                    return spans + rest
                del self.events[before[0] :]
                self.subject, self.counted, self.became = before[1:]
        return None

    def _stays(self, never: re.Match) -> str | None:
        """The state of cells that "never die": with two cell types, not changing into the other
        one is staying. With more, what they do instead was not said."""
        it = self.subject[0] if self.subject and len(self.subject) == 1 else None
        state = self.words[never["state"]] if never["state"] else it
        if word := never["to"]:
            target = self.words[word]
        else:
            verb = next(w for p, w in _NOT_VERBS.items() if re.fullmatch(p, never["verb"]))
            target = self.words.get(verb)
        others = [name for name in self.names if name != state]
        return state if state and others == [target] else None

    def _subjects(self, match: re.Match) -> list[str] | None:
        """The states the clause is about; None = "it" with nothing before it."""
        if match["with"]:
            return [self.words[match["with"]]]
        if match["states"]:
            found = re.split(r",? (?:or|and) |, ?", match["states"])
            return list(dict.fromkeys(self.words[w] for w in found))
        if match["any"] or match["rest"]:
            return list(self.names)
        return self.subject

    def _then(self, match: re.Match, text: str, first: bool, chance: bool) -> list[str] | None:
        """The states of "it" in "becomes fire and then becomes empty": what the clause before
        made of the cells, not what they were. Without "then", only for a bare "and becomes
        empty", which would contradict the clause before. Empty: it says the same change again.
        None: "it" is what it was."""
        groups = match.groupdict()
        if not self.became or groups.get("otherwise") or groups.get("late") or match["other"]:
            return None
        if match["any"] and not _THE_CELL.match(text):
            return None
        after = _AFTER.match(text)
        bare = not first and not chance and not any(groups.get(g) for g in ("c1", "c2", "c3"))
        target = self._target(match)
        again = not first or (match["it"] and match["verb"] not in ("live", "lives"))
        if not after and again and not match["any"] and self.subject == [target]:
            # "a dead cell with 3 ... is born and dies with 4": dead cells can not die. The same
            # for a sentence of its own, "It dies with 4".
            return None if match["stay"] else self.became
        if not after and (not bare or match["any"]):
            return None
        if self.became == [target] and not match["stay"]:
            return [] if bare else None
        return self.became

    def _target(self, match: re.Match) -> str | None:
        """The state the clause names, if any."""
        if word := match["to"] or match["stay"]:
            return self.words[re.sub(r"^(?:an?|the) (?=\S)", "", word)]
        if match["verb"]:
            return self.words.get(
                next(w for p, w in _VERBS.items() if re.fullmatch(p, match["verb"]))
            )
        return None

    def _read_clause(self, sentence: Sentence, start: int, end: int) -> list[Span] | None:
        whole = sentence.source(start, end)
        clause = Sentence(
            sentence.text[start:end], sentence.starts[start:end], sentence.ends[start:end]
        )
        clause, chance = take_chance(clause) or (clause, None)
        text = clause.text
        if too := _TOO.search(text):
            clause = clause.spliced(*too.span(), "")
            text = clause.text
        never = None if chance or " unless " in text else self.never.match(text)
        if never and (stays := self._stays(never)):
            clause = clause.spliced(never.end("who"), never.end(), f" stays {stays}")
            text = clause.text
        drawn, self.drawn = self.drawn, []
        if drawn and (short := self.short.fullmatch(text)):
            return self._read_short(short, chance, drawn, whole)
        if grows := self.grows.match(text):  # "trees grow on empty cells"
            clause = clause.spliced(*grows.span(), f"{grows['old']} becomes {grows['new']}")
            text = clause.text
        elif (last := self.or_else.fullmatch(text)) and chance is None:
            # In a sentence of its own it is about every cell no rule speaks of.
            who = "it" if start else "all other cells"
            clause = clause.spliced(0, len(text), f"otherwise {who} becomes {last['else']}")
            text = clause.text
        elif self.became and (next_one := self.then_short.fullmatch(text)):  # ", then empty"
            clause = clause.spliced(0, len(text), f"then it becomes {next_one['state']}")
            text = clause.text
        match = self.clause.fullmatch(text) or self.if_first.fullmatch(text)
        if match is None:
            return None
        groups = match.groupdict()
        if groups.get("alone") is not None and not match["with"]:
            return None  # "if a tree, it becomes fire"
        everything_else = bool(match["rest"])
        other = everything_else or bool(
            match["other"] or groups.get("otherwise") or groups.get("late")
        )
        states = self._subjects(match)
        if states is None:
            return None

        # "and survives with 2 or 3", "and is born with 3" after a clause about other cells
        implied = not (match["with"] or match["states"] or match["any"] or match["rest"])
        later = None
        if implied or match["any"]:
            later = self._then(match, text, first=start == 0, chance=chance is not None)
        if later == []:
            return [Span(*whole, "rule")]
        all_states = set(self.names)
        birth = bool(match["verb"] and _BIRTH.fullmatch(match["verb"]))
        alive = self.words.get("alive")
        lives = bool(groups["keep"] and groups["keep"].startswith(("surviv", "live")))
        if later:
            states = later
        elif implied and birth and states == [alive]:
            states = list(self.names)
        elif implied and lives and alive and (self.became == [alive] or set(states) == all_states):
            states = [alive]

        conditions, reused = [], []
        counted = self.counted
        spans = [Span(*whole, "rule")]
        if chance:
            spans.append(Span(*chance.place, "chance"))
        for group in ("c1", "c3", "c2"):
            if groups.get(group):
                condition = self.conditions.read(groups[group])
                if condition is None and counted and re.search(NUMBER, groups[group]):
                    number = re.sub(r"^(?:(?:it|they) )?(?:has|have) ", "", groups[group])
                    bare = read_quantity(number)  # the same neighbours as before
                    condition = bare and {"count": counted, **bare}
                    if condition and start == 0:  # from the sentence before
                        named = " or ".join([counted] if isinstance(counted, str) else counted)
                        reused.append(f'"{number}" is read as {number} {named} neighbours.')
                if condition is None:
                    return None
                counted = condition.get("count")
                unless = group == "c2" and groups["unless"]
                conditions.append(negate(condition) if unless else condition)
                a, b = match.span(group)
                spans.append(Span(*clause.source(a, b), "condition"))
        if match["be"] and not conditions and not other and not chance:
            return None  # "a cell is dead" says nothing about change
        when: Condition = {"all": conditions} if len(conditions) > 1 else "always"
        if len(conditions) == 1:
            when = conditions[0]

        for notice in reused:
            self.world.problem(notice, "info")
        general = not later and (bool(match["any"]) or everything_else or (implied and birth))
        born = False
        target: str | None = None
        words = self.world.quote(*whole)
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
            born = general and bool(others) and birth
            if general and others and match["verb"] in ("live", "lives") and not other:
                self.world.problem(
                    f'"{words}" also brings {" and ".join(others)} cells to life. If only {target} '
                    f'cells should stay {target}, write "survives".',
                    "warning",
                )
        elif general and match["keep"].startswith(("surviv", "live")) and "alive" in self.words:
            states = [self.words["alive"]]
        if later and start == 0 and not _AFTER.match(text) and self.subject == [target]:
            self.world.problem(
                f'"{words}" is read as being about {" and ".join(later)} cells: {target} cells '
                f"are {target} already.",
                "info",
            )
        everyone = general or (implied and set(states) == all_states)  # "a cell ... It dies if"
        explicit = not (everyone and (match["to"] or match["verb"]))
        value = self._value(chance)
        new = [
            _Event(
                *(s, target or s, when, other, explicit, words, value, whole),
                alive_already=born and s == target,
                only=bool(_ONLY.search(text)),
            )
            for s in states
        ]
        self.events += new
        self.subject, self.counted = states, counted
        self.became = list(dict.fromkeys(e.to for e in new if e.to != e.state))
        if chance:
            self.drawn = new
        return spans

    def _read_short(
        self, match: re.Match, chance: Chance | None, drawn: list[_Event], whole: tuple[int, int]
    ) -> list[Span] | None:
        """Read "and c with probability 0.3" or "otherwise c": the clause before says the rest."""
        if (chance is None) == (match["otherwise"] is None) or any(e.other for e in drawn):
            return None
        to = self.words[match["short"]]
        words = self.world.quote(*whole)
        new = [
            _Event(
                e.state,
                to,
                "always" if match["otherwise"] else e.when,
                bool(match["otherwise"]),
                True,
                words,
                self._value(chance),
                whole,
            )
            for e in drawn
        ]
        self.events += new
        self.became = list(dict.fromkeys([*self.became, *(e.to for e in new if e.to != e.state)]))
        self.drawn = new if chance else []
        spans = [Span(*whole, "rule")]
        return spans + ([Span(*chance.place, "chance")] if chance else [])

    # --- From events to rules ---------------------------------------------------------------

    def told(self) -> RulesTold:
        """What the sentences say, for a known automaton; after `rules`."""
        said = [
            Said(e.state, e.to, e.when, e.chance, e.explicit, e.words)
            for e in self.events
            if not e.other and not e.alive_already
        ]
        said += [
            Said(e.state, e.to, "always", e.chance, False, e.words) for e in self.events if e.other
        ]
        only = {(e.state, e.to) for e in self.events if e.only and e.to != e.state}
        return RulesTold(said, self.complete, only, self.whole, self.size)

    def rules(self, complete: bool = True) -> list[tuple[dict, str]]:
        """The ordered rules, each with the words it comes from; the first one that applies to a
        cell decides. Nothing is called missing when some sentence was not read (`complete`)."""
        for notice in (self.majority.notice(), self.cycle.notice()):
            if notice:
                self.world.problem(notice, "info")
        rules: list[tuple[dict, str]] = []
        self.complete = {e.state for e in self.events if e.other}
        self.events = settle(self.events, self.world.problem, self.world.text)
        for event in [e for e in self.events if not e.other]:
            self._add(rules, event, self._stays_before(event))
        for state in self.names:
            of_state = [e for e in self.events if e.state == state]
            others = [e for e in of_state if e.other]
            if len({e.to for e in others}) > 1:
                self.world.problem(f'"{others[0].words}" contradicts "{others[1].words}".')
            stays = [e for e in of_state if not e.other and e.to == state and e.when != "always"]
            stays = [e for e in stays if not e.alive_already] or stays
            if any(not e.other and e.to == state and e.when == "always" for e in of_state):
                continue  # "fire stays fire": it is not one of the other cells
            if others:
                self._add(rules, others[0], [e.when for e in stays])
            elif (
                complete
                and state not in self.known_from
                and any(e.explicit for e in stays)
                and all(e.to == state for e in of_state)
            ):
                self.world.problem(
                    f'"{stays[0].words}": nothing says what happens to other {state} cells, so '
                    f'they stay {state} too. You can add "otherwise it ...".',
                    "warning",
                    offers=self._add_otherwise(state, stays),
                )
        return self._merged(rules)

    def _add_otherwise(self, state: str, stays: list[_Event]) -> list:
        """What else the other cells could do, when there is only one thing."""
        others = [name for name in self.names if name != state]
        if state == "alive" and "dead" in others:
            words = "otherwise it dies"
        elif len(others) == 1:
            words = f"otherwise it becomes {others[0]}"
        else:
            return []
        end = max(e.place[1] for e in stays)
        if any(e.place == s.place and e.state != state for e in self.events for s in stays):
            # "it" would be every cell type the clause is about
            words = f"All other {state} cells become {others[0] if len(others) == 1 else 'dead'}"
            return [(f'Add "{words}."', [(end, end, f". {words}")])]
        return [(f'Add "{words}"', [(end, end, f", {words}")])]

    def _stays_before(self, event: _Event) -> list[Condition]:
        """Conditions under which an earlier clause keeps the cell; warns when clauses disagree."""
        stays = []
        if event.alive_already:
            return stays
        mine = counts_allowed(event.when, self.size)
        for earlier in self.events[: self.events.index(event)]:
            about_same = earlier.state == event.state and not earlier.other
            if earlier.alive_already:
                continue
            if not about_same or earlier.to == event.to or earlier.chance:
                continue  # where a draw fails, the later rules decide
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
        if event.chance is not None:
            rule["probability"] = float(f"{event.chance:.6g}")
        if all(rule != other for other, _ in rules):
            rules.append((rule, event.words))

    def _merged(self, rules: list[tuple[dict, str]]) -> list[tuple[dict, str]]:
        """Neighbouring rules that differ only in their starting state become one."""
        result: list[tuple[dict, str]] = []
        for rule, words in rules:
            last = result[-1][0] if result else None
            if last and all(last.get(k) == rule.get(k) for k in ("to", "when", "probability")):
                states = [last["from"]] if isinstance(last["from"], str) else last["from"]
                if rule["from"] not in states:
                    last["from"] = [*states, rule["from"]]
                continue
            result.append((dict(rule), words))
        return result


def _which_otherwise(event: _Event, events: list[_Event], text: str) -> list:
    """Both readings of "otherwise" after a condition with a chance, as sentences of their own."""
    same = [e for e in events if e.place == event.place and e.to != e.state]
    states = list(dict.fromkeys(e.state for e in same))
    drawn = [e for e in events if e.state in states and e.chance and not e.other]
    conditions = {repr(e.when): e.when for e in drawn if e.when != "always"}
    if not states or event.chance or len(conditions) != 1:
        return []
    when = condition_from_dict(next(iter(conditions.values())))
    start, end = event.place
    if any(e.to == e.state for e in drawn):
        return _which_death(event, drawn, when, tuple(states), text)
    before = text[:start].rstrip(" \t,")
    before = re.sub(r"[ ,]+(?:and|but)$", "", before)
    joint = "" if not before or before[-1] in ".;!?\n" else ". "
    return [
        (
            label,
            [
                (
                    len(before) if joint else start,
                    end,
                    joint + describe_rule(Rule(event.to, tuple(states), cond)).rstrip("."),
                )
            ],
        )
        for label, cond in (
            ("When the condition does not hold", Not(when)),
            ("When the draw fails", when),
        )
    ]


def _which_death(
    event: _Event, drawn: list[_Event], when: Condition, states: tuple[str, ...], text: str
) -> list:
    """The same for "survives with a chance if ..., otherwise it dies". What the cells do that are
    drawn not to stay has to be said, so the sentences take the place of both clauses."""
    first, end = drawn[0], event.place[1]
    alike = all((e.place, e.chance, e.to) == (first.place, first.chance, e.state) for e in drawn)
    between = text[first.place[1] : event.place[0]]
    if not alike or re.sub(r"\b(?:and|but)\b", "", between).strip(" \t\n,.;"):
        return []
    fails = describe_rule(Rule(event.to, states, when, float(f"{1 - first.chance:.6g}")))
    never = describe_rule(Rule(event.to, states, Not(when)))
    return [
        ("Only when the draw fails", [(first.place[0], end, fails.rstrip("."))]),
        (
            "Also when the condition does not hold",
            [(first.place[0], end, f"{fails} {never}".rstrip("."))],
        ),
    ]


def settle(events: list[_Event], problem, text: str) -> list[_Event]:
    """Chances as the engine needs them. It tries the rules in order, so a second outcome only
    sees the cells the first one left: "b with 30% and c with 30%" is 0.3, then 0.3 / 0.7. And
    "stays with 80%, otherwise recovers" is recovering with 20%."""
    result: list[_Event] = []
    used: dict[tuple[str, str], list[_Event]] = {}  # (state, condition) -> outcomes so far
    for event in events:
        of_state = [e for e in events if e.state == event.state and e is not event]
        drawn = [e for e in of_state if e.chance and not e.other]
        if event.other and any(e.when != "always" for e in drawn):
            first = next(e for e in drawn if e.when != "always")
            problem(
                f'"{event.words}" after "{first.words}": is that when the condition does not hold, '
                "or when the draw fails? Write a sentence with its own condition instead.",
                offers=_which_otherwise(event, events, text),
            )
            continue
        stay = next((e for e in drawn if e.to == e.state and e.explicit), None)
        if event.other and stay:
            if len(drawn) > 1 or event.chance:
                problem(f'"{stay.words}" can not be combined with the other chances.')
            else:
                result.append(replace(event, chance=1 - stay.chance, other=False))
            continue
        if event.chance is None or event.other:
            result.append(event)
            continue
        if event.to == event.state:
            if event.explicit and (event.when != "always" or not any(e.other for e in of_state)):
                problem(
                    f'"{event.words}": say what happens to the other {event.state} cells, for '
                    f'example "{event.state} cells become ... with probability '
                    f'{1 - event.chance:.3g}".'
                )
            continue
        before = used.setdefault((event.state, repr(event.when)), [])
        same = next((e for e in before if e.to == event.to), None)
        if same:
            if same.chance != event.chance:
                problem(f'"{event.words}" contradicts "{same.words}".')
            continue
        taken = sum(e.chance for e in before)
        before.append(event)
        left = 1 - taken
        if event.chance > left + 1e-9:
            problem(
                f'"{event.words}": the chances of {event.state} cells add up to '
                f"{(taken + event.chance) * 100:.3g}%, more than 100%."
            )
            continue
        if not taken:
            result.append(event)
            continue
        share = event.chance / left
        if share > 1 - 1e-9:  # all that are left
            result.append(replace(event, chance=None))
            continue
        problem(
            f"Rules are tried in order: becoming {event.to} has probability {share:.3g} for the "
            f"{event.state} cells left over, which is {event.chance * 100:.3g}% of all.",
            "info",
        )
        result.append(replace(event, chance=share))
    return result


def read_rules(world: World) -> tuple[list[tuple[dict, str]], list[Sentence]]:
    """The rules in the sentences `world` left over, each with the user's words for it, and the
    sentences nothing could read."""
    if not world.state_names:
        return [], world.rest
    reader = RuleReader(world)
    unread = [sentence for sentence in world.rest if not reader.read(sentence)]
    rules = reader.rules(complete=not unread)
    world.told = reader.told()
    return rules, unread
