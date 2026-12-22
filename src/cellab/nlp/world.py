"""Reads everything but the rules: known automata, states, grid, edges and neighbourhood.

A sentence is read by finding known phrases in it ("60 by 45", "edges wrap around"). It counts as
understood only when nothing but filler words is left over ("the", "grid", "with"...), so a word
that might matter ("not", an unknown number) is never skipped silently: such a sentence is passed
on in `rest`, for the rule templates or to be reported as unread.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from cellab.model import Issue, Neighborhood
from cellab.nlp.normalize import Sentence
from cellab.nlp.result import Span
from cellab.nlp.words import NUMBER, read_number, state_words
from cellab.presets import preset_path

# --- Pieces of patterns ---------------------------------------------------------------------

N = NUMBER
# Names of known automata -> preset id.
KNOWN = {
    r"(?:conway's )?game of life": "game-of-life",
    r"brian's brain": "brians-brain",
    r"(?:wolfram's |elementary )?(?:cellular automaton )?rule 30\b": "rule-30",
    r"crystal growth": "crystal-growth",
    r"cyclic (?:cellular )?automaton with (?:4|four) states": "cyclic-4",
    r"(?:4|four)[- ]state cyclic (?:cellular )?automaton": "cyclic-4",
    r"cyclic \((?:4|four) states\)": "cyclic-4",
    r"forest fire": "forest-fire",
    r"sir (?:epidemic|model)": "sir-epidemic",
    r"voter model": "voter",
}
# Words that can not be (part of) a state name in a list of states.
_NOT_NAMES = (
    "the|and|or|nor|cells?|each|every|either|neither|both|not|no|in|with|of|its?|is|are|if|when|"
    "where|which|that|there|all|any|only|by|from|to|for|neighbours?|becomes|has|have"
)
_NAME = rf"(?:an? )?(?!(?:{_NOT_NAMES})\b)[a-z0-9][a-z0-9_-]*\b"
_LONG_NAME = rf"{_NAME}(?: (?!(?:{_NOT_NAMES}|on)\b)[a-z0-9][a-z0-9_-]*\b){{0,2}}"
_COMMA = r"(?:,? (?:and|or) |, ?| ?/ ?)"


def _list_of(name: str) -> str:
    """Two or more names; "or" / "and" ends the list, so "dead or alive, on a grid" is two."""
    return (
        rf"(?P<names>{name}(?:, ?{name})*(?:(?:,? or {name})+|,? and {name})"
        rf"|{name}(?:(?:, ?| ?/ ?){name})+)"
    )


_KIND = r"(?:(?:cell )?(?:states?|types?|kinds?)(?: of cells?)?)"
_CLAUSE = r"(?:^|(?<=, )|(?<=: )|(?<=\band )|(?<=\bwhere ))"  # where a clause can start
STATES = tuple(
    re.compile(p)
    for p in (
        # "there are three cell types: ...", "states: ...", "the states are ..."
        rf"\b(?:(?:there are|cells (?:can )?have|with) )?(?:(?P<count>{N}) )?(?:possible )?{_KIND}"
        rf"(?: are)?:? {_list_of(_LONG_NAME)}",
        # "cells can be dead or alive", "each cell holds opinion a or b"
        rf"{_CLAUSE}(?:(?:an?|each|every|the|all) )?(?:cells?|(?<=each )one|(?<=every )one|each)"
        r"(?: always)? (?:can be|may be|must be|is|are|(?:holds?|has|have) (?:the )?"
        rf"(?:state|opinion|colour|value))(?: always)?(?: either)? {_list_of(_NAME)}",
        # "a row of 81 cells, each dead or alive"
        rf"{_CLAUSE}each (?:either )?{_list_of(_NAME)}",
        # "a torus of susceptible, infected and recovered cells"
        rf"\bof {_list_of(_NAME)} cells\b",
    )
)

_EDGES = r"(?:it|grid|world|board|row|edges?|borders?|ends?|boundary|boundaries)"
_PLACE = rf"(?:outside|beyond|past)(?: of)?(?: (?:the|its|both|all))* {_EDGES}\b"
_CELLS = r"(?:(?:all|any|the) )*(?:cells?|everything|anything)"
_ARE = r"(?: always)? (?:is|are|counts? as|(?:is|are) (?:treated|counted) as)(?: always| all)?"

_AROUND = r"(?:surrounding|nearest|closest|neighbouring|adjacent)"
_FOUR_SIDES = (
    r"(?:above, below, (?:to the )?left,? and (?:to the )?right|up, down, left,? and right|"
    r"north, south, east,? and west)(?: of (?:it|(?:a|the|each) cell))?"
)

# What may be left over in a sentence that has been understood.
_FILLER_WORDS = """
    a an the is are be and with on in of at to around whose that which where has have its it each
    every all cell cells cell's grid world board map matrix lattice row universe forest there use
    uses using look looks see sees consider considers neighbour neighbours neighbourhood count
    counts as only just automaton automata cellular elementary simulate run model size by both
    edge edges border borders boundary following called named
"""
_FILLER = frozenset(_FILLER_WORDS.split())
_HEADINGS = {"rules", "the rules", "the rules are", "rules are", "transition rules"}


Facts = dict[str, object]  # World field -> value


@dataclass
class World:
    """What a description says about the world; None = not said."""

    known: str | None = None  # preset id
    states: list[str] | None = None
    width: int | None = None
    height: int | None = None
    wrap: bool | None = None
    outside: str | None = None  # state of the cells outside the grid
    neighbourhood: str | None = None
    radius: int | None = None
    issues: list[Issue] = field(default_factory=list)
    spans: list[Span] = field(default_factory=list)
    rest: list[Sentence] = field(default_factory=list)  # sentences that say something else
    text: str = ""
    said: dict[str, str] = field(default_factory=dict)  # field above -> the words that set it

    def tell(self, facts: Facts, start: int, end: int) -> None:
        """Store what `text[start:end]` says. Repeating a fact is fine, contradicting it is not."""
        words = self.quote(start, end)
        clash = [k for k, value in facts.items() if getattr(self, k) not in (None, value)]
        if clash:
            self.problem(f'"{words}" contradicts "{self.said[clash[0]]}".')
            return
        for name, value in facts.items():
            setattr(self, name, value)
            self.said.setdefault(name, words)

    def neighbourhood_shape(self) -> Neighborhood:
        """The neighbourhood in use: said, the known automaton's, or the default."""
        said = Neighborhood(self.neighbourhood or "moore", self.radius or 1)
        if self.neighbourhood is None and self.known:
            hood = known_definition(self.known)["neighborhood"]
            return Neighborhood(hood["type"], self.radius or hood["radius"])
        return said

    def problem(self, message: str, level: str = "error") -> None:
        issue = Issue(level, "", message)
        if issue not in self.issues:
            self.issues.append(issue)

    def quote(self, start: int, end: int) -> str:
        return " ".join(self.text[start:end].split())

    @property
    def state_names(self) -> list[str]:
        """Declared states, else those of the known automaton."""
        if self.states is None and self.known:
            return [s["name"] for s in known_definition(self.known)["states"]]
        return self.states or []


def known_definition(preset_id: str) -> dict:
    return json.loads(preset_path(preset_id).read_text(encoding="utf-8"))


# --- Phrases --------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Phrase:
    kind: str
    pattern: re.Pattern
    read: Callable[[re.Match], Facts | str]  # facts, or a message when they make no sense


def neighbourhood_of(size: int) -> Facts | str:
    for kind, count in (("moore", lambda r: (2 * r + 1) ** 2 - 1), ("von_neumann", _diamond)):
        for radius in range(1, 6):
            if count(radius) == size:
                return {"neighbourhood": kind, "radius": radius}
    return (
        f"No neighbourhood has {size} cells: use the 8 surrounding cells or the 4 orthogonal ones"
    )


def _diamond(radius: int) -> int:
    return 2 * radius * (radius + 1)


def _von_neumann(count: str | None) -> Facts | str:
    if count is None:
        return {"neighbourhood": "von_neumann"}
    size = read_number(count)
    for radius in range(1, 6):
        if _diamond(radius) == size:
            return {"neighbourhood": "von_neumann", "radius": radius}
    return f"There are 4 orthogonal neighbours, not {size}"


def _phrases(words: dict[str, str]) -> list[_Phrase]:
    """The phrases to look for, in order; `words` are the ways to name a state."""

    def add(kind: str, pattern: str, read) -> None:
        reader = read if callable(read) else lambda match, facts=read: facts
        found.append(_Phrase(kind, re.compile(pattern), reader))

    found: list[_Phrase] = []
    for pattern, preset_id in KNOWN.items():
        add("known", rf"\b{pattern}", {"known": preset_id})
    if words:
        names = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        state = rf"(?P<state>{names})(?![\w-])"

        def outside(match: re.Match) -> Facts:
            return {"outside": words[match["state"]]}

        add("edges", rf"\b{_CELLS} {_PLACE}{_ARE} {state}", outside)
        add("edges", rf"\b{_PLACE},? {_CELLS}{_ARE} {state}", outside)
        add("edges", rf"\b{state} cells {_PLACE}", outside)
    for pattern in STATES:
        found.append(_Phrase("states", pattern, lambda match: {}))  # read beforehand

    wrap = r"wrap(?:s|ping)?(?: around)?"
    add("edges", rf"\b(?:does not|do not|not|without|never) {wrap}\b", {"wrap": False})
    add("edges", rf"\b(?:{wrap}|torus|toroidal|periodic)\b", {"wrap": True})

    add(
        "size",
        rf"(?P<w>{N})(?: cells)? ?(?:by|x) ?(?P<h>{N})(?: cells\b)?",
        lambda m: {"width": read_number(m["w"]), "height": read_number(m["h"])},
    )
    add(
        "size",
        rf"\b(?:(?:single|one) )?row of (?P<w>{N}) cells\b",
        lambda m: {"width": read_number(m["w"]), "height": 1},
    )
    for name, after in (("width", "wide|columns?|long"), ("height", "high|tall|rows?")):
        add(
            "size",
            rf"(?P<n>{N})(?: cells)? (?:{after})\b|\b{name}(?: of| is|:)? (?P<m>{N})",
            lambda m, name=name: {name: read_number(m["n"] or m["m"])},
        )
    add("size", r"\b(?:one|1)[- ]?d(?:imensional)?\b", {"height": 1})
    add("size", r"\b(?:two|2)[- ]?d(?:imensional)?\b", {})

    add("neighbours", r"\bmoore\b", {"neighbourhood": "moore"})
    add("neighbours", r"\bvon neumann\b", {"neighbourhood": "von_neumann"})
    add(
        "neighbours",
        rf"(?:(?P<n>{N}) )?\b(?:orthogonal|orthogonally adjacent) (?:cells|neighbours)\b"
        rf"|(?:(?P<n2>{N}) )?(?:\b(?:cells|neighbours) )?(?:directly )?\b{_FOUR_SIDES}",
        lambda m: _von_neumann(m["n"] or m["n2"]),
    )
    add(
        "neighbours",
        r"\bnext state (?:of (?:a|each) cell )?depends on (?:itself|its own state)\b",
        {},
    )
    add(
        "neighbours",
        r"\bleft and right (?:neighbours?|cells?)\b"
        r"|\bleft neighbour and (?:its )?right neighbour\b",
        {"neighbourhood": "elementary"},
    )
    add(
        "neighbours",
        rf"(?P<n>{N}) (?:{_AROUND} )?(?:cells|neighbours)"
        r"(?: (?:directly )?(?:around|surrounding|touching)(?: (?:it|(?:an?|the|each) cell))?)?\b",
        lambda m: neighbourhood_of(read_number(m["n"])),
    )
    add("neighbours", r"\ball surrounding cells\b", {"neighbourhood": "moore"})
    add(
        "neighbours",
        r"\b(?:adjacent|neighbouring|nearby|touching) (?:cells?|ones?)\b",
        lambda m: 'is that "the 8 surrounding cells" or "the 4 orthogonal cells"? Write one',
    )
    add(
        "neighbours",
        rf"\bradius (?:of )?(?P<n>{N})|\bwithin (?:a )?distance (?:of )?(?P<m>{N})",
        lambda m: {"radius": read_number(m["n"] or m["m"])},
    )
    return found


# --- Reading --------------------------------------------------------------------------------


def _split_names(text: str) -> list[str]:
    names = [n.strip() for n in re.split(_COMMA, text)]
    return [re.sub(r"^an? (?=\S)", "", n) for n in names if n]


class _Reader:
    def __init__(self, text: str) -> None:
        self.world = World(text=text)

    def declarations(self, sentence: Sentence) -> None:
        """States and known automata come first: the other phrases depend on the state names."""
        for pattern, preset_id in KNOWN.items():
            if match := re.search(rf"\b{pattern}", sentence.text):
                self.world.tell({"known": preset_id}, *sentence.source(*match.span()))
        for pattern in STATES:
            match = pattern.search(sentence.text)
            if match is None:
                continue
            names = _split_names(match["names"])
            where = sentence.source(*match.span())
            count = match.groupdict().get("count")
            if count and read_number(count) != len(names):
                self.world.problem(
                    f'"{self.world.quote(*where)}" says {count} but names {len(names)}: '
                    f"{', '.join(names)}."
                )
            if self.world.states is not None and set(names) == set(self.world.states):
                names = self.world.states  # the same ones in another order
            self.world.tell({"states": names}, *where)
            return

    def read(self, sentence: Sentence, phrases: Iterable[_Phrase]) -> None:
        left = sentence.text
        found: list[tuple[_Phrase, re.Match]] = []
        for phrase in phrases:
            for match in phrase.pattern.finditer(left):
                found.append((phrase, match))
                start, end = match.span()
                left = left[:start] + "|" * (end - start) + left[end:]
        words = re.findall(r"[^\s|,:()\"-]+", left)
        understood = found and all(w in _FILLER for w in words)
        if sentence.text in _HEADINGS:
            return
        if not understood:
            self.world.rest.append(sentence)
            return
        for phrase, match in found:
            start, end = sentence.source(*match.span())
            facts = phrase.read(match)
            if isinstance(facts, str):
                self.world.problem(f'"{self.world.quote(start, end)}": {facts}.')
                continue
            self.world.tell(facts, start, end)
            self.world.spans.append(Span(start, end, phrase.kind))


def read_world(text: str, found: list[Sentence]) -> World:
    """Read what the sentences of `text` say about the world."""
    reader = _Reader(text)
    for sentence in found:
        reader.declarations(sentence)
    phrases = _phrases(state_words(reader.world.state_names))
    for sentence in found:
        reader.read(sentence, phrases)
    world = reader.world
    if world.outside is not None and world.wrap:
        world.problem(
            f'"{world.said["outside"]}" contradicts "{world.said["wrap"]}": a grid that wraps '
            "has no outside."
        )
    world.spans.sort(key=lambda s: s.start)
    return world
