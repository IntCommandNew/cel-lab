"""The starting world: "start with 20% alive cells at random", "one alive cell in the centre", "a
glider at row 5, column 5", or a pattern drawn as rows of symbols.

`StartReader` finds the phrases of a sentence; `starting_world` turns what all sentences said into
the definition's `initial_world`, once the default state and the grid are known.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from cellab.engine import usual_shares
from cellab.engine.step import needs_rng, step
from cellab.model import Automaton
from cellab.model.looks import pattern_symbols
from cellab.model.patterns import CELL, SHAPES, Piece, centred
from cellab.nlp.result import PROBLEM, Span
from cellab.nlp.words import NUMBER, POSITIVE, read_number

N = NUMBER
_WORLD = r"(?:world|grid|board|row|simulation|automaton|map)"
_BEGIN = (
    r"(?:in the beginning|at the (?:start|beginning)|at first|to begin with|(?:in|at) generation 0)"
)
# Words that make a sentence one about the starting world.
START_CUE = re.compile(
    rf"\b(?:starts?|starting|begins?|beginning|initial(?:ly)?|{_BEGIN}|seed"
    rf"|first (?:generation|world)|fill (?:the|a) {_WORLD}"
    r"|^(?:(?:then|also|and) )?(?:place|put|add|draw))\b"
)
_FILLER_WORDS = """
    start starts starting begin begins beginning initial initially first generation 0 fill off
    out as from there contains contain consists simulation state configuration pattern but only
    just exactly placed being filled this following below shown use using mix mixture soup
    place put add draw then also
"""
FILLER = frozenset(_FILLER_WORDS.split())

_SHARE_WORDS = {
    "half": 1 / 2,
    "a third": 1 / 3,
    "one third": 1 / 3,
    "two thirds": 2 / 3,
    "a quarter": 1 / 4,
    "one quarter": 1 / 4,
    "three quarters": 3 / 4,
    "a tenth": 1 / 10,
    "one tenth": 1 / 10,
}
DECIMAL = rf"{POSITIVE}\d*\.?\d+"
PERCENT = rf"(?:(?:{DECIMAL}|{N}) ?(?:%|percent\b|per cent\b))"
FRACTION = rf"(?!50 ?/ ?50\b)(?:{N} ?/ ?{N})"  # "50/50" is half
SHARE = (
    rf"(?:{PERCENT}|{FRACTION}|\b(?:{'|'.join(_SHARE_WORDS)})\b|{N} (?:in|out of) (?:every )?{N})"
)
_ODDS = r"(?:probability|chance|density|share)"
_CENTRE = (
    r"(?:in|at) (?:the )?(?:exact |very )?(?:centre|middle)(?: cell)?"
    rf"(?: of (?:the|a) {_WORLD})?\b"
)
# How each known pattern is named, longer names first; the plural only to say what is missing.
_NAMED = {
    "Gosper glider gun": r"(?:gosper(?:'s)? )?(?:glider )?guns?",
    "lightweight spaceship": r"(?:light-?weight|light weight) spaceships?|lwss",
    "R-pentomino": r"r[- ]pentomino(?:e?s)?",
    "glider": r"gliders?",
    "blinker": r"blinkers?",
    "beacon": r"beacons?",
    "block": r"blocks?",
    "toad": r"toads?",
}
PATTERN_WORDS = "gosper glider gun lightweight spaceship pentomino blinker beacon block toad"
_ROW, _COLUMN = r"(?:the )?rows? ", r"(?:the )?columns? "
_AT = r"(?:(?:starting|placed|located|positioned) )?(?:(?:at|in|on|from) )?\(?"
_SPOT = (
    rf"(?:{_AT}{_ROW}(?P<row>{N}),?(?: and)? {_COLUMN}(?P<column>{N})\)?"
    rf"|{_AT}{_COLUMN}(?P<column2>{N}),?(?: and)? {_ROW}(?P<row2>{N})\)?"
    rf"|(?:at|in|on) {_ROW}(?P<only_row>{N})|(?:at|in|on) {_COLUMN}(?P<only_column>{N})"
    rf"|at \(?(?P<first>{N}), ?(?P<second>{N})\)?"
    r"|(?:in|at) the (?P<side>top|upper|bottom|lower)[- ](?P<hand>left|right)"
    r"(?:[- ]hand)?(?: corner)?"
    rf"(?: of (?:the|a) {_WORLD})?)"
)
# "a 10x10 block": a size that is not the grid's
_AREA = r"(?:square|rectangle|patch|area|region|cluster|blob)"
_ONE = r"(?:(?:only|just|exactly) )?(?:(?:an?|one|1|the) )?"


def read_share(text: str) -> float:
    if text in _SHARE_WORDS:
        return _SHARE_WORDS[text]
    if match := re.fullmatch(rf"({N}) ?(?:in|out of|/) ?(?:every )?({N})", text):
        part, whole = (read_number(n) for n in match.groups())
        return part / whole if whole else 2.0  # more than everything: reported as such
    number = re.sub(r" ?(?:%|percent|per cent)$", "", text)
    if re.fullmatch(r"\d*\.?\d+", number):
        return float(number) / (1 if number == text else 100)
    return read_number(number) / 100


@dataclass(frozen=True)
class Spot:
    """A place in the grid as it was said, counted from 1: what is None was not said."""

    row: int | None = None
    column: int | None = None
    corner: tuple[str, str] | None = None  # ("top" or "bottom", "left" or "right")
    centre: bool = False
    pair: tuple[int, int] | None = None  # "at (5, 7)": which one is the row?


@dataclass(frozen=True)
class Told:
    """A piece of the start as it was said."""

    name: str  # of `SHAPES`
    state: str | None
    spot: Spot | None
    many: bool  # "two gliders"
    place: tuple[int, int]  # in the text: all of it, up to its name, and its spot
    named: tuple[int, int]
    spot_place: tuple[int, int] | None


@dataclass
class Start:
    """What the sentences said; combined by `starting_world`."""

    shares: dict[str, float] = field(default_factory=dict)
    mentioned: dict[str, tuple[int, int]] = field(default_factory=dict)  # no share -> its place
    equal: tuple[int, int] | None = None  # place of "equal shares"
    empty: bool = False  # "an empty grid"
    # (number, state, its place in the text)
    counts: list[tuple[int, str, tuple[int, int]]] = field(default_factory=list)
    centred: bool = False  # the place of the single cell was said
    scattered: bool = False  # "at random" was said
    pieces: list[Told] = field(default_factory=list)  # known patterns and cells with a place
    alone: Told | None = None  # the cell in the centre, in case other pieces follow
    spot: Spot | None = None  # of the pattern that is drawn


@dataclass(frozen=True)
class Found:
    """One phrase of a sentence: where it is and what it says."""

    kind: str
    start: int
    end: int
    states: tuple[str, ...] = ()
    share: float = 0.0
    number: int = 0
    name: str = ""  # of a piece
    many: bool = False
    spot: Spot | None = None
    named_end: int = 0  # where the name of a piece ends
    spot_start: int = 0


def _spot(groups: dict) -> Spot | None:
    said = {k: read_number(groups[k]) for k in _NUMBERS if groups.get(k)}
    if "first" in said:
        return Spot(pair=(said["first"], said["second"]))
    if groups.get("side"):
        side = "top" if groups["side"] in ("top", "upper") else "bottom"
        return Spot(corner=(side, groups["hand"]))
    if groups.get("middle"):
        return Spot(centre=True)
    row = said.get("row", said.get("row2", said.get("only_row")))
    column = said.get("column", said.get("column2", said.get("only_column")))
    return None if row is None and column is None else Spot(row, column)


_NUMBERS = ("row", "column", "row2", "column2", "only_row", "only_column", "first", "second")


class StartReader:
    def __init__(self, words: dict[str, str]) -> None:
        self.words = words
        self.patterns: list[tuple[str, re.Pattern]] = []
        # a cell type called "block" is not the pattern
        self.named = {
            name: pattern
            for name, pattern in _NAMED.items()
            if not any(re.fullmatch(pattern, word) for word in words)
        }
        self.names = re.compile(rf"\b(?:{'|'.join(self.named.values())})\b")
        if not words:
            return
        names = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
        state = rf"(?P<state>(?:{names})(?![\w-]))(?: cells?\b)?"
        are = r"(?:(?:is|are|be|being|starts?|begins?|stays?)(?: out| off)?(?: as)? )?"
        others = (
            r"(?:the (?:rest|others|remainder)(?: of (?:the |all )?(?:cells|world|grid))?"
            r"|everything else|(?:all |the |every |any )*(?:other|remaining)(?: cells?| ones?)?)"
        )
        every = r"(?:(?:all|every|each)(?: of)?(?: the)? cells?|everything|all)"
        of_cells = rf"(?: (?:of )?(?:(?:the|all|its) )*(?:cells|{_WORLD})| {_ODDS}(?: of)?)?"
        self.patterns = [
            (kind, re.compile(pattern))
            for kind, pattern in (
                (
                    "sized",
                    rf"{N} ?(?:by|x) ?{N}(?: cells?)? (?:(?:{names})(?![\w-]) )?"
                    rf"(?:(?:{'|'.join(self.named.values()) or _AREA})\b|{_AREA}(?= of (?:{names})"
                    rf"(?![\w-])))(?: of (?:{names})(?![\w-])(?: cells?\b)?)?"
                    rf"(?:,? (?:{_SPOT}|{_CENTRE}))?",
                ),
                *(
                    (
                        f"piece {name}",
                        rf"(?:\b(?P<how_many>an?|another|one|1|the|single|{N}|some|several|many) )?"
                        rf"(?:(?P<state>(?:{names})(?![\w-])) )?\b(?P<name>{pattern})\b"
                        rf"(?: patterns?\b)?(?: (?:made )?(?:up )?of (?P<state2>(?:{names})"
                        rf"(?![\w-]))(?: cells?\b)?)?"
                        rf"(?P<spot>,? (?:{_SPOT}|(?P<middle>{_CENTRE})))?",
                    )
                    for name, pattern in self.named.items()
                ),
                (
                    f"piece {CELL}",
                    rf"\b(?P<one>{_ONE}(?:another )?(?:(?:single|lone) )?)(?P<name>{state})"
                    rf"(?P<spot>,? {_SPOT})",
                ),
                ("spot", _SPOT),
                ("rest", rf"\b{others},? {are}{state}"),
                (
                    "centre",
                    r"\b(?:only |just )?the (?:centre|middle|central) cell (?:is |as |being )?"
                    rf"{state}",
                ),
                (
                    "centre",
                    r"\b(?:(?:only|just|exactly) )?(?:an?|one|1) (?:(?:single|lone) )?"
                    rf"{state} {_CENTRE}",
                ),
                ("centre", rf"\b(?:single|lone) {state} {_CENTRE}"),
                ("single", rf"\b{_ONE}(?:single|lone) {state}"),
                (
                    "share",
                    rf"\b(?:{every} (?:is |are )?)?{state} (?:with|at) (?:an? )?{_ODDS}(?: of)? "
                    rf"(?P<share>{SHARE}|{DECIMAL})",
                ),
                (
                    "share",
                    rf"(?:\b(?:an? )?{_ODDS} of )?(?P<share>{SHARE}){of_cells} {are}{state}",
                ),
                (
                    "share",
                    rf"\b(?:an? )?{_ODDS} of (?P<share>{DECIMAL}){of_cells} {are}{state}",
                ),
                ("share", rf"\b{state}(?: is| are|:)? (?P<share>{SHARE})"),
                ("all", rf"\b{every} {are}{state}(?!(?:, [\w-]+)*,? or\b)"),
                (
                    "equal",
                    r"\b(?:in |with )?equal(?:ly)? (?:shares?|parts?|numbers?|amounts?|likely"
                    rf"|{_ODDS}|probabilities|chances)(?: of)?\b|\b50 ?[-/] ?50\b",
                ),
                ("seed", rf"\b(?:random )?seed(?: of| is|:)? (?P<number>{N})"),
                ("count", rf"\b(?:(?:exactly|about) )?(?P<number>{N}) {state}"),
                (
                    "random",
                    r"\b(?:(?:placed|scattered|distributed|chosen|spread|arranged) )?"
                    r"(?:(?:uniformly |completely )?at random\b|randomly\b(?: (?:placed|scattered"
                    r"|distributed|chosen|spread|arranged))?|random (?:world|grid|mix|mixture"
                    r"|states?|cells?|configuration|pattern|noise|start|soup|places|positions)\b"
                    r"(?: of)?|random\b)",
                ),
                ("empty", rf"\b(?:empty|blank) {_WORLD}\b"),
                (
                    "mention",
                    rf"\b{state}(?:(?:,? (?:and|or) |, )(?:{names})(?![\w-])(?: cells?\b)?)*",
                ),
            )
        ]

    def scan(self, text: str) -> tuple[str, list[Found]]:
        """The phrases, and the text with them blanked out."""
        found: list[Found] = []
        for kind, pattern in self.patterns:
            for match in pattern.finditer(text):
                groups = match.groupdict()
                word = groups.get("state") or groups.get("state2")
                if match[0] in ("a", "an"):
                    continue  # the article, not a state called "a"
                states = (self.words[word],) if word else ()
                if kind == "mention":
                    parts = re.split(r",? (?:and|or) |, ", match[0])
                    states = tuple(self.words[re.sub(r" cells?$", "", part)] for part in parts)
                found.append(
                    Found(
                        kind,
                        *match.span(),
                        states=states,
                        share=read_share(groups["share"]) if groups.get("share") else 0.0,
                        number=read_number(groups["number"]) if groups.get("number") else 0,
                        name=kind.partition(" ")[2],
                        many=_several(groups) or self._plural(groups),
                        spot=_spot(groups),
                        named_end=match.end("name") if "name" in groups else 0,
                        spot_start=match.start("spot") if groups.get("spot") else 0,
                    )
                )
                text = text[: match.start()] + "|" * len(match[0]) + text[match.end() :]
        kinds = {f.kind.partition(" ")[0] for f in found}
        if "mention" in kinds and not kinds & {"random", "equal"}:
            return text, []  # "start with alive cells": how many?
        return text, found

    def _plural(self, groups: dict) -> bool:
        """ "Live cells at row 5": no number, and more than one."""
        if "one" not in groups or groups["one"].strip() not in ("", "the"):
            return False
        word = groups["state"]
        ending = next((e for e in ("ies", "es", "s") if word.endswith(e)), None)
        alone = word.removesuffix("ies") + "y" if ending == "ies" else word
        singular = {alone, word.removesuffix("es"), word.removesuffix("s")} - {word}
        same = any(self.words.get(w) == self.words[word] for w in singular)
        return groups["name"].endswith(" cells") or bool(ending and same)


def _several(groups: dict) -> bool:
    count = groups.get("how_many")
    if count is None:
        return bool(re.search(r"[^s]s$", groups.get("name") or "")) and "how_many" in groups
    return count not in ("a", "an", "another", "one", "1", "the", "single")


def tell_start(world, found: list[Found], where) -> None:
    """Store the phrases of one sentence; `where(start, end)` gives their place in the text."""
    start: Start = world.start_facts
    for f in found:
        place = where(f.start, f.end)
        words = world.quote(*place)
        state = f.states[0] if f.states else None
        if f.kind == "sized":
            world.problem(
                f'"{words}": a shape in the start can not be given a size. Draw it in rows under '
                '"Start with this pattern:", or paint it with Draw in step 2.'
            )
            world.spans.append(Span(*place, PROBLEM))
            continue
        if f.kind == "spot":  # of the rows under the sentence
            start.spot = f.spot
            world.said.setdefault("start_spot", words)
            continue
        told = Told(
            f.name or CELL,
            state,
            f.spot or (Spot(centre=True) if f.kind == "centre" else None),
            f.many,
            place,
            where(f.start, f.named_end) if f.named_end else place,
            where(f.spot_start, f.end) if f.spot_start else None,
        )
        if f.kind.startswith("piece") or (f.kind == "centre" and world.start == "pieces"):
            if world.start == "centre" and start.alone:
                world.start = "pieces"
                start.pieces.append(start.alone)
            world.tell({"start": "pieces"}, *place)
            start.pieces.append(told)
            continue
        if f.kind == "centre":
            start.alone = told
        if f.kind == "rest":
            world.tell({"start_rest": state}, *place)
        elif f.kind == "seed":
            world.tell({"seed": f.number}, *place)
        elif f.kind in ("centre", "single") or (f.kind == "count" and f.number == 1):
            world.tell({"start": "centre", "start_state": state}, *place)
            start.centred |= f.kind == "centre"
        else:
            if f.kind == "random" and world.start == "centre":
                start.scattered = True  # reported by `starting_world`
                continue
            world.tell({"start": "random"}, *place)
            share = 1.0 if f.kind == "all" else f.share
            if f.kind == "count":
                start.counts.append((f.number, state, place))
                world.spans.append(Span(*place, PROBLEM))
            elif f.kind in ("share", "all"):
                if start.shares.setdefault(state, share) != share:
                    world.contradiction(f"start_{state}", *place)
                world.said.setdefault(f"start_{state}", words)
            elif f.kind == "equal":
                start.equal = place
            elif f.kind == "mention":
                start.mentioned |= dict.fromkeys(f.states, place)
            elif f.kind == "empty":
                start.empty = True


def _percent(share: float) -> str:
    return f"{share * 100:.{3 if share >= 0.01 else 2}g}%"


def _random(world, definition: dict, notice, problem) -> dict | None:
    start: Start = world.start_facts
    default, rest = definition["default_state"], world.start_rest
    names = [s["name"] for s in definition["states"]]
    others = [n for n in names if n != default]
    grid = definition["grid"]
    cells = grid["width"] * grid["height"]
    for number, state, place in start.counts:
        offers = []
        message = f'"{world.quote(*place)}": a start with an exact number of cells is not supported'
        if number < cells:
            share = _percent(number / cells)
            message += (
                f'. On a {grid["width"]} x {grid["height"]} grid write "{share} {state} cells"'
            )
            offers = [(f"Use {share} {state} cells", [(*place, f"{share} {state} cells")])]
        problem(f"{message}.", offers=offers)
    if start.counts:
        return None

    shares = dict(start.shares)
    # Every phrase must count: next to a share, others can not be guessed.
    unclear = [
        (place, f'{state} has no share. Write, for example, "10% {state}"')
        for state, place in start.mentioned.items()
        if shares and state != default and state not in shares
    ]
    if start.equal and (shares or start.empty):
        unclear.append((start.equal, "equal shares do not go with the rest of the start"))
    for place, why in unclear:
        problem(f'"{world.quote(*place)}": {why}.')
        world.spans.append(Span(*place, PROBLEM))
    if unclear:
        return None

    if not shares and start.equal:
        chosen = list(start.mentioned) or names
        shares = dict.fromkeys(chosen, 1 / len(chosen))
    elif not shares and (start.mentioned or not start.empty):
        chosen = [n for n in names if n != default and n in start.mentioned] or others
        shares = usual_shares(chosen)
        told = ", ".join(f"{_percent(share)} {name}" for name, share in shares.items())
        notice(f"No shares given for the start: using {told}.")
    total = sum(shares.values())
    if total > 1 + 1e-9:
        problem(f"The shares of the start add up to {_percent(total)}, more than all cells.")
        return None
    left = 1 - total
    if left > 1e-9:
        missing = [n for n in others if n not in shares]
        if rest is not None:
            shares[rest] = shares.get(rest, 0) + left
        elif default not in shares:
            notice(f"The other cells start {default}.")
        elif len(missing) == 1:
            shares[missing[0]] = left
            notice(f"The other cells start {missing[0]}.")
        else:
            problem(
                f"The start says what {_percent(total)} of the cells are. Say what the rest are."
            )
            return None
    probabilities = {n: round(s, 6) for n, s in shares.items() if n != default and s}
    seed = 1 if world.seed is None else world.seed
    return {"kind": "random", "probabilities": probabilities, "seed": seed}


def _pattern(world, definition: dict, notice, problem) -> dict | None:
    own = world.known is not None and world.states is None
    typed = pattern_symbols(definition["states"], definition["default_state"], own)
    rows = ["".join(row.split()) for row in world.start_rows]
    unknown = sorted({c for row in rows for c in row} - set(typed))
    if unknown:
        names = [s["name"] for s in definition["states"]]
        use = {name: symbol for symbol, name in reversed(typed.items())}
        if len(use) == 2 and {".", "#"} <= set(typed):
            use = {typed["."]: ".", typed["#"]: "#"}
        told = ", ".join(f"{use[name]} for {name}" for name in names if name in use)
        problem(f"The pattern uses {' '.join(unknown)}, which is no cell type. Use {told}.")
        return None
    symbol = {s["name"]: s["symbol"] for s in definition["states"]}
    if world.start_facts.spot and len({len(row) for row in rows}) == 1:
        shape = len(rows[0]), len(rows)
        words = world.said["start_spot"]
        corner = _corner(words, shape, world.start_facts.spot, definition, problem, None)
        if corner is None:
            return None
        cells = {
            (corner[0] + r, corner[1] + c): typed[symbol_typed]
            for r, row in enumerate(rows)
            for c, symbol_typed in enumerate(row)
        }
        notice(f"The other cells start {_default(definition)}.")
        return _drawing(cells, definition)
    text = "\n".join("".join(symbol[typed[c]] for c in row) for row in rows)
    notice(f"The pattern is placed in the centre; the other cells start {_default(definition)}.")
    return {"kind": "text", "text": text}


def _drawing(cells: dict[tuple[int, int], str], definition: dict) -> dict:
    """The whole grid as text, like a world painted with Draw."""
    grid, symbol = definition["grid"], {s["name"]: s["symbol"] for s in definition["states"]}
    rows = [[symbol[_default(definition)]] * grid["width"] for _ in range(grid["height"])]
    for (row, column), state in cells.items():
        rows[row][column] = symbol[state]
    return {"kind": "text", "text": "\n".join("".join(row) for row in rows)}


def _corner(
    words: str, size: tuple[int, int], spot: Spot, definition: dict, problem, place
) -> tuple[int, int] | None:
    """Where (from 0) the top-left cell of something `size` = (width, height) cells big goes."""
    width, height = size
    grid = definition["grid"]
    down, across = grid["height"] - height, grid["width"] - width  # the last row and column it fits
    if down < 0 or across < 0:
        problem(
            f'"{words}" is {width} x {height} cells, but the grid is only {grid["width"]} x '
            f"{grid['height']}."
        )
        return None
    if spot.centre:
        return centred(grid["height"], height), centred(grid["width"], width)
    if spot.corner:
        side, hand = spot.corner
        return down if side == "bottom" else 0, across if hand == "right" else 0
    row, column = spot.row, spot.column
    if spot.pair:
        row, column = spot.pair
        if row != column:
            offers = [
                (f"Row {r}, column {c}", [(*place, f" at row {r}, column {c}")])
                for r, c in (spot.pair, spot.pair[::-1])
                if place
            ]
            problem(f'"{words}": which number is the row?', offers=offers)
            return None
    if row is None and grid["height"] == 1:
        row = 1
    if row is None or column is None:
        missing = "row" if row is None else "column"
        problem(f'"{words}": say the {missing} too, for example "at row 5, column 5".')
        return None
    if not (1 <= row <= down + 1 and 1 <= column <= across + 1):
        what = "It" if width == height == 1 else f"Its {width} x {height} cells"
        does = "does" if width == height == 1 else "do"
        problem(
            f'"{words}": {what[0].lower() + what[1:]} {does} not fit there. On a {grid["width"]} x '
            f"{grid['height']} grid the row can be 1 to {down + 1} and the "
            f"column 1 to {across + 1}."
        )
        return None
    return row - 1, column - 1


def pattern_note(world, a: Automaton) -> str | None:
    """What to know about a named pattern when the rules are not the ones it is known from."""
    names = list(dict.fromkeys(t.name for t in world.start_facts.pieces if t.name != CELL))
    if world.start != "pieces" or not names or _is_life(a):
        return None
    does = "is a pattern" if len(names) == 1 else "are patterns"
    may = "it may" if len(names) == 1 else "they may"
    return (
        f"The {' and the '.join(names)} {does} of the Game of Life: with these rules {may} behave "
        "differently."
    )


def _is_life(a: Automaton) -> bool:
    """Whether the rules, however they are written, are B3/S23 for the 8 surrounding cells."""
    hood = a.neighborhood
    if len(a.states) != 2 or (hood.type, hood.radius) != ("moore", 1) or needs_rng(a):
        return False
    # one 3 x 3 tile for each state of the middle cell and number of living neighbours; the middle
    # cells are far enough from each other and from the edges
    around = [0, 1, 2, 3, 5, 6, 7, 8]
    tiles = np.zeros((18, 3, 3), dtype=np.uint8)
    for i, tile in enumerate(tiles):
        tile.flat[around[: i % 9]] = 1
        tile[1, 1] = i // 9
    expected = [int(n == 3 or (n == 2 and own)) for own in (0, 1) for n in range(9)]
    dead = a.state_names.index(a.default_state)
    after = step(a, np.hstack(tiles ^ dead).astype(np.uint8))
    return [int(v) ^ dead for v in after[1, 1::3]] == expected


def _pieces(world, definition: dict, notice, problem) -> dict | None:
    """Known patterns and cells, each in its place."""
    default = _default(definition)
    others = [s["name"] for s in definition["states"] if s["name"] != default]
    told: list[Told] = []
    for t in sorted(world.start_facts.pieces, key=lambda t: t.place):
        said_before = [(o.name, o.state, o.spot) for o in told]
        if t.spot is None or (t.name, t.state, t.spot) not in said_before:
            told.append(t)
    placed: list[Piece] = []
    for t in told:
        words, name = world.quote(*t.place), t.name
        state = t.state or (others[0] if len(others) == 1 else None)
        if t.many and name == CELL:
            problem(
                f'"{words}": say how many cells and where each one goes, for example "one '
                f'{state or "alive"} cell at row 5, column 5".'
            )
        elif t.many:
            problem(
                f'"{words}": say where each one goes, for example "a {name} at row 2, column 2 and '
                f'a {name} at row 12, column 12".'
            )
        elif state is None:
            end = t.named[1]
            offers = [(f"Of {s} cells", [(end, end, f" of {s} cells")]) for s in others]
            problem(f'"{words}": which cell type is it made of?', offers=offers)
            if t.spot and t.spot.pair:  # both questions at once, or no answer would help
                size = SHAPES[name].width, SHAPES[name].height
                _corner(words, size, t.spot, definition, problem, t.spot_place)
        elif state == default:
            problem(f'"{words}": all other cells are {default} too, so it would not be there.')
        elif t.spot is None and len(told) > 1:
            problem(f'"{words}": say where it goes, for example "at row 5, column 5".')
        else:
            shape, spot = SHAPES[name], t.spot or Spot(centre=True)
            corner = _corner(
                words, (shape.width, shape.height), spot, definition, problem, t.spot_place
            )
            if corner is not None:
                placed.append(Piece(name, state, *corner))
                if t.spot is None:
                    notice(f"No place given for the {name}: it is in the centre.")
                continue
        world.spans.append(Span(*t.place, PROBLEM))
    if len(placed) < len(told):
        return None
    cells: dict[tuple[int, int], str] = {}
    owner: dict[tuple[int, int], Told] = {}
    for t, piece in zip(told, placed, strict=True):
        if under := next((owner[cell] for cell in piece.cells() if cell in owner), None):
            words = f'"{world.quote(*t.place)}" and "{world.quote(*under.place)}"'
            problem(f"{words} overlap: move one of them.")
            world.spans += [Span(*t.place, PROBLEM), Span(*under.place, PROBLEM)]
            return None
        owner |= dict.fromkeys(piece.cells(), t)
        cells |= dict.fromkeys(piece.cells(), piece.state)
    notice(f"The other cells start {default}.")
    return _drawing(cells, definition)


def _default(definition: dict) -> str:
    return definition["default_state"]


def starting_world(world, definition: dict, notice, problem) -> dict | None:
    """The `initial_world` that was described; None when nothing was said or it makes no sense.
    `notice` reports what was filled in, `problem` what can not be done."""
    default = _default(definition)
    kind = world.start
    if kind is None and world.start_rest is not None:
        kind = "random"
        world.start_facts.shares[world.start_rest] = 1.0
    if kind is None and world.seed is not None:
        suggested = definition.get("initial_world", {})
        if suggested.get("kind") == "random":
            return {**suggested, "seed": world.seed}
        kind = "random"
    if kind is None:
        return None
    if kind == "random":
        return _random(world, definition, notice, problem)
    if world.start_rest not in (None, default):
        problem(
            f'"{world.said["start_rest"]}": around a cell or pattern all cells are '
            f"{default}, the default state."
        )
        return None
    if kind == "pieces":
        return _pieces(world, definition, notice, problem)
    if kind == "pattern":
        return _pattern(world, definition, notice, problem)
    if world.start_facts.scattered:
        problem(
            f'"{world.said["start"]}": a single cell can only start in the centre, not at random.'
        )
        return None
    if not world.start_facts.centred:
        notice(f"The {world.start_state} cell of the start is placed in the centre.")
    if world.start_rest is None:
        notice(f"The other cells start {default}.")
    return {"kind": "centre", "state": world.start_state}
