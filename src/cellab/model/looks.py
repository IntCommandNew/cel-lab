"""Symbols and colours for states that were declared without them (Build form, parser)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from cellab.model.definition import Automaton, State

# Colours given to new states, in order (stain palette, see docs/DESIGN.md section 11).
STATE_COLORS = ["#F3F5F8", "#2E2A5C", "#D9467A", "#E8A33A", "#4F9D69", "#8E86C9", "#7A8094"]
SYMBOLS = ".#*o+x@%&=~^"
_VISIBLE = "".join(map(chr, range(ord("!"), ord("~") + 1)))  # when those are used up


def fill_looks(states: list[dict]) -> list[dict]:
    """The states with every missing symbol and colour filled in: the symbol is the name's first
    character, or a free one from `SYMBOLS`."""
    states = [{**s, "symbol": s.get("symbol", ""), "color": s.get("color", "")} for s in states]
    used = {s["symbol"] for s in states if s["symbol"]}
    for i, state in enumerate(states):
        if not state["symbol"]:
            candidates = [state["name"][:1], *SYMBOLS, *_VISIBLE]
            free = next((c for c in candidates if c and c not in used and "!" <= c <= "~"), "")
            state["symbol"] = free
            used.add(free)
        if not state["color"]:
            state["color"] = STATE_COLORS[i % len(STATE_COLORS)]
    return states


def pattern_symbols(states: list[dict], default: str, own: bool = False) -> dict[str, str]:
    """What can be typed in a pattern drawn in a description -> the state it means. `own`: people
    know the states' own symbols (a known automaton)."""
    names = [s["name"] for s in states]
    typed = {s["symbol"]: s["name"] for s in states} if own else {}
    for name in names:
        if sum(n[0] == name[0] for n in names) == 1:
            typed.setdefault(name[0], name)
            typed.setdefault(name[0].upper(), name)
    typed.setdefault(".", default)
    if len(names) == 2:
        other = next(n for n in names if n != default)
        for symbol, name in (("#", other), ("0", default), ("1", other)):
            typed.setdefault(symbol, name)
    for s in states:
        if s["name"] not in typed.values():  # its own symbol, or a free one if that is taken
            free = (c for c in (s["symbol"], *SYMBOLS, *_VISIBLE) if c and c not in typed)
            if symbol := next(free, None):
                typed[symbol] = s["name"]
    return typed


Looks = dict[str, tuple[str, str]]  # state name in lower case -> (symbol, colour)


def looks_of(a: Automaton, key: Callable[[str], str] = str.lower) -> Looks:
    """`key` turns a state's name into the one it will be looked up by."""
    return {key(s.name): (s.symbol, s.color) for s in a.states}


def with_looks(a: Automaton, looks: Looks) -> Automaton:
    """The automaton with these symbols and colours for the states it has; the others keep theirs
    unless one of these has it now."""
    kept = {s.name: looks[s.name.lower()] for s in a.states if s.name.lower() in looks}
    symbols = {symbol for symbol, _ in kept.values()}
    colors = {color for _, color in kept.values()}
    states = []
    for s in a.states:
        symbol, color = kept.get(s.name, (s.symbol, s.color))
        if s.name not in kept:
            if symbol in symbols:
                taken = symbols | {other.symbol for other in a.states}
                symbol = next((c for c in SYMBOLS + _VISIBLE if c not in taken), symbol)
            if color in colors:
                color = next((c for c in STATE_COLORS if c not in colors), color)
            symbols.add(symbol)
            colors.add(color)
        states.append(State(s.name, symbol, color))
    if len({s.symbol for s in states}) < len(states):  # no free symbol was left
        return a
    world = a.initial_world
    if world is not None and world.kind == "text":  # drawn with the symbols
        new = {old.symbol: s.symbol for old, s in zip(a.states, states, strict=True)}
        world = replace(world, text="".join(new.get(c, c) for c in world.text))
    return replace(a, states=tuple(states), initial_world=world)
