"""An automaton in English, checked: the parser must read the text back as the same automaton.

The sentences can not say everything the JSON form can, so the text is only given out after
comparing. Colours, symbols, the free description and the spelling of names ("Gray", "grey") are
not part of it.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, replace

from cellab.model import (
    AllOf,
    Always,
    AnyOf,
    Automaton,
    Condition,
    Count,
    Not,
    Rule,
    describe_rule,
    to_english,
)
from cellab.model.describe import is_mixed, simplified
from cellab.model.patterns import start_cells
from cellab.nlp.normalize import normal_name
from cellab.nlp.parser import parse

MAX_COMBINATIONS = 5_000  # of neighbour counts per state; beyond it rules must be written alike


@dataclass(frozen=True)
class English:
    """The text, or why there is none."""

    text: str | None
    reason: str = ""


def in_english(a: Automaton) -> English:
    if len(a.states) == 1:
        return English(None, "A description needs at least two cell types.")
    for rule in a.rules:
        if isinstance(rule, Rule) and is_mixed(rule.when):
            reason = 'mixes "and" and "or", which has two meanings in a sentence.'
            return English(None, f'"{describe_rule(rule)}" {reason}')
    reason = ""
    # "Blinky, radius 2" is only a name in quotes; some can not be said at all ("Life. Again")
    for name in (a.name, f'"{a.name}"', None):
        text = to_english(replace(a, name=name or a.name), name is not None)
        result = parse(text)
        if result.automaton is None:
            quoted = result.quote(result.unread[0]) if result.unread else ""
            message = f'"{quoted}" can not be read back.' if quoted else result.errors[0].message
            reason = message
            continue
        reason = difference(a, result.automaton)
        if not reason and (not name or result.automaton.name.lower() == a.name.lower()):
            return English(text)
    return English(None, reason)


def difference(a: Automaton, b: Automaton) -> str:
    """What `b`, read from a text about `a`, has different; "" when they do the same."""
    mine, theirs = _normal(a.state_names), _normal(b.state_names)
    if len(mine) != len(theirs) or set(mine) != set(theirs):
        return f"The cell types {', '.join(a.state_names)} can not all be named in a sentence."
    if normal_name(a.default_state) != normal_name(b.default_state):
        return (
            f"In a description {b.default_state} would be the default cell type, not "
            f"{a.default_state}."
        )
    outside = [normal_name(g.fixed_state or "") for g in (a.grid, b.grid)]
    if (a.grid.width, a.grid.height) != (b.grid.width, b.grid.height) or outside[0] != outside[1]:
        return "The grid can not be said in a sentence."
    if a.neighborhood != b.neighborhood:
        return "The neighbourhood can not be said in a sentence."
    if not _same_rules(a, b):
        return "The rules would be read differently."
    if _start(a) != _start(b):
        return "The starting world can not be said in a sentence."
    return ""


def _normal(names: tuple[str, ...]) -> list[str]:
    return [normal_name(name) for name in names]


def _start(a: Automaton) -> object:
    world = a.initial_world
    if world is None:
        return None
    if world.kind == "centre":
        return "centre", normal_name(world.state)
    if world.kind == "random":
        default = a.default_state
        shares = {normal_name(n): round(p, 6) for n, p in world.probabilities if p and n != default}
        return "random", shares, world.seed
    return "text", {cell: normal_name(state) for cell, state in start_cells(a).items()}


# --- Rules compared by what they do ---------------------------------------------------------


def _same_rules(a: Automaton, b: Automaton) -> bool:
    if a.is_elementary or b.is_elementary:  # 0 and 1 are the first and the second state
        return a.rules == b.rules and _normal(a.state_names) == _normal(b.state_names)
    size, names = a.neighborhood.size, _normal(a.state_names)
    for state in names:
        mine, theirs = _rules_of(a, state), _rules_of(b, state)
        if mine == theirs:
            continue
        counted = sorted(set().union(*(_counted(when) for _, when, _ in mine + theirs)))
        parts = len(counted) + (len(counted) < len(names))  # the states no rule counts are one
        if math.comb(size + parts - 1, parts - 1) > MAX_COMBINATIONS:
            return False
        for split in _splits(size, parts):
            counts = dict(zip(counted, split, strict=False))
            x, y = (_outcomes(state, rules, counts) for rules in (mine, theirs))
            if any(
                not math.isclose(x.get(to, 0), y.get(to, 0), rel_tol=1e-4, abs_tol=1e-9)
                for to in x | y
            ):
                return False
    return True


def _rules_of(a: Automaton, state: str) -> list[tuple[str, Condition, float]]:
    return [
        (normal_name(rule.to), _normalised(simplified(rule.when)), rule.probability or 1.0)
        for rule in a.rules
        if rule.from_states is None or state in _normal(rule.from_states)
    ]


def _normalised(cond: Condition) -> Condition:
    if isinstance(cond, Count):
        return Count(tuple(_normal(cond.states)), cond.op, cond.value)
    if isinstance(cond, AllOf | AnyOf):
        return type(cond)(tuple(_normalised(c) for c in cond.items))
    return cond


def _counted(cond: Condition) -> set[str]:
    if isinstance(cond, Count):
        return set(cond.states)
    if isinstance(cond, AllOf | AnyOf):
        return set().union(*(_counted(c) for c in cond.items))
    return set()


def _splits(total: int, parts: int) -> Iterator[tuple[int, ...]]:
    """Every way to split `total` neighbours over `parts` groups of states."""
    if parts <= 1:
        yield (total,)
        return
    for first in range(total + 1):
        for rest in _splits(total - first, parts - 1):
            yield (first, *rest)


def _outcomes(state: str, rules: list, counts: dict[str, int]) -> dict[str, float]:
    """The chance of every next state of a cell, given its neighbours."""
    chances: dict[str, float] = {}
    left = 1.0
    for to, when, chance in rules:
        if _holds(when, counts):
            chances[to] = chances.get(to, 0) + left * chance
            left *= 1 - chance
    chances[state] = chances.get(state, 0) + left
    return chances


def _holds(cond: Condition, counts: dict[str, int]) -> bool:
    if isinstance(cond, Always):
        return True
    if isinstance(cond, Not):  # only of "always" once simplified
        return not _holds(cond.item, counts)
    if isinstance(cond, AllOf):
        return all(_holds(c, counts) for c in cond.items)
    if isinstance(cond, AnyOf):
        return any(_holds(c, counts) for c in cond.items)
    n, v = sum(counts[s] for s in set(cond.states)), cond.value
    match cond.op:
        case "eq":
            return n == v
        case "ne":
            return n != v
        case "lt":
            return n < v
        case "le":
            return n <= v
        case "gt":
            return n > v
        case "ge":
            return n >= v
        case "in":
            return n in v
        case "not_in":
            return n not in v
    return v[0] <= n <= v[1]  # between
