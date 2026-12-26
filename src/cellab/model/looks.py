"""Symbols and colours for states that were declared without them (Build form, parser)."""

from __future__ import annotations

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
        if s["name"] not in typed.values():
            typed.setdefault(s["symbol"], s["name"])
    return typed
