import json
import math

import pytest

from cellab.model import validate
from cellab.model.definition import COUNT_OPS
from cellab.presets import preset_ids, preset_path
from cellab.ui.builder import (
    COMPARISONS,
    OP_TO_COMPARISON,
    blank_form,
    definition_from_form,
    form_from_definition,
)


def preset_data(preset_id):
    return json.loads(preset_path(preset_id).read_text(encoding="utf-8"))


def build(form):
    data, issues = definition_from_form(form)
    return validate(data), issues


def rule_row(**values):
    row = dict.fromkeys(("from", "to", "comparison", "value", "count", "probability"))
    return row | values


@pytest.mark.parametrize("preset_id", preset_ids())
def test_every_preset_survives_form_round_trip(preset_id):
    original = validate(preset_data(preset_id)).automaton
    form, reason = form_from_definition(preset_data(preset_id))
    assert reason is None
    result, issues = build(form)
    assert issues == []
    assert result.ok, result.issues
    assert result.automaton == original


def test_every_comparison_has_a_label():
    assert set(OP_TO_COMPARISON) == set(COUNT_OPS)
    assert list(COMPARISONS)[0] == "always"


def test_blank_form_is_valid_but_warns_about_missing_rules():
    result, issues = build(blank_form())
    assert issues == [] and result.ok
    assert "no rules" in result.warnings[0].message


def test_game_of_life_typed_into_the_form():
    form = blank_form() | {"name": "Life by hand"}
    form["rules"] = [
        rule_row(**{"from": "alive"}, to="dead", comparison="none of", value="2, 3", count="alive"),
        rule_row(**{"from": "dead"}, to="alive", comparison="exactly", value="3", count="alive"),
    ]
    result, issues = build(form)
    assert issues == [] and result.ok
    life = validate(preset_data("game-of-life")).automaton
    assert result.automaton.rules == life.rules


@pytest.mark.parametrize(
    "comparison,value,expected",
    [
        ("exactly", "3", {"count": "alive", "eq": 3}),
        ("at least", " 2 ", {"count": "alive", "ge": 2}),
        ("one of", "2,3", {"count": "alive", "in": [2, 3]}),
        ("none of", "2 and 3", {"count": "alive", "not_in": [2, 3]}),
        ("between", "2-4", {"count": "alive", "between": [2, 4]}),
        ("between", "2 to 4", {"count": "alive", "between": [2, 4]}),
    ],
)
def test_numbers_are_read_from_free_text(comparison, value, expected):
    form = blank_form()
    form["rules"] = [
        rule_row(**{"from": "dead"}, to="alive", comparison=comparison, value=value, count="alive")
    ]
    data, issues = definition_from_form(form)
    assert issues == []
    assert data["rules"][0]["when"] == expected


@pytest.mark.parametrize(
    "row,path,message",
    [
        (
            rule_row(
                **{"from": "dead"}, to="alive", comparison="at least", value="", count="alive"
            ),
            "form.rules[0].value",
            "Rule 1: 'at least' needs one whole number, e.g. 3.",
        ),
        (
            rule_row(
                **{"from": "dead"}, to="alive", comparison="exactly", value="2 3", count="alive"
            ),
            "form.rules[0].value",
            "needs one whole number",
        ),
        (
            rule_row(
                **{"from": "dead"}, to="alive", comparison="between", value="4", count="alive"
            ),
            "form.rules[0].value",
            "needs two numbers, e.g. 2-4",
        ),
        (
            rule_row(**{"from": "dead"}, to="alive", comparison="exactly", value="3"),
            "form.rules[0].count",
            "choose which neighbours to count",
        ),
    ],
    ids=["no number", "two numbers", "one number for between", "no counted state"],
)
def test_form_problems_point_to_the_row(row, path, message):
    form = blank_form()
    form["rules"] = [row]
    _, issues = definition_from_form(form)
    assert [i.path for i in issues] == [path]
    assert message in issues[0].message


def test_missing_target_is_explained_by_the_form():
    form = blank_form()
    form["rules"] = [rule_row(**{"from": "dead"})]
    _, issues = definition_from_form(form)
    assert [(i.path, i.message) for i in issues] == [
        ("form.rules[0].to", "Rule 1: choose what the cell becomes.")
    ]


def test_empty_rows_are_ignored_including_pandas_nan():
    form = blank_form()
    form["states"].append({"name": None, "symbol": float("nan"), "color": ""})
    form["rules"] = [
        rule_row(),
        rule_row(comparison="always", probability=math.nan),
        rule_row(**{"from": "dead"}, to="alive", comparison="exactly", value="3", count="alive"),
    ]
    data, issues = definition_from_form(form)
    assert issues == []
    assert len(data["states"]) == 2
    assert len(data["rules"]) == 1 and "probability" not in data["rules"][0]


def test_any_source_and_probability():
    form = blank_form()
    form["rules"] = [rule_row(to="dead", probability=0.25)]
    data, _ = definition_from_form(form)
    assert data["rules"] == [{"from": "any", "to": "dead", "probability": 0.25}]


def test_new_states_get_a_symbol_and_colour():
    form = blank_form()
    form["states"].append({"name": "fire", "symbol": "", "color": None})
    form["states"].append({"name": "fog", "symbol": None, "color": None})
    data, _ = definition_from_form(form)
    fire, fog = data["states"][2:]
    assert fire["symbol"] == "f" and fog["symbol"] == "*"  # "f" taken, next free symbol
    assert fire["color"].startswith("#") and fog["color"].startswith("#")
    assert validate(data).ok


def test_elementary_forces_one_row_and_uses_the_rule_number():
    form = blank_form() | {"neighborhood": "elementary", "elementary_code": 90, "height": 30}
    form["rules"] = [rule_row(**{"from": "dead"}, to="alive")]  # ignored in elementary mode
    result, issues = build(form)
    assert issues == [] and result.ok
    assert result.automaton.grid.height == 1
    assert result.automaton.rules[0].code == 90


def test_fixed_boundary():
    form = blank_form() | {"boundary": "fixed", "fixed_state": "alive"}
    data, _ = definition_from_form(form)
    assert data["grid"]["boundary"] == {"fixed": "alive"}


def test_unknown_default_state_falls_back_to_the_first_state():
    form = blank_form() | {"default_state": "removed"}
    data, _ = definition_from_form(form)
    assert data["default_state"] == "dead"


@pytest.mark.parametrize(
    "rule,reason",
    [
        (
            {"from": "dead", "to": "alive", "when": {"all": [{"count": "alive", "eq": 3}]}},
            "combines several conditions",
        ),
        ({"from": ["dead", "alive"], "to": "alive"}, "several states"),
        (
            {"from": "dead", "to": "alive", "when": {"count": ["dead", "alive"], "ge": 1}},
            "counts several states",
        ),
    ],
)
def test_definitions_the_form_cannot_show(rule, reason):
    data = preset_data("game-of-life")
    data["rules"].append(rule)
    form, why = form_from_definition(data)
    assert form is None and reason in why


# --- renaming states ------------------------------------------------------------------------


def edits(*tables):
    """The renames found while the states table goes through these stages; each is the names of
    the loaded rows (None when deleted) and of the added ones."""
    from cellab.ui.builder import rename_states, state_rows

    loaded = len(tables[0][0])
    known, found = {}, []
    for base, added in tables:
        rows = [{"name": name} for name in base if name is not None]
        rows += [{"name": name} for name in added]
        deleted = [i for i, name in enumerate(base) if name is None]
        renames, known = rename_states(known, state_rows(rows, loaded, deleted))
        found.append(renames)
    return found[1:]


def test_renamed_states_are_detected_by_row():
    start = (["off", "firing", "dying"], [])
    assert edits(start, (["off", "firing", "decay"], [])) == [{"dying": "decay"}]
    assert edits(start, (["off", None, "dying"], ["new"])) == [{}]
    assert edits(start, (["off", "firing", None], ["new"])) == [{}], "deleted and added"


def test_added_states_can_be_renamed_and_deleted():
    start = (["dead"], [])
    assert edits(start, (["dead"], ["x"]), (["dead"], ["y"])) == [{}, {"x": "y"}]
    assert edits(start, (["dead"], ["x", "y"]), (["dead"], ["y"])) == [{}, {}]


def test_a_name_used_twice_for_a_moment_merges_nothing():
    start, twice = (["dead", "alive"], []), (["dead", "dead"], [])
    assert edits(start, twice, start) == [{}, {}]
    assert edits(start, twice, (["dead", "live"], [])) == [{}, {"alive": "live"}]
    assert edits(start, (["dead", None], []), (["dead", None], ["alive"])) == [{}, {}]
    assert edits(start, (["dead", ""], []), (["dead", "live"], [])) == [{}, {"alive": "live"}]
    swapped = (["alive", "dead"], [])
    assert edits(start, twice, swapped) == [{}, {"dead": "alive", "alive": "dead"}]


def test_renames_reach_rules_default_and_boundary():
    from cellab.ui.builder import apply_renames

    form, _ = form_from_definition(preset_data("brians-brain"))
    form |= {"boundary": "fixed", "fixed_state": "off"}
    renamed = apply_renames(form, {"dying": "decay", "off": "rest"})
    assert renamed["default_state"] == "rest" and renamed["fixed_state"] == "rest"
    assert [(r["from"], r["to"], r["count"]) for r in renamed["rules"]] == [
        ("firing", "decay", None),
        ("decay", "rest", None),
        ("rest", "firing", "firing"),
    ]
    assert form["rules"][1]["from"] == "dying"  # original untouched


def test_values_ignored_by_always_are_pointed_out_without_blocking():
    form = blank_form()
    form["rules"] = [rule_row(to="alive", comparison="always", value="2", count="alive")]
    data, issues = definition_from_form(form)
    assert [(i.level, i.path) for i in issues] == [("warning", "form.rules[0].comparison")]
    assert "'Number' and 'Neighbours in' are ignored" in issues[0].message
    assert validate(data).ok
    form["rules"] = [rule_row(to="alive", comparison="always", count="alive")]
    assert "'Neighbours in' is ignored" in definition_from_form(form)[1][0].message


def test_suggested_world_survives_the_form_and_follows_renames():
    from cellab.ui.builder import apply_renames

    original = validate(preset_data("forest-fire")).automaton
    form, _ = form_from_definition(preset_data("forest-fire"))
    result, _ = build(form)
    assert result.automaton == original  # includes the initial world
    renamed = apply_renames(form, {"tree": "pine"})
    renamed["states"][1]["name"] = "pine"
    rows = {r["from"]: r for r in renamed["rules"]}
    assert "pine" in rows
    data, _ = definition_from_form(renamed)
    assert data["initial_world"]["probabilities"] == {"pine": 0.55, "fire": 0.005}


def test_suggested_world_that_no_longer_fits_is_dropped():
    form, _ = form_from_definition(preset_data("forest-fire"))
    form["states"] = [s for s in form["states"] if s["name"] != "fire"]
    form["rules"] = []
    data, issues = definition_from_form(form)
    assert "initial_world" not in data  # the app's generic default is used instead
    assert [(i.level, i.path) for i in issues] == [("warning", "initial_world")]
    assert "initial_world" not in definition_from_form(blank_form())[0]


@pytest.mark.parametrize("preset_id", ["wireworld", "highlife", "seeds"])
def test_a_pattern_larger_than_the_grid_is_left_out_until_it_fits(preset_id):
    form, _ = form_from_definition(preset_data(preset_id))
    width, height = form["width"], form["height"]
    form |= {"width": 2, "height": 2}
    data, issues = definition_from_form(form)
    assert "initial_world" not in data
    assert "does not fit a 2 x 2 grid" in issues[0].message
    assert validate(data).ok, "the form is not blocked"
    form |= {"width": width, "height": height}
    data, issues = definition_from_form(form)
    assert data["initial_world"] == form["initial_world"] and not issues


def test_left_and_right_neighbours_with_ordinary_rules_are_not_a_rule_number():
    data = preset_data("rule-30")
    data["rules"] = [{"from": "off", "to": "on", "when": {"count": "on", "eq": 1}}]
    names = [state["name"] for state in data["states"]]
    data["rules"][0] |= {"from": names[0], "to": names[1], "when": {"count": names[1], "eq": 1}}
    assert validate(data).ok
    form, why = form_from_definition(data)
    assert form is None and "rule number" in why


@pytest.mark.parametrize(
    "comparison,text,numbers",
    [
        ("one of", "2-4", [2, 3, 4]),
        ("none of", "0, 2 - 4 and 6", [0, 2, 3, 4, 6]),
        ("one of", "2 or 3", [2, 3]),
        ("one of", "2.5", None),
        ("one of", "1, -3", None),
        ("exactly", "-3", None),
        ("exactly", "3", 3),
        ("between", "2-4", [2, 4]),
        ("between", "2 to 4", [2, 4]),
    ],
)
def test_numbers_typed_in_the_rules_table(comparison, text, numbers):
    form = blank_form()
    form["rules"] = [rule_row(to="alive", comparison=comparison, value=text, count="alive")]
    data, issues = definition_from_form(form)
    if numbers is None:
        assert [i.path for i in issues] == ["form.rules[0].value"]
    else:
        assert issues == [] and data["rules"][0]["when"][COMPARISONS[comparison]] == numbers
