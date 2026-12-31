"""The Build form's tables. AppTest cannot type in a table, so the tables are stood in for."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from cellab.ui import build_form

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


def test_an_empty_chance_column_takes_fractions(tables):
    AppTest.from_function(page).run()
    assert tables["given"].empty and tables["given"]["probability"].dtype == "float64"
