"""Turns what was read into a definition (the JSON form), reporting every default it applies."""

from __future__ import annotations

import re
from collections.abc import Iterable

from cellab.model import Issue
from cellab.model.looks import fill_looks
from cellab.nlp.families import DEFAULT_THRESHOLD, cycle_rules, known_definition, known_family
from cellab.nlp.start import starting_world
from cellab.nlp.world import World

DEFAULT_WIDTH, DEFAULT_HEIGHT = 40, 30
DEFAULT_NAME = "Described automaton"
# Names that mean "nothing here": such a state is the background, wherever it is in the list.
BACKGROUND = ("dead", "empty", "off")

# A sentence nobody could read that may have been meant to name the cell types.
_LISTING = re.compile(
    r"^(?!.*\b(?:if|when|becomes|starts?|neighbours?)\b)"
    r"(?=.*\b(?:states?|types?|kinds?|colours?|cells?|can be|either)\b).*(?:,| or | and )"
)


def _boundary(world: World, default_state: str) -> str | dict | None:
    if world.outside is not None:
        return {"fixed": world.outside}
    if world.wrap is None:
        return None
    return "wrap" if world.wrap else {"fixed": default_state}


def _as_declared(world: World, known_names: list[str]) -> tuple[list[str], str] | None:
    """The user's names for the states of a rule notation, in its order, and how they were
    matched; None when there are too many or too few."""
    names = world.states
    if not world.shorthand or len(names) != len(known_names):
        return None
    kind = known_family(world.known).kind
    if kind == "cyclic":
        return names, f"The cycle is {', '.join([*names, names[0]])}."
    first = _background(names)
    other = next(name for name in names if name != first)
    if kind == "elementary":
        return [first, other], f"In the rule number, {first} counts as 0 and {other} as 1."
    return [first, other], f"In the rule, {first} counts as dead and {other} as alive."


def _background(names: list[str]) -> str:
    return next((name for name in BACKGROUND if name in names), names[0])


def build_definition(world: World, rules: list[dict]) -> tuple[dict | None, list[Issue]]:
    """The definition and the issues found on the way; None when there are no states to use."""
    issues: list[Issue] = []

    def notice(message: str) -> None:
        issues.append(Issue("info", "", message))

    if world.known:
        definition = known_definition(world.known)
        names = world.state_names
        known_names = [s["name"] for s in definition["states"]]
        renamed = set(names) != set(known_names)
        declared = _as_declared(world, known_names) if renamed else None
        if declared:
            definition = known_definition(world.known, declared[0])
        elif renamed:
            message = f"{definition['name']} has the states {', '.join(known_names)}, not "
            return None, [Issue("error", "", message + f"{', '.join(names)}.")]
        notice(f"{definition['name']} is a known automaton: what you did not say comes from it.")
        if declared:
            notice(declared[1])
        family = known_family(world.known)
        if world.threshold not in (None, DEFAULT_THRESHOLD):
            states = [s["name"] for s in definition["states"]]
            definition["rules"] = cycle_rules(states, world.threshold)
            definition["name"] = f"Cyclic ({len(states)} states, threshold {world.threshold})"
        elif world.threshold is None and family and family.kind == "cyclic" and not rules:
            notice(
                f"No threshold given: a cell advances when {DEFAULT_THRESHOLD} neighbours have the "
                "next state."
            )
        if rules:  # the user's own rules win over the known ones
            definition["rules"] = rules
            notice(f"Your rules replace the ones of {definition['name']}.")
    elif world.states:
        first = _background(world.states)
        states = [first, *(name for name in world.states if name != first)]
        definition = {
            "name": DEFAULT_NAME,
            "grid": {"width": DEFAULT_WIDTH, "height": DEFAULT_HEIGHT, "boundary": "wrap"},
            "states": fill_looks([{"name": name} for name in states]),
            "default_state": first,
            "neighborhood": {"type": "moore", "radius": 1},
            "rules": rules,
        }
        if world.height is None and world.neighbourhood == "elementary":
            definition["grid"]["height"] = 1
        _report_defaults(world, definition, notice)
    elif world.refused:  # that is the problem to report, not the missing cell types
        return None, []
    else:
        example = 'for example, "Cells are dead or alive."'
        message = f"The cell types are missing. Say, {example}"
        if listing := next((s for s in world.rest if _LISTING.search(s.text)), None):
            words = world.quote(listing.start, listing.end)
            message = f'No cell types found. If "{words}" names them, write, {example}'
        return None, [Issue("error", "", message)]

    if world.name:
        definition["name"] = world.name
    grid, hood = definition["grid"], definition["neighborhood"]
    if world.width is not None:
        grid["width"] = world.width
    if world.height is not None:
        grid["height"] = world.height
    grid["boundary"] = _boundary(world, definition["default_state"]) or grid["boundary"]
    if world.neighbourhood is not None:
        hood.update(type=world.neighbourhood, radius=1)
    if world.radius is not None:
        hood["radius"] = world.radius

    def problem(message: str, offers: Iterable = ()) -> None:
        issues.append(Issue("error", "", message))
        world.offer(message, offers)

    if start := starting_world(world, definition, notice, problem):
        definition["initial_world"] = start
    elif too_small := _start_that_does_not_fit(definition):
        del definition["initial_world"]
        notice(f"The usual start of {definition['name']} needs {too_small}: it is left out.")
    return definition, issues


def _start_that_does_not_fit(definition: dict) -> str | None:
    """The size a known automaton's own pattern needs, when the grid asked for is smaller."""
    start = definition.get("initial_world", {})
    if start.get("kind") != "text":
        return None
    rows = start["text"].splitlines()
    grid = definition["grid"]
    if len(rows[0]) <= grid["width"] and len(rows) <= grid["height"]:
        return None
    return f"a grid of at least {len(rows[0])} x {len(rows)}"


def _report_defaults(world: World, definition: dict, notice) -> None:
    grid, first = definition["grid"], definition["default_state"]
    if world.width is None and world.height is None:
        notice(f"No grid size given: using {grid['width']} x {grid['height']}.")
    elif world.width is None:
        notice(f"No grid width given: using {grid['width']}.")
    elif world.height is None:
        notice(f"No grid height given: using {grid['height']}.")
    if world.wrap is None and world.outside is None:
        notice("Nothing said about the edges: they wrap around.")
    elif world.wrap is False and world.outside is None:
        notice(f"Nothing said about the cells outside the grid: they count as {first}.")
    if world.neighbourhood is None:
        notice("No neighbourhood given: using the surrounding cells (Moore).")
    notice(f"Cells are {first} unless something else is said.")
