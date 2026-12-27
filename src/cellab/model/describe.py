"""Plain-English rendering of a definition, so people can check what will be simulated.

`describe` is a summary for people. `to_english` is the canonical English: full sentences the
parser reads back into the same automaton (`cellab.nlp.in_english` checks that it does).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from decimal import Decimal

from cellab.model.definition import (
    AllOf,
    Always,
    AnyOf,
    Automaton,
    Condition,
    Count,
    ElementaryRule,
    Not,
    Rule,
)
from cellab.model.looks import fill_looks, pattern_symbols
from cellab.model.patterns import CELL, Piece, drawn_rows, pieces_in, start_cells

_OPPOSITE = {"eq": "ne", "lt": "ge", "gt": "le", "in": "not_in"}
_OPPOSITE |= {op: other for other, op in _OPPOSITE.items()}


def _join(words: list[str], last: str = "or") -> str:
    if len(words) <= 1:
        return "".join(words)
    return f"{', '.join(words[:-1])} {last} {words[-1]}"


def _article(word: str) -> str:
    word = word.lower()
    return "an" if word[:1] in "aeiou" and word.split(" ")[0] != "one" else "a"


def _decimal(value: float) -> str:
    """At most six significant digits, never as "1e-05"."""
    return format(Decimal(f"{value:.6g}"), "f")


def _numbers(values: tuple[int, ...] | list[int]) -> str:
    return _join([str(v) for v in values])


def _outside_phrase(values: list[int], noun) -> str:
    """Phrase for counts NOT in `values`; a consecutive run reads as a range."""
    low, high = values[0], values[-1]
    if len(values) == 1 or high - low + 1 != len(values):  # single value or gaps
        return f"a number of {noun()} other than {_numbers(values)}"
    if low <= 0:
        return f"more than {high} {noun(high)}"
    return f"fewer than {low} or more than {high} {noun()}"


def _count_phrase(cond: Count) -> str:
    """'exactly 3 alive neighbours' etc."""
    states = _join(list(cond.states))
    value = cond.value

    def noun(n: int | None = None) -> str:
        return f"{states} neighbour" + ("" if n == 1 else "s")

    match cond.op:
        case "eq":
            return f"exactly {value} {noun(value)}"
        case "ne":
            return f"a number of {noun()} other than {value}"
        case "lt":
            return f"fewer than {value} {noun()}"
        case "le":
            return f"at most {value} {noun(value)}"
        case "gt":
            return f"more than {value} {noun(value)}"
        case "ge":
            return f"at least {value} {noun(value)}"
        case "in":
            return f"exactly {_numbers(value)} {noun()}"
        case "not_in":
            return _outside_phrase(sorted(set(value)), noun)
        case _:  # between
            low, high = value
            return f"between {low} and {high} {noun()}"


def _opposite(cond: Condition) -> Condition:
    if isinstance(cond, Not):
        return cond.item
    if isinstance(cond, AllOf | AnyOf):
        other = AnyOf if isinstance(cond, AllOf) else AllOf
        return other(tuple(_opposite(c) for c in cond.items))
    if isinstance(cond, Count):
        if cond.op == "between":
            low, high = cond.value
            return replace(cond, op="not_in", value=tuple(range(low, high + 1)))
        if (cond.op, cond.value) in (("ge", 1), ("gt", 0)):
            return replace(cond, op="eq", value=0)
        if (cond.op, cond.value) in (("eq", 0), ("le", 0)):
            return replace(cond, op="ge", value=1)
        return replace(cond, op=_OPPOSITE[cond.op])
    return Not(cond)


def simplified(cond: Condition) -> Condition:
    """The same condition without "not" and without "and" directly inside "and" (or "or")."""
    if isinstance(cond, Not) and not isinstance(cond.item, Always):
        return simplified(_opposite(cond.item))
    if not isinstance(cond, AllOf | AnyOf):
        return cond
    kind, items = type(cond), []
    for item in map(simplified, cond.items):
        items += item.items if isinstance(item, kind) else [item]
    return items[0] if len(items) == 1 else kind(tuple(items))


def is_mixed(cond: Condition) -> bool:
    """Whether "and" and "or" are both needed to say it."""
    cond = simplified(cond)
    return isinstance(cond, AllOf | AnyOf) and any(isinstance(c, AllOf | AnyOf) for c in cond.items)


def describe_condition(cond: Condition) -> str:
    """Phrase that completes 'if ...'."""
    cond = simplified(cond)
    if isinstance(cond, Always):
        return "always"
    if isinstance(cond, Count):
        return f"it has {_count_phrase(cond)}"
    if isinstance(cond, Not):
        return f"it is not true that {describe_condition(cond.item)}"
    joiner = "and" if isinstance(cond, AllOf) else "or"
    return f" {joiner} ".join(
        f"({describe_condition(c)})" if isinstance(c, AllOf | AnyOf) else describe_condition(c)
        for c in cond.items
    )


def describe_rule(rule: Rule | ElementaryRule) -> str:
    if isinstance(rule, ElementaryRule):
        return (
            f"Elementary rule {rule.code}: each cell's next state depends on its own state and "
            "the states of its left and right neighbours."
        )
    if rule.from_states is None:
        subject = "Any cell"
    else:
        names = _join(list(rule.from_states))
        subject = f"{_article(names).capitalize()} {names} cell"
    if isinstance(rule.when, Always) and rule.probability is not None:
        return f"{subject} becomes {rule.to} with probability {_decimal(rule.probability)}."
    if isinstance(rule.when, Always):
        text = f"{subject} always becomes {rule.to}"
    else:
        text = f"{subject} becomes {rule.to} if {describe_condition(rule.when)}"
    if rule.probability is not None:
        text += f", with probability {_decimal(rule.probability)}"
    return text + "."


def describe_grid(a: Automaton) -> str:
    size = f"{a.grid.width} x {a.grid.height}"
    if a.grid.boundary == "wrap":
        return f"{size}, edges wrap around"
    return f"{size}, cells outside the grid count as {a.grid.fixed_state}"


def describe_neighborhood(a: Automaton) -> str:
    nb = a.neighborhood
    if nb.type == "elementary":
        return "the left and right cell"
    reach = "" if nb.radius == 1 else f" within distance {nb.radius}"
    if nb.type == "moore":
        return f"the {nb.size} surrounding cells{reach}"
    return f"the {nb.size} cells above, below, left and right{reach}"


def describe(a: Automaton) -> str:
    lines = [a.name]
    if a.description:
        lines.append(a.description)
    states = ", ".join(f"{s.name} ({s.symbol})" for s in a.states)
    lines += [
        f"Grid: {describe_grid(a)}",
        f"States: {states}; empty cells are {a.default_state}",
        f"Neighbours: {describe_neighborhood(a)}",
        "Rules, checked in order (a cell no rule applies to keeps its state):",
    ]
    lines += [f"  {i}. {describe_rule(r)}" for i, r in enumerate(a.rules, 1)]
    if a.initial_world is not None:
        lines.append(f"Suggested start: {describe_initial_world(a)}")
    return "\n".join(lines)


def _cropped(a: Automaton) -> tuple[list[str], str]:
    """The rows of the starting world and "" for a pattern in the centre. Of a drawing of the whole
    grid only the part with something in it, and where that is."""
    rows = drawn_rows(a)
    if (len(rows[0]), len(rows)) != (a.grid.width, a.grid.height) or not (cells := start_cells(a)):
        return rows, ""
    top, bottom = min(r for r, _ in cells), max(r for r, _ in cells)
    left, right = min(c for _, c in cells), max(c for _, c in cells)
    drawn = [row[left : right + 1] for row in rows[top : bottom + 1]]
    return drawn, f" at row {top + 1}, column {left + 1}"


def _piece(a: Automaton, piece: Piece) -> str:
    """ "a glider at row 5, column 5", with its cell type where there is a choice."""
    if piece.name == CELL:
        words = f"one {piece.state} cell"
    else:
        an = "an" if piece.name.startswith("R-") else _article(piece.name)
        of = f" of {piece.state} cells" if len(a.states) > 2 else ""
        words = f"{an} {piece.name}{of}"
    return f"{words} at row {piece.top + 1}, column {piece.left + 1}"


def describe_initial_world(a: Automaton) -> str:
    world = a.initial_world
    if world.kind == "centre":
        return f"one {world.state} cell in the centre"
    if world.kind == "text":
        rest, (rows, spot) = f"the rest {a.default_state}", _cropped(a)
        if not spot:
            return f"a {len(rows[0])} x {len(rows)} pattern in the centre, {rest}"
        if pieces := pieces_in(start_cells(a)):
            return f"{_join([_piece(a, p) for p in pieces], 'and')}, {rest}"
        return f"a {len(rows[0])} x {len(rows)} pattern{spot}, {rest}"
    shares = [f"{_decimal(share * 100)}% {name}" for name, share in world.probabilities if share]
    return (
        f"random, {_join(shares, 'and')} (seed {world.seed}), the rest {a.default_state}"
        if shares
        else f"every cell {a.default_state}"
    )


# --- Canonical English ----------------------------------------------------------------------


def _within(cond: Condition, size: int) -> Condition:
    """The simplified condition without counts above `size`: with 8 neighbours "fewer than 7 or
    more than 8" is "fewer than 7"."""
    if isinstance(cond, AllOf | AnyOf):
        return type(cond)(tuple(_within(c, size) for c in cond.items))
    if not isinstance(cond, Count) or cond.op not in ("in", "not_in"):
        return cond
    values = tuple(sorted({v for v in cond.value if v <= size}))
    if not values:
        return cond
    if cond.op == "not_in" and values[0] > 0 and values == tuple(range(values[0], size + 1)):
        return replace(cond, op="lt", value=values[0])
    return replace(cond, value=values)


def _reachable(a: Automaton) -> list[Rule]:
    """The rules without the states an earlier rule always decides, and without staying as it is
    where no later rule would change the cell."""
    decided: set[str] = set()
    result = []
    for rule in a.rules:
        when = _within(simplified(rule.when), a.neighborhood.size)
        states = [s for s in rule.from_states or a.state_names if s not in decided]
        if isinstance(when, Always) and rule.probability is None:
            decided.update(states)
        every = rule.from_states is None and len(states) == len(a.states)
        sources = None if every else tuple(states)
        result.append(replace(rule, when=when, from_states=sources))
    changed_later: set[str] = set()
    for i, rule in reversed(list(enumerate(result))):
        if rule.from_states is None:
            changed_later.update(a.state_names)
            continue
        states = [s for s in rule.from_states if s != rule.to or s in changed_later]
        changed_later.update(states)
        result[i] = replace(rule, from_states=tuple(states))
    return [rule for rule in result if rule.from_states != ()]


def _written_rules(a: Automaton) -> list[Rule]:
    """The rules with their chances as a reader understands them. Rules are tried in order, so of
    two chances under one condition the second is stored as a share of the cells the first one
    left; in a text both are shares of all cells."""
    left: dict[tuple, float] = defaultdict(lambda: 1.0)  # (state, condition) -> not yet changed
    written = []
    for rule in _reachable(a):
        if rule.probability is None:
            written.append(rule)
            continue
        groups: dict[float, list[str]] = {}
        for state in rule.from_states or a.state_names:
            key = (state, rule.when)
            groups.setdefault(left[key], []).append(state)
            if state != rule.to:
                left[key] *= 1 - rule.probability
        for share, states in groups.items():
            sources = rule.from_states if len(groups) == 1 else tuple(states)
            if share:  # else no cell is left for this rule
                chance = rule.probability * share
                written.append(replace(rule, from_states=sources, probability=chance))
    return written


def _start_sentence(a: Automaton, names: list[str]) -> str:
    world = a.initial_world
    if world.kind == "centre":
        return f"Start with one {world.state} cell in the centre."
    if world.kind == "random":
        shares = [
            f"{_decimal(share * 100)}% {name}"
            for name, share in world.probabilities
            if share and name != a.default_state
        ]
        if not shares:
            return f"Start with 100% {a.default_state} cells, seed {world.seed}."
        return f"Start with {_join(shares, 'and')} cells at random, seed {world.seed}."
    rows, spot = _cropped(a)
    if spot and (pieces := pieces_in(start_cells(a))):
        named = " ".join(p.name.lower() for p in pieces if p.name != CELL)
        if not any(name.lower() in named for name in names):  # a cell type called "glider"
            return f"Start with {_join([_piece(a, p) for p in pieces], 'and')}."
    # The text has no symbols of its own: use the ones a pattern in a description can have.
    states = fill_looks([{"name": name.lower()} for name in names])
    typed = pattern_symbols(states, a.default_state.lower())
    symbol_of = {name: symbol for symbol, name in reversed(typed.items())}
    symbol_of[a.default_state.lower()] = "."
    if len(names) == 2:
        symbol_of[next(n for n in names if n != a.default_state).lower()] = "#"
    meant = {s.symbol: symbol_of.get(s.name.lower(), "?") for s in a.states}
    return f"Start with this pattern{spot}:\n" + "\n".join(
        "".join(meant[c] for c in row) for row in rows
    )


def to_english(a: Automaton, name: bool = True) -> str:
    """The automaton in sentences the parser knows. Not every automaton can be said in them:
    `cellab.nlp.in_english` tells whether the text means the same."""
    names = [a.default_state, *(n for n in a.state_names if n != a.default_state)]
    one_word = all(len(n.split()) == 1 for n in names)
    lines = [f"Call it {a.name}."] if name else []
    lines += [
        f"Cells are {_join(names)}."
        if one_word
        else f"There are {len(names)} cell types: {_join(names, 'and')}.",
        f"The grid is {describe_grid(a)}.",
        f"Neighbours are {describe_neighborhood(a)}.",
    ]
    if a.is_elementary:
        lines.append(f"Rule {a.rules[0].code}.")
    else:
        lines += [describe_rule(rule) for rule in _written_rules(a)]
    if a.initial_world is not None:
        lines.append(_start_sentence(a, names))
    return "\n".join(lines)
