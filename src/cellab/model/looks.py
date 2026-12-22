"""Symbols and colours for states that were declared without them (Build form, parser)."""

from __future__ import annotations

# Colours given to new states, in order (stain palette, see docs/DESIGN.md section 11).
STATE_COLORS = ["#F3F5F8", "#2E2A5C", "#D9467A", "#E8A33A", "#4F9D69", "#8E86C9", "#7A8094"]
SYMBOLS = ".#*o+x@%&=~^"


def fill_looks(states: list[dict]) -> list[dict]:
    """The states with every missing symbol and colour filled in: the symbol is the name's first
    character, or a free one from `SYMBOLS`."""
    states = [{**s, "symbol": s.get("symbol", ""), "color": s.get("color", "")} for s in states]
    used = {s["symbol"] for s in states if s["symbol"]}
    for i, state in enumerate(states):
        if not state["symbol"]:
            candidates = [state["name"][:1], *SYMBOLS]
            free = next((c for c in candidates if c and c not in used and "!" <= c <= "~"), "")
            state["symbol"] = free
            used.add(free)
        if not state["color"]:
            state["color"] = STATE_COLORS[i % len(STATE_COLORS)]
    return states
