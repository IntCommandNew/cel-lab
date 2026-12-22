"""Turns what was read into a definition (the JSON form), reporting every default it applies."""

from __future__ import annotations

from cellab.model import Issue
from cellab.model.looks import fill_looks
from cellab.nlp.world import World, known_definition

DEFAULT_WIDTH, DEFAULT_HEIGHT = 40, 30
DEFAULT_NAME = "Described automaton"
# Names that mean "nothing here": such a state is the background, wherever it is in the list.
BACKGROUND = ("dead", "empty", "off")


def _boundary(world: World, default_state: str) -> str | dict | None:
    if world.outside is not None:
        return {"fixed": world.outside}
    if world.wrap is None:
        return None
    return "wrap" if world.wrap else {"fixed": default_state}


def build_definition(world: World, rules: list[dict]) -> tuple[dict | None, list[Issue]]:
    """The definition and the issues found on the way; None when there are no states to use."""
    issues: list[Issue] = []

    def notice(message: str) -> None:
        issues.append(Issue("info", "", message))

    if world.known:
        definition = known_definition(world.known)
        names = world.state_names
        known_names = [s["name"] for s in definition["states"]]
        if set(names) != set(known_names):
            message = f"{definition['name']} has the states {', '.join(known_names)}, not "
            return None, [Issue("error", "", message + f"{', '.join(names)}.")]
        notice(f"{definition['name']} is a known automaton: what you did not say comes from it.")
        if rules:  # the user's own rules win over the known ones
            definition["rules"] = rules
            notice(f"Your rules replace the ones of {definition['name']}.")
    elif world.states:
        first = next((name for name in BACKGROUND if name in world.states), world.states[0])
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
    else:
        message = 'The cell types are missing. Say, for example, "Cells are dead or alive."'
        return None, [Issue("error", "", message)]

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
    return definition, issues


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
