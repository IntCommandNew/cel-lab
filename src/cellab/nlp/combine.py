"""Adds the user's own rules to the ones of a known automaton ("Game of Life. A dead cell with 6
live neighbours becomes alive.").

The first rule that applies to a cell decides, so the user's rules go first and the known ones
decide the rest. That is not enough where a sentence gives no rule of its own ("live cells stay
alive") or leaves cells to the known rules that it speaks about (those a chance did not pick), so
the known rules are also cut down to the cells the user said nothing about.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from cellab.model import Rule, describe_rule
from cellab.model.definition import ANY_STATE, condition_from_dict
from cellab.nlp.conditions import Condition, counts_allowed, negate


@dataclass(frozen=True)
class Said:
    """One thing the user said about the cells of a state; `to == state`: they stay."""

    state: str
    to: str
    when: Condition
    chance: float | None
    survives: bool  # said of these very cells, not of every cell ("a cell with 3 ... is alive")
    words: str


@dataclass
class RulesTold:
    """What the user's sentences say about rules, for joining them with the known ones."""

    said: list[Said] = field(default_factory=list)
    complete: set[str] = field(default_factory=set)  # states with an "otherwise": all is said
    only: set[tuple[str, str]] = field(default_factory=set)  # "becomes alive only if ..."
    whole: bool = False  # one sentence that is the rule of every state (majority, cycle)
    size: int = 8  # neighbours of a cell


def _key(counted: object) -> tuple[str, ...]:
    return (counted,) if isinstance(counted, str) else tuple(sorted(counted))


def _counts(condition: Condition, size: int) -> tuple[tuple[str, ...], set[int]] | None:
    found = counts_allowed(condition, size)
    return found and (_key(found[0]), found[1])


def _condition(key: tuple[str, ...], allowed: set[int], size: int) -> Condition:
    """The shortest condition for these numbers of neighbours."""
    counted = key[0] if len(key) == 1 else list(key)
    yes, no = sorted(allowed), sorted(set(range(size + 1)) - allowed)
    if not no:
        return "always"
    if len(yes) == 1:
        return {"count": counted, "eq": yes[0]}
    if yes[-1] == size and len(yes) == size - yes[0] + 1:
        return {"count": counted, "ge": yes[0]}
    if yes[0] == 0 and len(yes) == yes[-1] + 1:
        return {"count": counted, "le": yes[-1]}
    if len(no) == 1:
        return {"count": counted, "ne": no[0]}
    return {"count": counted, "not_in": no} if len(no) < len(yes) else {"count": counted, "in": yes}


def _without(when: Condition, taken: list[tuple[Condition, bool]], size: int) -> Condition | None:
    """`when`, but not where one of `taken` holds; None when nothing is left. A condition that is
    not needed (False: a rule before this one decides there) is only used if it makes it shorter."""
    counts, others = _counts(when, size), []
    changed = False
    for condition, needed in taken:
        if condition == "always":
            return None
        theirs = _counts(condition, size)
        if theirs and when == "always" and counts is None:
            counts = (theirs[0], set(range(size + 1)))
        if theirs and counts and theirs[0] == counts[0]:
            left = counts[1] - theirs[1]
            changed = changed or left != counts[1]
            counts = (counts[0], left)
        elif needed:
            others.append(negate(condition))
    if counts and not counts[1]:
        return None
    if changed:
        when = _condition(*counts, size)
    parts = ([] if when == "always" else [when]) + others
    if not parts:
        return "always"
    return parts[0] if len(parts) == 1 else {"all": parts}


def _rule(state: str, to: str, when: Condition, chance: float | None = None) -> dict:
    rule: dict = {"from": state, "to": to}
    if when != "always":
        rule["when"] = when
    if chance is not None:
        rule["probability"] = chance
    return rule


def _in_words(rule: dict) -> str:
    when = condition_from_dict(rule.get("when", "always"))
    return describe_rule(Rule(rule["to"], (rule["from"],), when, rule.get("probability")))


def _survival(state: str, stays: list[Said], known: list[dict], definition: dict, size: int):
    """The rule for "a live cell survives with 3 or 4 live neighbours" in an automaton like the
    Game of Life: people name every number, so it takes the place of the known list. None when the
    known rules are not of that kind; then the cells spoken of stay, and that is all."""
    default = definition["default_state"]
    counted = [_counts(s.when, size) for s in stays]
    if len(definition["states"]) != 2 or state == default or not known or None in counted:
        return None
    key = counted[0][0]
    for rule in known:
        theirs = _counts(rule.get("when", "always"), size)
        if "probability" in rule or rule["to"] != default or (theirs and theirs[0] != key):
            return None
        if theirs is None and "when" in rule:
            return None
    if any(theirs[0] != key for theirs in counted):
        return None
    dies = set(range(size + 1)) - set().union(*(theirs[1] for theirs in counted))
    return [_rule(state, default, _condition(key, dies, size))] if dies else []


def _left_of(rule: dict, told: RulesTold, about: list[Said]) -> tuple[dict | None, bool]:
    """A known rule without the cells the user spoke of, and whether the user said something else
    about any of them."""
    state, to, when = rule["from"], rule["to"], rule.get("when", "always")
    if (state, to) in told.only:
        return None, True
    other, same = [], []
    for said in about:
        if said.to == state:
            other.append((said.when, True))
        elif said.chance is None:
            (same if said.to == to else other).append((said.when, False))
        elif said.to == to and (said.when != "always" or when == "always"):
            # the cells the chance does not pick would change by the known rule all the same; a
            # chance for every cell is one more way to change, next to a rule with a condition
            other.append((said.when, True))
    kept = _without(when, other, told.size)
    differs = kept != when
    if kept is not None:
        kept = _without(kept, same, told.size)
    chance = rule.get("probability")
    return None if kept is None else _rule(state, to, kept, chance), differs


def combine(
    definition: dict,
    known_name: str,
    known_words: str,
    own: list[tuple[dict, str]],
    told: RulesTold,
    problem: Callable[..., None],
) -> list[str]:
    """Put the user's rules and the known ones together in `definition`; returns the user's words
    for each rule."""
    known = definition["rules"]
    if not told.said:
        return [known_words] * len(known)
    numbered = known[0].get("kind") == "elementary"
    if numbered and not own:
        problem(
            f'"{told.said[0].words}": {known_name} already says what every cell does, so nothing '
            "can be added to it."
        )
        return [known_words]
    names = [s["name"] for s in definition["states"]]
    if numbered or told.whole:
        definition["rules"] = [rule for rule, _ in own]
        why = "its number already covers every case" if numbered else "yours is about every cell"
        level = "warning" if numbered else "info"
        problem(f"Your rules replace {known_name}: {why}.", level)
        return [words for _, words in own]

    single = []
    for rule in known:
        states = names if rule["from"] == ANY_STATE else rule["from"]
        single += [rule | {"from": s} for s in ([states] if isinstance(states, str) else states)]
    result, notices = list(own), []
    survival: dict[str, list[dict]] = {}
    for state in names:
        stays = [s for s in told.said if s.state == state == s.to and s.survives]
        of_state = [rule for rule in single if rule["from"] == state]
        if stays and state not in told.complete and all(s.when != "always" for s in stays):
            found = _survival(state, stays, of_state, definition, told.size)
            if found is not None:
                # the cells a chance was given for: the draw decides alone
                drawn = [
                    (s.when, True)
                    for s in told.said
                    if s.state == state != s.to and s.chance is not None and s.when != "always"
                ]
                left = [(rule["to"], _without(rule["when"], drawn, told.size)) for rule in found]
                found = [_rule(state, to, when) for to, when in left if when is not None]
                survival[state] = found
                before = " ".join(map(_in_words, of_state))
                after = " ".join(map(_in_words, found)) or f"{state} cells never change."
                if after != before and (found or not drawn):
                    notices.append(f'"{stays[0].words}" is the whole list: {after}')
                result += [(rule, stays[0].words) for rule in found]
    for rule in single:
        state = rule["from"]
        if state in told.complete or state in survival:
            continue
        kept, differs = _left_of(rule, told, [s for s in told.said if s.state == state])
        if kept is not None:
            result.append((kept, known_words))
        if differs and kept is None:
            notices.append(f"Left out because of yours: {_in_words(rule)}")
        elif differs and kept != rule:
            notices.append(f"Because of yours, {known_name} now has: {_in_words(kept)}")
    from_known = {rule["from"] for rule in single}
    if from_known <= told.complete:
        problem(f"Your rules replace the ones of {known_name}.", "info")
    else:
        if own:
            problem(f"Your rules are added to the ones of {known_name}.", "info")
        for state in sorted(from_known & told.complete, key=names.index):
            problem(f"What {state} cells do comes only from your rules.", "info")
    for notice in notices:
        problem(notice, "info")
    definition["rules"] = [rule for rule, _ in result]
    return [words for _, words in result]
