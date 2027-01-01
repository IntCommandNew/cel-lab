"""Form builder logic: form values <-> definition JSON. Pure Python, no Streamlit.

The form covers the common case: one neighbour-count condition per rule (or none), an optional
probability, single or "any" source states, and elementary rules. Definitions with combined
conditions (all / any / not) or several source states are edited as JSON instead.

A form is a plain dict (it lives in Streamlit's session state):

    name, description, width, height, boundary ("wrap" | "fixed"), fixed_state,
    default_state, neighborhood ("moore" | "von_neumann" | "elementary"), radius,
    elementary_code, states: [{name, symbol, color}], rules: [{from, to, comparison, value,
    count, probability}], initial_world (the definition's suggested world, or None; the form
    does not edit it but keeps it, following state renames)
"""

from __future__ import annotations

import copy
import math
import re

from cellab.model import Issue
from cellab.model.definition import ANY_STATE
from cellab.model.looks import STATE_COLORS, fill_looks

WORLD_PATH = "initial_world"  # of the message about a starting world that no longer fits

# Wording used in the rules table, in the order offered to the user.
COMPARISONS = {
    "always": None,
    "exactly": "eq",
    "not": "ne",
    "fewer than": "lt",
    "at most": "le",
    "more than": "gt",
    "at least": "ge",
    "one of": "in",
    "none of": "not_in",
    "between": "between",
}
OP_TO_COMPARISON = {op: label for label, op in COMPARISONS.items() if op}

STATE_COLUMNS = ("name", "symbol", "color")
RULE_COLUMNS = ("from", "to", "comparison", "value", "count", "probability")
# Column headers of the rules table; messages quote them so they match what is on screen.
RULE_LABELS = {
    "from": "Cell in state",
    "to": "Becomes",
    "comparison": "When it has",
    "value": "Number",
    "count": "Neighbours in",
    "probability": "Chance",
}


def blank_form() -> dict:
    return {
        "name": "My automaton",
        "description": "",
        "width": 40,
        "height": 30,
        "boundary": "wrap",
        "fixed_state": "dead",
        "default_state": "dead",
        "neighborhood": "moore",
        "radius": 1,
        "elementary_code": 30,
        "states": [
            {"name": "dead", "symbol": ".", "color": STATE_COLORS[0]},
            {"name": "alive", "symbol": "#", "color": STATE_COLORS[1]},
        ],
        "rules": [],
        "initial_world": None,
    }


def _blank(value: object) -> bool:
    """Empty table cell: None, "", or NaN (pandas uses NaN for empty number cells)."""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and not value.strip()


def _text(value: object) -> str:
    return "" if _blank(value) else str(value).strip()


def _format_value(op: str, value) -> str:
    if op == "between":
        return f"{value[0]}-{value[1]}"
    if isinstance(value, list | tuple):
        return ", ".join(str(v) for v in value)
    return str(value)


# --- definition -> form ---------------------------------------------------------------------


def form_from_definition(data: dict) -> tuple[dict | None, str | None]:
    """Form values for a (valid) definition, or (None, reason) if the form cannot show it."""
    grid = data["grid"]
    boundary = grid.get("boundary", "wrap")
    nb = data.get("neighborhood", {})
    names = [s["name"] for s in data["states"]]
    form = blank_form() | {
        "name": data["name"],
        "description": data.get("description", ""),
        "width": grid["width"],
        "height": grid["height"],
        "boundary": "wrap" if boundary == "wrap" else "fixed",
        "fixed_state": names[0] if boundary == "wrap" else boundary["fixed"],
        "default_state": data["default_state"],
        "neighborhood": nb.get("type", "moore"),
        "radius": nb.get("radius", 1),
        "states": [{k: s[k] for k in STATE_COLUMNS} for s in data["states"]],
        "rules": [],
        "initial_world": copy.deepcopy(data.get("initial_world")),
    }
    numbered = [rule.get("kind") == "elementary" for rule in data["rules"]]
    if form["neighborhood"] == "elementary" and numbered != [True]:
        return None, (
            "These rules count the left and right neighbours; with those neighbours the form only "
            "takes a rule number. Edit it as JSON."
        )
    for i, rule in enumerate(data["rules"], 1):
        if rule.get("kind") == "elementary":
            form["elementary_code"] = rule["code"]
            continue
        source = rule.get("from", ANY_STATE)
        if isinstance(source, list):
            if len(source) != 1:
                return None, f"Rule {i} starts from several states, which the form cannot show."
            source = source[0]
        row = {
            "from": source,
            "to": rule["to"],
            "comparison": "always",
            "value": "",
            "count": None,
            "probability": rule.get("probability"),
        }
        when = rule.get("when", "always")
        if when != "always":
            if "count" not in when:
                return None, f"Rule {i} combines several conditions, which the form cannot show."
            counted = when["count"]
            if isinstance(counted, list):
                if len(counted) != 1:
                    return None, f"Rule {i} counts several states at once; edit it as JSON."
                counted = counted[0]
            op = next(k for k in when if k != "count")
            row |= {
                "comparison": OP_TO_COMPARISON[op],
                "value": _format_value(op, when[op]),
                "count": counted,
            }
        form["rules"].append(row)
    return form, None


# --- form -> definition ---------------------------------------------------------------------


_RANGE = re.compile(r"(\d+)\s*-\s*(\d+)")
_LIST = re.compile(r"\d+(?:(?:\s*-\s*|(?:[\s,;]|\band\b|\bor\b|\bto\b)+)\d+)*[\s,;]*")


def _numbers(text: str, ranges: bool = False) -> list[int]:
    """The whole numbers in a cell of the rules table; none when it holds anything else (-3 is
    not 3). With `ranges`, 2-4 stands for 2, 3, 4."""
    if not _LIST.fullmatch(text):
        return []

    def every(found: re.Match) -> str:
        low, high = sorted(int(n) for n in found.groups())
        # far more than any neighbourhood has: enough for the validator to refuse it
        return " ".join(str(n) for n in range(low, min(high, low + 200) + 1))

    return [int(n) for n in re.findall(r"\d+", _RANGE.sub(every, text) if ranges else text)]


def _fill_states(rows: list[dict]) -> list[dict]:
    """Non-empty state rows, with a symbol and colour filled in when left empty."""
    states = []
    for row in rows:
        if all(_blank(row.get(k)) for k in STATE_COLUMNS):
            continue
        states.append({k: _text(row.get(k)) for k in STATE_COLUMNS})
    return fill_looks(states)


def _rule_from_row(row: dict, number: int) -> tuple[dict, list[Issue]]:
    path = f"form.rules[{number - 1}]"
    label = f"Rule {number}"
    rule: dict = {"from": _text(row.get("from")) or ANY_STATE}
    issues = []
    if _blank(row.get("to")):
        issues.append(Issue("error", f"{path}.to", f"{label}: choose what the cell becomes."))
    else:
        rule["to"] = _text(row.get("to"))
    comparison = _text(row.get("comparison")) or "always"
    ignored = [f"'{RULE_LABELS[key]}'" for key in ("value", "count") if not _blank(row.get(key))]
    if comparison == "always" and ignored:
        issues.append(
            Issue(
                "warning",
                f"{path}.comparison",
                f"{label}: {' and '.join(ignored)} {'is' if len(ignored) == 1 else 'are'} ignored "
                f"while '{RULE_LABELS['comparison']}' is always. Choose a comparison to use "
                f"{'it' if len(ignored) == 1 else 'them'}.",
            )
        )
    if comparison not in COMPARISONS:
        issues.append(Issue("error", f"{path}.comparison", f"{label}: unknown comparison."))
    elif COMPARISONS[comparison] is not None:
        op = COMPARISONS[comparison]
        counted = _text(row.get("count"))
        numbers = _numbers(_text(row.get("value")), ranges=op in ("in", "not_in"))
        if not counted:
            issues.append(
                Issue("error", f"{path}.count", f"{label}: choose which neighbours to count.")
            )
        if op in ("in", "not_in"):
            value = numbers
            ok = len(numbers) >= 1
            example = "one or more numbers, e.g. 2, 3 or 2-4"
        elif op == "between":
            value = numbers[:2]
            ok = len(numbers) == 2
            example = "two numbers, e.g. 2-4"
        else:
            value = numbers[0] if numbers else None
            ok = len(numbers) == 1
            example = "one whole number, e.g. 3"
        if not ok:
            issues.append(
                Issue("error", f"{path}.value", f"{label}: '{comparison}' needs {example}.")
            )
        rule["when"] = {"count": counted, op: value}
    probability = row.get("probability")
    if not _blank(probability):
        rule["probability"] = float(probability)
    return rule, issues


def _empty_rule_row(row: dict) -> bool:
    filled = [k for k in RULE_COLUMNS if not _blank(row.get(k))]
    return filled == [] or filled == ["comparison"] and row["comparison"] == "always"


def definition_from_form(form: dict) -> tuple[dict, list[Issue]]:
    """Definition JSON built from the form, plus problems only the form can detect.

    The result still has to pass `cellab.model.validate`, which checks everything else.
    """
    elementary = form["neighborhood"] == "elementary"
    states = _fill_states(form["states"])
    names = [s["name"] for s in states]
    data: dict = {"name": _text(form["name"])}
    if _text(form.get("description")):
        data["description"] = _text(form["description"])
    boundary = "wrap" if form["boundary"] == "wrap" else {"fixed": form["fixed_state"]}
    default = form["default_state"]
    if default not in names:
        default = names[0] if names else ""
    radius = 1 if elementary else int(form["radius"])
    data |= {
        "grid": {
            "width": int(form["width"]),
            "height": 1 if elementary else int(form["height"]),
            "boundary": boundary,
        },
        "states": states,
        "default_state": default,
        "neighborhood": {"type": form["neighborhood"], "radius": radius},
        "rules": [],
    }
    issues: list[Issue] = []
    grid = data["grid"]
    world, reason = _kept_world(form.get("initial_world"), states, grid["width"], grid["height"])
    if reason:
        issues.append(Issue("warning", WORLD_PATH, reason))
    if elementary:
        data["rules"] = [{"kind": "elementary", "code": int(form["elementary_code"])}]
        return _with_world(data, world), issues
    number = 0
    for row in form["rules"]:
        if _empty_rule_row(row):
            continue  # a row the user added but did not fill in
        number += 1
        rule, rule_issues = _rule_from_row(row, number)
        data["rules"].append(rule)
        issues += rule_issues
    return _with_world(data, world), issues


def _kept_world(
    world: dict | None, states: list[dict], width: int, height: int
) -> tuple[dict | None, str | None]:
    """The suggested world if it still fits the states and the grid; otherwise None (the app's
    default) and why. The form keeps it, so it comes back when it fits again."""
    if not world:
        return None, None
    names = {s["name"] for s in states}
    symbols = {s["symbol"] for s in states}
    match world.get("kind"):
        case "random":
            ok = set(world.get("probabilities", {})) <= names
        case "centre":
            ok = world.get("state") in names
        case "text":
            rows = ["".join(line.split()) for line in world.get("text", "").splitlines()]
            rows = [row for row in rows if row]
            ok = set("".join(rows)) <= symbols
            w, h = max(map(len, rows), default=0), len(rows)
            if w > width or h > height:
                return None, (
                    f"The starting pattern is {w} x {h} cells and does not fit a {width} x "
                    f"{height} grid, so it is left out."
                )
        case _:
            ok = False
    if not ok:
        return None, (
            "The starting world uses a state or symbol that is no longer in the table, so it is "
            "left out."
        )
    return copy.deepcopy(world), None


def _with_world(data: dict, world: dict | None) -> dict:
    if world is not None:
        data["initial_world"] = world
    return data


def copy_form(form: dict) -> dict:
    return copy.deepcopy(form)


# --- renaming states ------------------------------------------------------------------------


def state_rows(
    rows: list[dict], loaded: int, deleted: list[int], field: str = "name"
) -> dict[tuple, str]:
    """The name (or another `field`) in each row of the states table, by what identifies the row:
    its place among the `loaded` rows the table started from (some `deleted` since), or among the
    added ones."""
    keys = [("loaded", i) for i in range(loaded) if i not in deleted]
    keys += [("added", i) for i in range(len(rows) - len(keys))]
    return {key: _text(row.get(field)) for key, row in zip(keys, rows, strict=True)}


def rename_states(known: dict[tuple, str], rows: dict[tuple, str]) -> tuple[dict, dict]:
    """({old name: new name}, the names now known) after an edit of the states table.

    `known` is what the rules call each row. A row that is empty or named like another one keeps
    its known name: following it at once would merge the two states in every rule, and typing the
    old name again could not take that back.
    """
    if sum(key[0] == "added" for key in known) > sum(key[0] == "added" for key in rows):
        # an added row was deleted: the ones after it moved up, they were not renamed
        known = {key: name for key, name in known.items() if key[0] == "loaded"}
    shown = list(rows.values())
    renames, names = {}, {}
    for key, name in rows.items():
        old = known.get(key)
        if name and shown.count(name) == 1:
            names[key] = name
            if old and old != name:
                renames[old] = name
        elif old:
            names[key] = old
    return renames, names


def with_symbols(text: str, changes: dict[str, str]) -> str:
    """A world typed or drawn as text, after the states' symbols changed ({old: new})."""
    return text.translate({ord(old): new for old, new in changes.items() if len(old) == 1})


def apply_renames(form: dict, renames: dict[str, str]) -> dict:
    """Copy of `form` where every reference to a renamed state uses the new name."""
    form = copy_form(form)
    for key in ("default_state", "fixed_state"):
        form[key] = renames.get(form[key], form[key])
    world = form.get("initial_world")
    if world and world.get("kind") == "random":
        world["probabilities"] = {
            renames.get(k, k): v for k, v in world.get("probabilities", {}).items()
        }
    elif world and world.get("kind") == "centre":
        world["state"] = renames.get(world.get("state"), world.get("state"))
    for row in form["rules"]:
        for key in ("from", "to", "count"):
            value = _text(row.get(key))
            if value in renames:
                row[key] = renames[value]
    return form
