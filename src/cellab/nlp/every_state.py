"""Sentences that are one rule for every state: "each cell takes the state of the majority of its
neighbours", "each cell advances to the next state when at least 2 neighbours have it"."""

from __future__ import annotations

import re
from dataclasses import dataclass

from cellab.nlp.conditions import NEIGHBOURS, Condition, ConditionReader
from cellab.nlp.words import NUMBER, read_number

N = NUMBER
_CELL = r"(?:(?:then|and|so),? )?(?:(?:an?|each|every|any|the|all) )?(?:cells?|one)"
_STATE = r"(?:state|opinion|colour|value|type)"
_WHEN = r"(?:in|at|on) (?:the next|each|every) (?:generation|step|turn)"
_ITS = rf"(?:its|the|their)(?: {N})? {NEIGHBOURS}"


@dataclass(frozen=True)
class Moves:
    changes: list[tuple[str, str, Condition]]  # (state, new state, condition)


class MajoritySentence:
    """The majority is more than half of the neighbours; without one a cell keeps its state."""

    def __init__(self, names: list[str], size: int) -> None:
        self.names, self.size = names, size
        self.used = self.tie_said = False
        most = r"(?:the )?(?:majority|most)"
        if len(names) == 2:  # with two states the most common one has the majority, or it is a tie
            most = r"(?:the )?(?:majority|most(?: (?:common|frequent|popular))?)"
        verb = r"(?:always )?(?:takes?(?: on)?|adopts?|becomes|gets?|copies|copy|follows?|joins?)"
        self.rule = re.compile(
            rf"(?:{_WHEN},? )?{_CELL} {verb} (?:"
            rf"the {_STATE} (?:(?:held|shared|chosen) by |of |that |which )?{most} of {_ITS}"
            rf"(?: (?:have|has|hold|holds|share|are in|is in))?"
            rf"|{most}(?: {_STATE})?"
            rf"(?: (?:of|among|in|around) {_ITS}| (?:in|of) its neighbourhood| around it)?"
            rf")(?: {_WHEN})?"
            rf"|(?:the )?majority (?:rule|vote|voting)(?: (?:of|among) {_ITS})?"
        )
        keep = (
            r"(?:(?:keeps?|retains?) (?:its|their|the)(?: (?:own|current|old))*"
            rf"(?: {_STATE})?(?<!its)(?<!their)(?<!the)"
            r"|(?:stays?|remains?)(?: (?:the same|unchanged|as (?:it is|they are)))?"
            r"|(?:does|do) not change|(?:is|are) unchanged)"
        )
        self.tie = re.compile(
            r"(?:(?:and|but),? )?(?:(?:in case of|in|on|with|for|if there is|when there is) "
            rf"(?:an? )?(?:(?P<a>{N}) ?(?:to|-) ?(?P<b>{N}) )?ties?,? (?:it|they|{_CELL}) {keep}"
            rf"|(?:it|they|{_CELL}) {keep} (?:in case of|in|on|with|if there is) (?:an? )?ties?"
            r"|ties (?:change nothing|keep the(?: current)? state))"
        )

    def _is_tie(self, text: str) -> bool:
        match = self.tie.fullmatch(text)
        if match is None:
            return False
        if match["a"] and not read_number(match["a"]) == read_number(match["b"]) == self.size / 2:
            return False
        self.tie_said = True
        return True

    def read(self, text: str) -> Moves | None:
        """The changes; none for a sentence that only says what happens on a tie."""
        if self.used and self._is_tie(text):
            return Moves([])
        if self.rule.fullmatch(text) is None:
            joints = re.finditer(r",? (?=and |but )|, ", text)
            parts = ((text[: j.start()], text[j.end() :]) for j in joints)
            if not any(self.rule.fullmatch(a) and self._is_tie(b) for a, b in parts):
                return None
        self.used = True
        need = self.size // 2 + 1
        return Moves(
            [
                (state, to, {"count": to, "ge": need})
                for to in self.names
                for state in self.names
                if state != to
            ]
        )

    def notice(self) -> str | None:
        if not self.used or self.tie_said:
            return None
        return (
            f"A majority is at least {self.size // 2 + 1} of the {self.size} neighbours: without "
            "one, a cell keeps its state."
        )


class CycleSentence:
    """The next state is the one after it in the list; the last one is followed by the first."""

    def __init__(self, words: dict[str, str], names: list[str], conditions: ConditionReader):
        self.words, self.names, self.conditions = words, names, conditions
        self.assumed = False  # the order is the one the states were declared in
        state = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        self.joint = re.compile(r",? (?:and |then )?(?:back to )?| becomes ")
        joint = self.joint.pattern
        verb = r"(?:advances?|moves?(?: on)?|goes|go(?: on)?|steps?|progress(?:es)?|becomes)"
        self.rule = re.compile(
            rf"(?:{_WHEN},? )?{_CELL} {verb}(?: to)? (?:the|its) next {_STATE}"
            r"(?: (?:in|of) (?:the |its )?(?:cycle|order|list|sequence)"
            rf"(?::? (?P<cycle>(?:{state})(?:(?:{joint})(?:{state}))+))?)?"
            rf"(?: {_WHEN})?(?:,? (?:only )?(?:if|when|whenever|as soon as|once) (?P<when>.+))?"
        )
        self.when = re.compile(
            r"(?P<count>.+? neighbours?)(?: that)?(?: already)?(?: (?:have|has|hold|holds|are|is))?"
            r"(?: already)?(?: in)? "
            rf"(?:(?:that|the|this)(?: same)?(?: next)? (?:{_STATE}|one)|it)(?: already)?"
        )

    def _order(self, text: str | None) -> list[str] | None:
        if text is None:
            return self.names
        found = [self.words[w] for w in self.joint.split(text) if w in self.words]
        if len(found) > 1 and found[0] == found[-1]:
            found.pop()
        return found if sorted(found) == sorted(self.names) else None

    def read(self, text: str) -> Moves | None:
        match = self.rule.fullmatch(text)
        if match is None or len(self.names) < 2:
            return None
        order = self._order(match["cycle"])
        if order is None:
            return None
        count = None
        if match["when"]:
            when = self.when.fullmatch(match["when"])
            if when is None:
                return None
            count = when["count"]
        changes = []
        for state, after in zip(order, [*order[1:], order[0]], strict=True):
            condition = self.conditions.read(f"{count} are {after}") if count else "always"
            if condition is None:
                return None
            changes.append((state, after, condition))
        self.assumed = match["cycle"] is None
        return Moves(changes)

    def notice(self) -> str | None:
        if not self.assumed:
            return None
        return f"The next state follows your list: {', '.join([*self.names, self.names[0]])}."
