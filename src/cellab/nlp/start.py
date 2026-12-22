"""The starting world: "start with 20% alive cells at random", "one alive cell in the centre", or
a pattern drawn as rows of symbols.

`StartReader` finds the phrases of a sentence; `starting_world` turns what all sentences said into
the definition's `initial_world`, once the default state and the grid are known.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from cellab.engine import usual_shares
from cellab.nlp.result import PROBLEM, Span
from cellab.nlp.words import NUMBER, read_number

N = NUMBER
_WORLD = r"(?:world|grid|board|row|simulation|automaton|map)"
_BEGIN = (
    r"(?:in the beginning|at the (?:start|beginning)|at first|to begin with|(?:in|at) generation 0)"
)
# Words that make a sentence one about the starting world.
START_CUE = re.compile(
    rf"\b(?:starts?|starting|begins?|beginning|initial(?:ly)?|{_BEGIN}|seed"
    rf"|first (?:generation|world)|fill (?:the|a) {_WORLD})\b"
)
_FILLER_WORDS = """
    start starts starting begin begins beginning initial initially first generation 0 fill off
    out as from there contains contain consists simulation state configuration pattern but only
    just exactly placed being filled this following below shown use using mix mixture soup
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
_DECIMAL = r"(?<![\d.])\d*\.?\d+"
_PERCENT = rf"(?:(?:{_DECIMAL}|{N}) ?(?:%|percent\b|per cent\b))"
_SHARE = rf"(?:{_PERCENT}|\b(?:{'|'.join(_SHARE_WORDS)})\b|{N} (?:in|out of) (?:every )?{N})"
_ODDS = r"(?:probability|chance|density|share)"
_CENTRE = (
    r"(?:in|at) (?:the )?(?:exact |very )?(?:centre|middle)(?: cell)?"
    rf"(?: of (?:the|a) {_WORLD})?\b"
)
_ONE = r"(?:(?:only|just|exactly) )?(?:(?:an?|one|1|the) )?"


def _read_share(text: str) -> float:
    if text in _SHARE_WORDS:
        return _SHARE_WORDS[text]
    if match := re.fullmatch(rf"({N}) (?:in|out of) (?:every )?({N})", text):
        part, whole = (read_number(n) for n in match.groups())
        return part / whole if whole else 2.0  # more than everything: reported as such
    number = re.sub(r" ?(?:%|percent|per cent)$", "", text)
    if re.fullmatch(r"\d*\.?\d+", number):
        return float(number) / (1 if number == text else 100)
    return read_number(number) / 100


@dataclass
class Start:
    """What the sentences said; combined by `starting_world`."""

    shares: dict[str, float] = field(default_factory=dict)
    mentioned: dict[str, tuple[int, int]] = field(default_factory=dict)  # no share -> its place
    equal: tuple[int, int] | None = None  # place of "equal shares"
    empty: bool = False  # "an empty grid"
    counts: list[tuple[int, str, str]] = field(default_factory=list)  # (number, state, words)
    centred: bool = False  # the place of the single cell was said
    scattered: bool = False  # "at random" was said


@dataclass(frozen=True)
class Found:
    """One phrase of a sentence: where it is and what it says."""

    kind: str
    start: int
    end: int
    states: tuple[str, ...] = ()
    share: float = 0.0
    number: int = 0


class StartReader:
    def __init__(self, words: dict[str, str]) -> None:
        self.words = words
        self.patterns: list[tuple[str, re.Pattern]] = []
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
                    rf"(?P<share>{_SHARE}|{_DECIMAL})",
                ),
                (
                    "share",
                    rf"(?:\b(?:an? )?{_ODDS} of )?(?P<share>{_SHARE}){of_cells} {are}{state}",
                ),
                (
                    "share",
                    rf"\b(?:an? )?{_ODDS} of (?P<share>{_DECIMAL}){of_cells} {are}{state}",
                ),
                ("share", rf"\b{state}(?: is| are|:)? (?P<share>{_SHARE})"),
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
                word = groups.get("state")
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
                        share=_read_share(groups["share"]) if groups.get("share") else 0.0,
                        number=read_number(groups["number"]) if groups.get("number") else 0,
                    )
                )
                text = text[: match.start()] + "|" * len(match[0]) + text[match.end() :]
        kinds = {f.kind for f in found}
        if "mention" in kinds and not kinds & {"random", "equal"}:
            return text, []  # "start with alive cells": how many?
        return text, found


def tell_start(world, found: list[Found], where) -> None:
    """Store the phrases of one sentence; `where(start, end)` gives their place in the text."""
    start: Start = world.start_facts
    for f in found:
        place = where(f.start, f.end)
        words = world.quote(*place)
        state = f.states[0] if f.states else None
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
                start.counts.append((f.number, state, words))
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
    for number, state, words in start.counts:
        message = f'"{words}": a start with an exact number of cells is not supported'
        if number < cells:
            share = _percent(number / cells)
            message += (
                f'. On a {grid["width"]} x {grid["height"]} grid write "{share} {state} cells"'
            )
        problem(f"{message}.")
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


def _symbols(definition: dict, known: bool) -> dict[str, str]:
    """What can be typed in a drawn pattern -> the state it means."""
    default = definition["default_state"]
    names = [s["name"] for s in definition["states"]]
    typed = {s["symbol"]: s["name"] for s in definition["states"]} if known else {}
    for name in names:
        if sum(n[0] == name[0] for n in names) == 1:
            typed.setdefault(name[0], name)
            typed.setdefault(name[0].upper(), name)
    typed.setdefault(".", default)
    if len(names) == 2:
        other = next(n for n in names if n != default)
        for symbol, name in (("#", other), ("0", default), ("1", other)):
            typed.setdefault(symbol, name)
    for s in definition["states"]:
        if s["name"] not in typed.values():
            typed.setdefault(s["symbol"], s["name"])
    return typed


def _pattern(world, definition: dict, notice, problem) -> dict | None:
    typed = _symbols(definition, world.known is not None and world.states is None)
    rows = ["".join(row.split()) for row in world.start_rows]
    unknown = sorted({c for row in rows for c in row} - set(typed))
    if unknown:
        names = [s["name"] for s in definition["states"]]
        use = {name: symbol for symbol, name in reversed(typed.items())}
        if len(use) == 2 and {".", "#"} <= set(typed):
            use = {typed["."]: ".", typed["#"]: "#"}
        told = ", ".join(f"{symbol} for {name}" for name, symbol in ((n, use[n]) for n in names))
        problem(f"The pattern uses {' '.join(unknown)}, which is no cell type. Use {told}.")
        return None
    symbol = {s["name"]: s["symbol"] for s in definition["states"]}
    text = "\n".join("".join(symbol[typed[c]] for c in row) for row in rows)
    notice(f"The pattern is placed in the centre; the other cells start {_default(definition)}.")
    return {"kind": "text", "text": text}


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
            f'"{world.said["start_rest"]}": around a cell or pattern in the centre all cells are '
            f"{default}, the default state."
        )
        return None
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
