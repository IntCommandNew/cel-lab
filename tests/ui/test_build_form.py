"""The Build form's tables. AppTest cannot type in a table, so the tables are stood in for."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from cellab.ui import build_form

APP = Path(build_form.__file__).with_name("app.py")

RULE = {
    "from": "dead",
    "to": "alive",
    "comparison": "exactly",
    "value": "6",
    "count": "alive",
    "probability": 0.005,
}


def page():
    from cellab.ui.build_form import builder_section, init_form_state

    init_form_state()
    builder_section()


@pytest.fixture
def tables(monkeypatch):
    """What the tables hold. As in the browser, the edits of the rules table are lost when its
    key changes: it then holds the rows it was given."""
    held = {"states": None, "rules": [RULE], "key": None, "given": None, "deleted": []}

    def editor(frame, key, **options):
        if key.startswith("states"):
            return frame if held["states"] is None else pd.DataFrame(held["states"])
        held["given"] = frame
        if held["key"] not in (None, key):
            held["rules"] = frame.to_dict("records")
        held["key"] = key
        held["options"] = options["column_config"]["to"]["type_config"]["options"]
        return pd.DataFrame(held["rules"], columns=frame.columns)

    monkeypatch.setattr(build_form.st, "data_editor", editor)
    monkeypatch.setattr(build_form, "_deleted_rows", lambda key: held["deleted"])
    return held


def state(name):
    return {"name": name, "symbol": name[0], "color": "#2E2A5C"}


def test_adding_and_renaming_states_keeps_the_edited_rules(tables):
    at = AppTest.from_function(page).run()
    assert not at.exception
    tables["states"] = [state("dead"), state("alive"), state("old")]
    at.run()
    assert not at.exception
    assert tables["options"] == ["dead", "alive", "old"]
    assert at.session_state["form"]["rules"] == [RULE]
    tables["states"] = [state("dead"), state("live"), state("old")]
    at.run()
    assert at.session_state["form"]["rules"] == [RULE | {"to": "live", "count": "live"}]


def test_a_deleted_state_stays_in_its_rules_and_is_reported(tables):
    at = AppTest.from_function(page).run()
    tables["states"], tables["deleted"] = [state("dead")], [1]
    at.run()
    form = at.session_state["form"]
    assert form["rules"] == [RULE], "an emptied field would change what the rule says"
    data, _ = build_form.definition_from_form(form)
    errors = [i.message for i in build_form.validate(data).errors]
    assert errors and all("'alive', which is not declared" in e for e in errors)


def press(at, key):
    return next(g for g in at.get("button_group") if g.key == key)


def test_hidden_fields_keep_their_values(tables):
    at = AppTest.from_function(page).run()
    at.number_input(key="f_radius").set_value(2).run()
    press(at, "f_boundary").set_value("fixed").run()
    at.selectbox(key="f_fixed").set_value("alive").run()
    press(at, "f_boundary").set_value("wrap").run()
    press(at, "f_neighborhood").set_value("elementary").run()
    at.number_input(key="f_code").set_value(110).run()
    press(at, "f_neighborhood").set_value("moore").run()
    assert at.number_input(key="f_radius").value == 2
    press(at, "f_boundary").set_value("fixed").run()
    assert at.selectbox(key="f_fixed").value == "alive"
    press(at, "f_neighborhood").set_value("elementary").run()
    assert at.number_input(key="f_code").value == 110
    assert not at.exception


@pytest.fixture
def lab(tables):
    """The Lab with the Build form open and a world typed in step 2."""
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    at.get("button_group")[0].set_value("build").run()
    tables["states"] = [state("dead"), state("alive")]
    press(at, "w_kind").set_value("text").run()
    at.text_area(key="w_text").input("a a\nd a").run()
    assert not at.exception and not at.error
    return at


def typed(at):
    return at.text_area(key="w_text").value


def test_a_typed_world_survives_edits_of_its_automaton(lab, tables):
    lab.text_input(key="f_name").input("Another name").run()
    assert typed(lab) == "a a\nd a"
    tables["states"] = [state("dead"), state("alive"), state("old")]
    lab.run()
    assert typed(lab) == "a a\nd a" and not lab.error
    tables["states"][1]["symbol"] = "#"  # the same cell type with another symbol
    lab.run()
    assert typed(lab) == "# #\nd #" and not lab.error and not lab.exception


def test_a_typed_world_whose_cell_type_is_gone_says_so(lab, tables):
    tables["states"] = [state("dead"), state("live")]
    tables["rules"] = []
    tables["deleted"] = [1]
    lab.run()
    assert typed(lab) == "a a\nd a", "nothing typed is lost"
    assert "unknown symbols a" in lab.error[0].value


def test_another_automaton_starts_with_its_own_world(lab):
    next(b for b in lab.button if b.key == "clear_form").click().run()
    assert press(lab, "w_kind").value == "text", "the same automaton as before"
    lab.get("button_group")[0].set_value("preset").run()
    assert press(lab, "w_kind").value == "random"
    next(b for b in lab.button if b.label == "Edit in the form").click().run()
    assert press(lab, "w_kind").value == "random"
    assert not lab.exception


def test_changing_a_symbol_changes_the_starting_pattern_too(tables):
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    at.radio(key="preset_id").set_value("highlife").run()
    next(b for b in at.button if b.label == "Edit in the form").click().run()
    before = at.text_area(key="w_text").value
    states = at.session_state["form"]["states"]
    old = states[1]["symbol"]
    tables["states"] = [states[0], states[1] | {"symbol": "@"}]
    at.run()
    after = at.session_state["form"]["initial_world"]["text"]
    assert old in before and after == before.replace(old, "@")
    assert at.text_area(key="w_text").value == after
    assert not at.error and not at.exception


def test_an_empty_chance_column_takes_fractions(tables):
    AppTest.from_function(page).run()
    assert tables["given"].empty and tables["given"]["probability"].dtype == "float64"
