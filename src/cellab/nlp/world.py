"""Reads everything but the rules: known automata, states, grid, edges and neighbourhood.

A sentence is read by finding known phrases in it ("60 by 45", "edges wrap around"). It counts as
understood only when nothing but filler words is left over ("the", "grid", "with"...), so a word
that might matter ("not", an unknown number) is never skipped silently: such a sentence is passed
on in `rest`, for the rule templates or to be reported as unread.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from cellab.model import Issue, Neighborhood
from cellab.nlp.combine import RulesTold
from cellab.nlp.families import (
    KNOWN,
    SHORTHANDS,
    Facts,
    Known,
    known_definition,
    known_family,
    member,
    names_known,
)
from cellab.nlp.normalize import NAMING, Sentence
from cellab.nlp.result import PROBLEM, Offer, Span
from cellab.nlp.start import FILLER as START_FILLER
from cellab.nlp.start import START_CUE, Start, StartReader, tell_start
from cellab.nlp.words import NUMBER, read_number, state_words

# --- Pieces of patterns ---------------------------------------------------------------------

N = NUMBER
# Words that can not be (part of) a state name in a list of states.
_NOT_NAMES = (
    "the|and|or|nor|cells?|each|every|either|neither|both|not|no|in|with|of|its?|is|are|if|when|"
    "where|which|that|there|all|any|only|by|from|to|for|neighbours?|becomes|has|have|otherwise|as|called|named|"
    "rows?|columns?|edges?|borders?|boundary|boundaries|rules?|"
    # settings after the list: "red, green, blue, threshold 3, 30 x 30, periodic"
    rf"(?:threshold|radius|seed)(?: of| is|:)? ?{N}|{N} ?(?:x|by) ?{N}|"
    "torus|toroidal|periodic|non-periodic|wraps?|wrapping"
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


_KIND = r"(?:(?:cell )?(?:states?|types?|kinds?|colours)(?: of cells?)?|opinions|parties|values)"
_ALSO_CELLS = rf"{_NAME}(?: cells?)?"  # "dead cells and alive cells"
# A sentence about the world itself, so that "with dead and alive cells" is no condition.
_EVENT = r"\b(?:if|when|whenever|unless|becomes|surrounded|next to|touching"
_HAPPENS = re.compile(rf"{_EVENT})\b")
_WORLD = re.compile(
    rf"(?!.*{_EVENT}"
    r"|(?<!wrap )(?<!wraps )around)\b)"
    r".*\b(?:grid|world|board|map|matrix|lattice|universe|torus|forest|field|automaton|row)\b"
)


@dataclass(frozen=True)
class _InWorld:
    """A pattern that only counts in a sentence about the world."""

    pattern: re.Pattern

    def search(self, text: str) -> re.Match | None:
        return next(iter(self.finditer(text)), None)

    def finditer(self, text: str) -> list[re.Match]:
        if not _WORLD.match(text):
            return []
        # "a grid with torus and wrap" is about the grid
        about_world = _FILLER | _WORLD_WORDS
        return [
            match
            for match in self.pattern.finditer(text)
            if not about_world.intersection(re.findall(r"[a-z]+", match["names"])) - _IN_NAMES
        ]


_CLAUSE = r"(?:^|(?<=, )|(?<=: )|(?<=\band )|(?<=\bwhere ))"  # where a clause can start
STATES = tuple(
    re.compile(p)
    for p in (
        # "there are three cell types: ...", "states: ...", "the states are ..."
        r"\b(?:(?:there are|cells (?:can )?(?:have|take)(?: the)?|with|has one of(?: the)?"
        r"|(?:(?:can|may) be )?in(?: one of)?(?: the)?) )?"
        rf"(?:(?P<count>{N}) )?(?:possible |different )*{_KIND}"
        rf"(?: are| as|,? called|,? named)?[:,]?"
        rf" {_list_of(_LONG_NAME)}",
        # "dead and alive are the states"
        rf"^{_list_of(_NAME)} are (?:the|all) (?:the )?(?:(?P<count>{N}) )?(?:possible )?{_KIND}$",
        # "cells: dead, alive"
        rf"(?:^|(?<=, ))cells ?: ?{_list_of(_NAME)}$",
        # "there are dead cells and alive cells"
        rf"^there are {_list_of(_ALSO_CELLS)}(?=$|,? (?:on|in) )",
        # "cells can be dead or alive", "each cell holds opinion a or b"
        rf"{_CLAUSE}(?:(?:an?|each|every|the|all) )?(?:cells?|(?<=each )one|(?<=every )one"
        r"|each(?: of (?:which|them))?)"
        r"(?: always)? (?:can be|may be|must be|is|are|(?:holds?|has|have) (?:the )?"
        rf"(?:state|opinion|colour|value))(?: always)?(?: either)? {_list_of(_NAME)}",
        # "a row of 81 cells, each dead or alive"
        # but not "each step, a live cell ..." or "each red or green cell becomes ..."
        rf"{_CLAUSE}each (?!(?:generation|step|turn|tick|time)\b)(?:either )?{_list_of(_NAME)}"
        r"(?=$|,| (?:and|on|in|with) )",
        # "a torus of susceptible, infected and recovered cells"
        rf"\bof {_list_of(_NAME)} cells\b",
    )
) + tuple(
    _InWorld(re.compile(p))
    for p in (
        # "a 20x20 grid with dead and alive cells", "a world with grass, sheep and dirt"
        rf"\b(?:with|has|contains|containing) (?:only )?{_list_of(_ALSO_CELLS)}"
        r"(?=$|,? (?:on|in) |,? (?:and |where )?(?:the |its )?(?:edges|borders) )",
        # "a grid of cells that are dead or alive"
        rf"(?<=\bcells )(?:that|which) (?:are|can be)(?: either)? {_list_of(_NAME)}$",
        # "the cells are arranged in a 15 x 15 grid and can be red or blue"
        rf"\band (?:can|may) be(?: either)? {_list_of(_NAME)}$",
        # "20x20 grid, on and off cells", "rock, paper and scissors live on a 50x50 grid"
        rf"^{_list_of(_NAME)}(?= on an? )",  # "lava and rock on a 30x30 grid"
        rf"(?:^|(?<=, )){_list_of(_NAME)} (?:cells(?=$| on )|(?:live|exist)(?= (?:on|in) ))",
    )
)

_EDGES = r"(?:it|grid|world|board|row|edges?|borders?|ends?|boundary|boundaries)"
_PLACE = rf"(?:outside|beyond|past)(?: of)?(?: (?:the|its|both|all))* {_EDGES}\b"
_CELLS = r"(?:(?:all|any|the) )*(?:cells?|everything|anything)"
_ARE = r"(?: always)? (?:is|are|counts? as|(?:is|are) (?:treated|counted) as)(?: always| all)?"

_AROUND = r"(?:surrounding|nearest|closest|neighbouring|adjacent)"
# What tells that a number of cells is the neighbourhood, not the size of the grid.
_LOOKS = re.compile(
    r"\b(?:neighbour\w*|looks?|sees?|considers?|checks?|counts?|adjacent|nearest|closest)\b"
)
WIDTH_AND_HEIGHT = 'the grid needs a width and a height, for example "40 by 30"'
_BLOCK = r"(?:square|area|window|region|cells)(?: of cells)?"
_ROUND_IT = (
    r"(?:(?:directly )?(?:around|surrounding)|cent(?:re|er)ed (?:on|at|around)) "
    r"(?:it(?:self)?|(?:an?|the|each|every) cell)\b"
)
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
    edge edges end ends border borders boundary following follows called named vote votes epidemic
    my our arranged measures consists simulation me
    for
"""
# How a sentence can begin without saying anything about the automaton.
_REQUEST = re.compile(
    r"^(?:please )?(?:"
    r"(?:(?:i|we) (?:want|need|have|would like)(?: to (?:have|use|see))?|i'd like(?: to have)?"
    r"|take|imagine|define|show"
    r"|(?:(?:(?:i|we) (?:want|would like)|i'd like) to |let's |let us )?"
    r"(?:create|make|build|generate|set up|simulate|model))"
    r"(?: me)?(?: (?:this|it))?"
    r"|(?:it|this|the (?:game|simulation)) (?:is played|takes place|happens|runs)"
    r"|(?:it|this) (?:is|works|behaves) (?:(?:just|exactly|almost|much) )?(?:like|similar to)"
    r"|(?:here|this) is"
    r"|(?:an?|the) (?:disease|virus|infection|epidemic) spreads"
    r"|(?:the|this|my|our) (?:automaton|simulation|game) (?:lives|is|runs|happens)"
    r"|in (?:this|my|our|the) (?:automaton|world|model|simulation|game),?)\b"
)
# "a grid of square cells", "use the rules of Conway's Game of Life"
_IDLE = re.compile(
    r"\bsquare(?= cells?\b)|\bthe rules? of(?= (?:brian |silverman's )*\|)|(?<=\|) rules?\b"
    r"|\b(?:brian )?silverman's(?= \|)|(?<=\|) by (?:brian )?silverman\b"
)
_COUNT = re.compile(rf"\bwith (?P<n>{N}) (?:possible )?(?:states|opinions|colours|parties)\b")
_ONE_ROW = re.compile(r"\b(?:one|1)[- ]?d(?:imensional)?\b")
_SHARE_OF_CELLS = re.compile(r"\b(?:with|where) \d+(?:\.\d+)? ?(?:%|percent)")
_FILLER = frozenset(_FILLER_WORDS.split())
_WORLD_WORDS = frozenset(
    ["torus", "toroidal", "wrap", "wraps", "wrapping", "periodic", "fixed", "moore", "neumann"]
    + ["radius", "threshold", "walls"]
)
_IN_NAMES = {"a", "an", "and", "cell", "cells"}  # words a list of names can have
_HEADINGS = {"rules", "the rules", "the rules are", "rules are", "transition rules"}
MAX_NAME = 60  # characters


@dataclass
class World:
    """What a description says about the world; None = not said."""

    name: str | None = None
    known: Known | None = None
    shorthand: bool | None = None  # `known` comes from a rule notation: the states may be renamed
    cyclic: bool | None = None  # a cyclic automaton, its number of states not said with it
    threshold: int | None = None  # of a cyclic automaton
    states: list[str] | None = None
    width: int | None = None
    height: int | None = None
    wrap: bool | None = None
    outside: str | None = None  # state of the cells outside the grid
    neighbourhood: str | None = None
    radius: int | None = None
    start: str | None = None  # "random", "centre" or "pattern"
    start_state: str | None = None  # of the centre cell
    start_rest: str | None = None  # state of the cells the start does not speak of
    start_rows: tuple[str, ...] | None = None
    seed: int | None = None
    start_facts: Start = field(default_factory=Start)
    issues: list[Issue] = field(default_factory=list)
    spans: list[Span] = field(default_factory=list)
    refused: bool = False  # a known automaton was asked for that does not exist
    rest: list[Sentence] = field(default_factory=list)  # sentences that say something else
    text: str = ""
    said: dict[str, str] = field(default_factory=dict)  # field above -> the words that set it
    # field above -> where those words are, and all the fields they set
    said_at: dict[str, tuple[int, int, frozenset[str]]] = field(default_factory=dict)
    offers: list[Offer] = field(default_factory=list)
    told: RulesTold | None = None  # about rules, once they are read

    def tell(self, facts: Facts, start: int, end: int) -> None:
        """Store what `text[start:end]` says. Repeating a fact is fine, contradicting it is not."""
        words = self.quote(start, end)
        clash = [k for k, value in facts.items() if getattr(self, k) not in (None, value)]
        if clash:
            self.contradiction(clash[0], start, end, frozenset(facts))
            return
        for name, value in facts.items():
            setattr(self, name, value)
            self.said.setdefault(name, words)
            self.said_at.setdefault(name, (start, end, frozenset(facts)))

    def contradiction(
        self, fact: str, start: int, end: int, facts: frozenset[str] = frozenset()
    ) -> None:
        offers = []
        first = self.said_at.get(fact)
        # Only between words that say the same kind of thing: "60 wide" can not replace
        # "40 by 30" without losing the height. Two kinds of start are never the same kind.
        if first and first[2] == facts and facts != {"start"}:
            a, b = first[:2]
            old, new = self.text[a:b], self.text[start:end]
            if "\n" not in old + new:
                offers = [
                    (f'Keep "{self.quote(a, b)}"', [(start, end, old)]),
                    (f'Use "{self.quote(start, end)}"', [(a, b, new)]),
                ]
        message = f'"{self.quote(start, end)}" contradicts "{self.said[fact]}".'
        self.problem(message, offers=offers)
        self.spans.append(Span(start, end, PROBLEM))

    def neighbourhood_shape(self) -> Neighborhood:
        """The neighbourhood in use: said, the known automaton's, or the default."""
        said = Neighborhood(self.neighbourhood or "moore", self.radius or 1)
        if self.neighbourhood is None and self.known:
            hood = known_definition(self.known)["neighborhood"]
            return Neighborhood(hood["type"], self.radius or hood["radius"])
        return said

    def problem(self, message: str, level: str = "error", offers: Iterable = ()) -> None:
        """Report something; `offers` are possible answers: (label, edits of the text)."""
        issue = Issue(level, "", message)
        if issue not in self.issues:
            self.issues.append(issue)
            self.offer(message, offers)

    def offer(self, message: str, offers: Iterable) -> None:
        self.offers += [Offer(message, label, tuple(edits)) for label, edits in offers]

    def quote(self, start: int, end: int) -> str:
        return " ".join(self.text[start:end].split())

    @property
    def state_names(self) -> list[str]:
        """Declared states, else those of the known automaton."""
        if self.states is None and self.known:
            return [s["name"] for s in known_definition(self.known)["states"]]
        return self.states or []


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


def _square(match: re.Match) -> Facts | str:
    """ "A 5 by 5 neighbourhood": its sides count the cell itself."""
    sides = {read_number(v) for k, v in match.groupdict().items() if k[0] in "ab" and v}
    side = sides.pop()
    if sides or side % 2 == 0 or side < 3:
        return (
            "the cell is in the centre of its neighbourhood, so both sides are the same odd "
            "number, like 3 by 3 or 5 by 5"
        )
    kind = "von_neumann" if "von neumann" in match[0] else "moore"
    return {"neighbourhood": kind, "radius": side // 2}


def _cells(match: re.Match) -> Facts | str:
    """ "Each cell looks at 8 cells" is the neighbourhood, "the grid has 80 cells" is not."""
    about_cells = match["near"] or match["around"] or match["what"] == "neighbours"
    if not about_cells and not _LOOKS.search(match.string):
        return WIDTH_AND_HEIGHT
    return neighbourhood_of(read_number(match["n"]))


def _row_width(match: re.Match) -> Facts | str:
    count = read_number(match["n"])
    return neighbourhood_of(count) if "neighbour" in match.string else {"width": count}


def _phrases(words: dict[str, str], one_row: bool = False) -> list[_Phrase]:
    """The phrases to look for, in order; `words` are the ways to name a state. In a world of
    one row "with 200 cells" is its width."""

    def add(kind: str, pattern: str, read) -> None:
        reader = read if callable(read) else lambda match, facts=read: facts
        found.append(_Phrase(kind, re.compile(pattern), reader))

    found: list[_Phrase] = []
    for pattern, preset_id in KNOWN.items():
        add("known", rf"\b{pattern}", {"known": preset_id})
    for pattern, read in SHORTHANDS:
        add("known", pattern, read)
    add(
        "threshold",
        rf"\bthreshold(?: of| is|:)? (?P<n>{N})",
        lambda m: {"threshold": read_number(m["n"])},
    )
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
    add("edges", rf"\b(?:does not|do not|not|without|never|no) {wrap}\b", {"wrap": False})
    around = rf"(?:{wrap}|torus|toroidal|periodic)"
    add("edges", rf"\b(?:non[- ]?|not (?:a )?){around}\b", {"wrap": False})
    add("edges", rf"\b(?:{wrap}|torus|toroidal|periodic)\b", {"wrap": True})
    add("edges", r"\b(?:edges|borders|sides) (?:are )?(?:connected|joined)\b", {"wrap": True})

    a_by_b = rf"(?P<a%d>{N}) ?(?:by|x) ?(?P<b%d>{N})"
    kind = r"(?:(?:moore|von neumann) )?"
    add(
        "neighbours",
        rf"{a_by_b % (1, 1)} {kind}neighbourhood\b(?: {_ROUND_IT})?"
        rf"|\b{kind}neighbourhood (?:is |of |has )?(?:(?:the |a )?size )?(?:of )?(?:an? )?"
        rf"{a_by_b % (2, 2)}(?: cells\b)?"
        rf"|{a_by_b % (3, 3)}(?: {_BLOCK})? {_ROUND_IT}",
        _square,
    )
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
    if one_row:
        around = r"around|surrounding|touching|next|nearby|on"
        add("size", rf"(?<=has )(?P<n>{N}) cells\b(?! (?:{around})\b)", _row_width)
        add("size", rf"(?<=with )(?P<n>{N}) cells\b(?! (?:{around})\b)", _row_width)
        add("size", rf"(?<=on )(?P<n>{N}) cells\b(?! (?:{around})\b)", _row_width)
        add("size", rf"(?<=of )(?P<n>{N}) cells\b(?! (?:{around})\b)", _row_width)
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
        rf"(?P<n>{N}) (?P<near>{_AROUND} )?(?P<what>cells|neighbours)"
        r"(?P<around> (?:directly )?(?:around|surrounding|touching)"
        r"(?: (?:it|(?:an?|the|each) cell))?)?\b",
        _cells,
    )
    add("neighbours", r"\ball surrounding cells\b", {"neighbourhood": "moore"})
    add(
        "neighbours",
        r"\b(?:adjacent|neighbouring|nearby|touching) (?:cells?|ones?)\b",
        lambda m: 'write either "the 8 surrounding cells" or "the 4 orthogonal cells"',
    )
    add(
        "neighbours",
        rf"\bradius (?:of )?(?P<n>{N})|\bwithin (?:a )?distance (?:of )?(?P<m>{N})",
        lambda m: {"radius": read_number(m["n"] or m["m"])},
    )
    return found


# --- Reading --------------------------------------------------------------------------------


def _split_names(text: str) -> list[str]:
    names = [re.sub(r" cells?$", "", n.strip()) for n in re.split(_COMMA, text)]
    return [re.sub(r"^an? (?=\S)", "", n) for n in names if n]


class _Reader:
    def __init__(self, text: str) -> None:
        self.world = World(text=text)
        self.start = StartReader({})
        self.after_start = False  # "the rest are dead" can follow a sentence about the start

    def declarations(self, sentence: Sentence) -> None:
        """States and known automata come first: the other phrases depend on the state names."""
        left = sentence.text
        for pattern, preset_id in KNOWN.items():
            if match := re.search(rf"\b{pattern}", left):
                left = left[: match.start()] + "|" * len(match[0]) + left[match.end() :]
                self.world.tell({"known": preset_id}, *sentence.source(*match.span()))
        for pattern, read in SHORTHANDS:
            if match := re.search(pattern, left):
                facts = read(match)
                if isinstance(facts, str):  # reported when the sentence is read
                    self.world.refused = True
                else:
                    self.world.tell(facts, *sentence.source(*match.span()))
                # "B3/S23 on a grid" lists no cell types
                left = left[: match.start()] + "|" * len(match[0]) + left[match.end() :]
                break
        if START_CUE.match(sentence.text):
            return  # "start with a mix of trees and fire" declares nothing
        for pattern in STATES:
            # "forest fire with regrowth and lightning" names an automaton, not cell types
            match = pattern.search(left if isinstance(pattern, _InWorld) else sentence.text)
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

    def name(self, sentence: Sentence) -> bool:
        """Read "Call it Night sky"; the words of the name mean nothing else."""
        match = NAMING.fullmatch(sentence.text)
        if match is None or len(match["name"]) > MAX_NAME:
            return False
        start, end = sentence.source(*match.span("name"))
        name = self.world.quote(start, end).strip("\"'\u201c\u201d\u2018\u2019 ")
        if not name:
            return False
        self.world.tell({"name": name}, *sentence.source(0, len(sentence.text)))
        self.world.spans.append(Span(start, end, "name", name))
        return True

    def _which_neighbours(self, start: int, end: int) -> list:
        """Both neighbourhoods, in place of words that name neither."""
        before = self.world.text[:start].rstrip().lower()
        the = "" if re.search(r"\b(?:the|its|their|all)$", before) else "the "
        return [
            (f"The {cells}", [(start, end, the + cells)])
            for cells in ("8 surrounding cells", "4 orthogonal cells")
        ]

    def finish_declarations(self) -> None:
        """A cyclic automaton without a number has the states that are declared."""
        world = self.world
        if world.known and world.states and not world.shorthand:
            # "empty cells, trees and fires" are the states of the forest fire
            own = state_words([s["name"] for s in known_definition(world.known)["states"]])
            names = [own.get(name) for name in world.states]
            if None not in names and len(set(names)) == len(names) == len(set(own.values())):
                world.states = names
        if world.known == "seeds" and {"seed", "seeds"}.intersection(world.states or ()):
            words = world.said["known"]
            world.problem(f'"{words}": seeds are one of the cell types here, not the automaton.')
        if not world.cyclic or world.known or world.refused:
            return
        if world.states:
            world.known, world.shorthand = member("cyclic", len(world.states)), True
            world.said["known"] = world.said["cyclic"]
        else:
            world.refused = True
            world.problem(
                f'"{world.said["cyclic"]}": how many states? Write, for example, "cyclic automaton '
                'with 4 states".'
            )

    def read(self, sentence: Sentence, phrases: Iterable[_Phrase]) -> None:
        left = sentence.text
        about_start: list = []
        left = _REQUEST.sub(lambda m: "|" * len(m[0]), left)
        cue = START_CUE.search(left) or self.start.names.search(left)
        # "Game of Life on a 64x64 grid with 30% alive cells"
        about_world = _WORLD.match(left) or (names_known(left) and not _HAPPENS.search(left))
        cue = cue or (about_world and _SHARE_OF_CELLS.search(left))
        if cue or self.after_start:
            masked, about_start = self.start.scan(left)
            only_rest = all(f.kind == "rest" for f in about_start)
            for_rows = any(f.kind == "spot" for f in about_start) and not sentence.rows
            if about_start and (only_rest or cue) and not for_rows:
                left = masked
            else:
                about_start = []
        found: list[tuple[_Phrase, re.Match]] = []
        for phrase in phrases:
            for match in phrase.pattern.finditer(left):
                found.append((phrase, match))
                start, end = match.span()
                left = left[:start] + "|" * (end - start) + left[end:]
        left = _IDLE.sub("", left)
        states = len(self.world.state_names) if self.world.known else 0
        if (count := _COUNT.search(left)) and read_number(count["n"]) == states:
            left = left.replace(count[0], "")  # "voter model with two opinions"
        words = re.findall(r"[^\s|,:()\"-]+", left)
        sizes = [m for phrase, m in found if phrase.kind == "size" and "w" in m.groupdict()]
        if any(
            m.groupdict().get("h") and read_number(m["w"]) == read_number(m["h"]) for m in sizes
        ):
            words = [w for w in words if w != "square"]  # "a square grid of 32 x 32"
        is_start = bool(about_start or sentence.rows)
        filler = _FILLER | START_FILLER if is_start else _FILLER
        understood = (found or is_start) and all(w in filler for w in words)
        if sentence.text in _HEADINGS:
            return
        if not understood:
            self.world.rest.append(sentence)
            self.after_start = False
            return
        self.after_start = is_start
        if sentence.rows:
            self.world.tell({"start": "pattern", "start_rows": sentence.rows}, *sentence.rows_at)
            self.world.spans.append(Span(*sentence.rows_at, "start"))
        tell_start(self.world, about_start, sentence.source)
        self.world.spans += [Span(*sentence.source(f.start, f.end), "start") for f in about_start]
        for phrase, match in found:
            start, end = sentence.source(*match.span())
            facts = phrase.read(match)
            if isinstance(facts, str):
                which = phrase.kind == "neighbours" and facts != WIDTH_AND_HEIGHT
                offers = self._which_neighbours(start, end) if which else ()
                self.world.problem(f'"{self.world.quote(start, end)}": {facts}.', offers=offers)
                self.world.spans.append(Span(start, end, PROBLEM))
                continue
            self.world.tell(facts, start, end)
            self.world.spans.append(Span(start, end, phrase.kind))


def read_world(text: str, found: list[Sentence]) -> World:
    """Read what the sentences of `text` say about the world."""
    reader = _Reader(text)
    found = [sentence for sentence in found if not reader.name(sentence)]
    for sentence in found:
        reader.declarations(sentence)
    reader.finish_declarations()
    words = state_words(reader.world.state_names)
    family = known_family(reader.world.known) if reader.world.known else None
    one_row = family is not None and family.kind == "elementary"
    if one_row and reader.world.states is None:  # as such rules are usually written
        words |= {"0": "dead", "white": "dead", "1": "alive", "black": "alive"}
    one_row = one_row or any(_ONE_ROW.search(sentence.text) for sentence in found)
    phrases = _phrases(words, one_row)
    reader.start = StartReader(words)
    for sentence in found:
        reader.read(sentence, phrases)
    world = reader.world
    if world.outside is not None and world.wrap:
        world.problem(
            f'"{world.said["outside"]}" contradicts "{world.said["wrap"]}": a grid that wraps '
            "has no outside."
        )
    is_cyclic = family is not None and family.kind == "cyclic"
    if world.threshold is not None and not world.refused and not is_cyclic:
        world.problem(f'"{world.said["threshold"]}": only cyclic automata have a threshold.')
    world.spans.sort(key=lambda s: s.start)
    return world
