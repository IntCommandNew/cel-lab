"""GUI tests with Streamlit's AppTest: the app runs headless, widgets are driven from code."""

import html
import json
import logging
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from cellab.engine import simulate, world_to_text
from cellab.model import automaton_to_dict
from cellab.nlp import parse
from cellab.presets import preset_ids, preset_path
from cellab.ui.order_slip import EXAMPLES, MARKS, marks

APP = Path(__file__).resolve().parents[2] / "src" / "cellab" / "ui" / "app.py"


@pytest.fixture
def app():
    at = AppTest.from_file(str(APP), default_timeout=30)
    at.run()
    assert not at.exception
    return at


def source(at):
    return at.get("button_group")[0]


def texts(at):
    """All visible text: markdown, html, subheaders, alerts, captions."""
    parts = [m.value for m in at.markdown] + [h.value for h in at.get("html")]
    parts += [s.value for s in at.subheader] + [e.value for e in at.error]
    parts += [w.value for w in at.warning] + [i.value for i in at.info]
    parts += [c.value for c in at.caption]
    shown = re.sub(r"<style>.*?</style>", "", "\n".join(parts), flags=re.DOTALL)
    return re.sub(r'data:[^"]+', "data:", shown)  # not the inline images' bytes


def specimen_names(at):
    """Names written on the specimen slide in the Definition tab."""
    return [
        m.group(1)
        for h in at.get("html")
        for m in re.finditer(r'class="cl-label-name">([^<]*)<', h.value)
    ]


def button(at, label):
    return next(b for b in at.button if b.label == label)


def use_json(at, text):
    source(at).set_value("json").run()
    at.text_area(key="json_text").input(text).run()
    assert not at.exception
    return at


def test_starts_with_game_of_life(app):
    assert source(app).value == "preset"
    assert app.radio(key="preset_id").value == "game-of-life"
    shown = texts(app)
    assert "Game of Life" in shown
    assert "fewer than 2 or more than 3 alive neighbours" in shown
    assert "40 x 30, edges wrap around" in shown
    assert not app.error


def test_steps_are_shown_in_order(app):
    headings = [h.value for h in app.get("html") if h.value.startswith('<h2 class="cl-step')]
    for number, title, heading in zip(
        (1, 2), ("Automaton", "Initial world"), headings, strict=True
    ):
        assert f">{number}</span>{title}" in heading
        assert "cl-ready" in heading and ", ready</span>" in heading  # Life and its world
    # step 3 is the run toolbar above the result
    assert run_button(app).label == "Run 50 generations"


def step_headings(at) -> dict[str, bool]:
    """Each Lab step's title and whether it is marked ready."""
    found = {}
    for h in at.get("html"):
        if m := re.match(r'<h2 class="cl-step[^"]*">.*?</span>([^<]+)', h.value):
            found[m.group(1)] = "cl-ready" in h.value
    return found


def test_step_numbers_fill_in_when_ready_and_the_bench_says_what_to_do(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    group(app, "w_kind").set_value("text").run()
    assert step_headings(app) == {"Automaton": True, "Initial world": False}
    assert "Type the initial world in step 2 to see it here." in texts(app)
    app.text_area(key="w_text").input("T#").run()
    assert "Fix the initial world in step 2, as its message says" in texts(app)
    app.text_area(key="w_text").input("TT").run()
    assert step_headings(app) == {"Automaton": True, "Initial world": True}
    use_json(app, "{")
    assert step_headings(app) == {"Automaton": False, "Initial world": False}
    assert "Choose an automaton in step 1, or fix its errors there" in texts(app)


@pytest.mark.parametrize("preset_id", preset_ids())
def test_every_known_automaton_is_shown_without_errors(app, preset_id):
    app.radio(key="preset_id").set_value(preset_id).run()
    name = json.loads(preset_path(preset_id).read_text(encoding="utf-8"))["name"]
    assert html.escape(name) in specimen_names(app)
    assert not app.error and not app.exception


def test_edit_as_json_copies_the_preset(app):
    app.radio(key="preset_id").set_value("rule-30").run()
    button(app, "Edit as JSON").click().run()
    assert source(app).value == "json"
    assert json.loads(app.text_area(key="json_text").value)["name"] == "Rule 30"
    assert "Elementary rule 30" in texts(app)


def test_switching_to_json_prefills_the_current_preset(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    source(app).set_value("json").run()
    assert json.loads(app.text_area(key="json_text").value)["name"] == "Forest Fire"


def test_invalid_json_is_explained(app):
    use_json(app, '{"name": "x", ')
    assert "This is not valid JSON (line 1" in app.error[0].value
    assert "appears here once it has no errors" in texts(app)


def test_errors_point_to_the_field(app):
    data = json.loads(preset_path("forest-fire").read_text(encoding="utf-8"))
    data["rules"][0]["to"] = "burning"
    data["grid"]["height"] = 0
    use_json(app, json.dumps(data))
    error = app.error[0].value
    assert "`rules[0].to` Rule 1 uses the state 'burning'" in error
    assert "`grid.height`" in error
    assert not app.get("download_button")


def test_warnings_do_not_block(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    data["rules"].append({"from": "dead", "to": "dead"})
    use_json(app, json.dumps(data))
    assert not app.error
    assert "Rule 3 changes 'dead' into itself" in app.warning[0].value
    assert "Game of Life" in specimen_names(app)


def test_valid_json_can_be_downloaded(app):
    data = json.loads(preset_path("brians-brain").read_text(encoding="utf-8"))
    data["name"] = "My Brain"
    use_json(app, json.dumps(data))
    assert "My Brain" in specimen_names(app)
    assert len(app.get("download_button")) == 1
    code = app.code[0].value
    assert json.loads(code)["name"] == "My Brain"


def test_empty_json_gives_directions(app):
    use_json(app, "   ")
    assert "No definition yet" in texts(app)
    assert not app.error


def test_build_starts_from_a_blank_form(app):
    source(app).set_value("build").run()
    assert not app.exception
    assert app.text_input(key="f_name").value == "My automaton"
    assert "There are no rules" in app.warning[0].value


# --- state handling (regressions found when running the app) --------------------------------


@pytest.fixture
def streamlit_warnings():
    """Warnings Streamlit logs about widget state (e.g. value set twice)."""
    records = []

    class Collect(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    logger = logging.getLogger("streamlit.elements.lib.policies")
    handler = Collect(level=logging.WARNING)
    logger.addHandler(handler)
    yield records
    logger.removeHandler(handler)


def test_interactions_do_not_trigger_state_warnings(app, streamlit_warnings):
    app.radio(key="preset_id").set_value("rule-30").run()
    button(app, "Edit as JSON").click().run()
    source(app).set_value("preset").run()
    source(app).set_value("build").run()
    source(app).set_value("json").run()
    assert not app.exception
    assert streamlit_warnings == []


def test_json_edits_survive_looking_at_a_known_automaton(app):
    use_json(app, '{"name": "draft in progress"')
    source(app).set_value("preset").run()
    source(app).set_value("json").run()
    assert app.text_area(key="json_text").value == '{"name": "draft in progress"'


def test_chosen_known_automaton_survives_switching_away(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    source(app).set_value("build").run()
    source(app).set_value("preset").run()
    assert app.radio(key="preset_id").value == "forest-fire"
    assert "Forest Fire" in specimen_names(app)


# --- describe -------------------------------------------------------------------------------


def describe(at, text):
    source(at).set_value("describe").run()
    at.text_area(key="describe_text").input(text).run()
    assert not at.exception
    return at


def slip_reading(at) -> str:
    """The lab's copy on the order slip, or "" when nothing could be read."""
    return next((h.value for h in at.get("html") if 'class="cl-slip-reading"' in h.value), "")


def test_describe_is_offered_first_and_starts_blank(app):
    assert source(app).options[0] == "Describe"
    source(app).set_value("describe").run()
    assert not app.exception and not app.error
    assert "start from one of these" in texts(app)
    assert "No definition yet. Describe an automaton in English" in texts(app)
    assert slip_reading(app) == ""


@pytest.mark.parametrize("name", EXAMPLES)
def test_describe_examples_are_read_without_messages(app, name):
    result = parse(EXAMPLES[name])
    assert result.ok and not result.warnings
    source(app).set_value("describe").run()
    button(app, name).click().run()
    assert app.text_area(key="describe_text").value == EXAMPLES[name]
    assert not app.exception and not app.error and not app.warning
    assert "How it was read" in slip_reading(app)
    assert not run_button(app).disabled


def test_describe_says_how_the_text_was_read_and_what_was_filled_in(app):
    describe(app, "Cells are dead or alive.\nDead cells with 3 alive neighbours become alive.")
    reading, filled = slip_reading(app).split("Filled in for you")
    assert "A dead cell becomes alive if it has exactly 3 alive neighbours." in reading
    assert "surrounding cells" in filled


def test_the_complete_description_is_on_the_slip_and_reads_back(app):
    describe(app, "Cells are dead or alive.\nDead cells with 3 alive neighbours become alive.")
    text = next(c.value for c in app.code if c.value.startswith("Call it"))
    assert "The grid is 40 x 30, edges wrap around." in text  # what was filled in is said
    describe(app, text)
    assert not app.error and not app.warning
    assert text in [c.value for c in app.code]


def test_the_slip_says_why_there_is_no_complete_description(app):
    describe(
        app,
        "Cells are dead, alive or old.\n"
        "A dead cell with 1 alive neighbour and 1 old neighbour stays dead.\n"
        "A dead cell with at least 1 alive neighbour becomes alive.",
    )
    assert not app.error
    assert "which has two meanings in a sentence" in texts(app)
    assert not run_button(app).disabled


def test_describe_errors_are_on_the_slip_once_and_block_running(app):
    describe(app, "Cells are dead or alive.\nA dead cell becomes *burning* somehow.")
    assert len(app.error) == 1
    assert r"becomes \*burning\* somehow" in app.error[0].value  # shown as typed, not formatted
    assert slip_reading(app) == ""
    assert "Fix the description in step 1" in texts(app)
    assert not [b for b in app.button if b.label.startswith("Run ") and not b.disabled]


def test_marks_say_what_every_phrase_was_read_as():
    text = (
        "Cells are dead or alive.\nA live cell with 1 live neighbour dies on a whim.\n"
        "A live cell with 1 live neighbour dies. The grid is 40 by 30. A 50 by 50 grid."
    )
    pieces = marks(parse(text))
    assert "".join(piece for piece, _ in pieces) == text
    assert [(piece, mark) for piece, mark in pieces if mark] == [
        ("Cells are dead or alive", "states"),
        ("A live cell with 1 live neighbour dies on a whim", "fix"),
        ("A live cell with ", "rule"),
        ("1 live neighbour", "when"),
        (" dies", "rule"),
        ("40 by 30", "world"),
        ("50 by 50", "fix"),  # contradicts the size before it
    ]


@pytest.mark.parametrize(
    "text",
    [
        *EXAMPLES.values(),
        "Cyclic automaton with 5 states and threshold 3. Call it Spirals.",
        "Cells are dead or alive. A dead cell has a 5% chance of becoming alive.",
        "Cells are A or B, wrapping. Each cell takes the majority state of its 8 neighbours.",
        "B9/S23",
        "Rule 300 or a cyclic automaton",
        "",
    ],
)
def test_every_kind_of_span_has_a_mark(text):
    pieces = marks(parse(text))
    assert "".join(piece for piece, _ in pieces) == text
    assert {mark for _, mark in pieces} <= {None, *(mark for mark, _, _ in MARKS)}


def test_the_marked_text_is_on_the_slip_with_its_legend(app):
    describe(app, "Cells are dead or alive.\nMake it <b>pretty</b>.")
    marked = next(h.value for h in app.get("html") if 'class="cl-slip-marked"' in h.value)
    assert '<mark class="cl-mark-fix">Make it &lt;b&gt;pretty&lt;/b&gt;</mark>' in marked
    assert ">To fix<" in marked and ">Cell types<" in marked and ">Condition<" not in marked


def test_described_automaton_runs(app):
    describe(app, EXAMPLES["Forest fire"])
    run_button(app).click().run()
    assert not app.exception
    assert app.session_state["run"].last_generation == 50


def test_the_described_start_is_the_first_world(app):
    text = (
        "Cells are dead or alive, on a 9 by 9 grid. Dead cells with 1 live neighbour become alive."
    )
    describe(app, text + "\nStart with this pattern:\n###")
    assert "a 3 x 1 pattern in the centre" in slip_reading(app).lower()
    assert "alive<b>3</b>" in re.sub(r"\s+", "", texts(app))
    describe(app, text + " Start with one live cell in the centre.")
    assert "alive<b>1</b>" in re.sub(r"\s+", "", texts(app))


def test_a_named_pattern_is_the_first_world(app):
    life = "Cells are dead or alive. B3/S23. The grid is 30 x 20. Start with "
    describe(app, life + "a glider at row 5, column 5.")
    assert "a glider at row 5, column 5" in slip_reading(app).lower()
    assert "alive<b>5</b>" in re.sub(r"\s+", "", texts(app))
    describe(app, life + "a glider at (5, 7).")
    app.button(key=next(b.key for b in app.button if b.label == "Row 7, column 5")).click().run()
    assert "a glider at row 7, column 5" in slip_reading(app).lower()


def test_description_survives_switching_source_and_page(app, streamlit_warnings):
    text = EXAMPLES["Forest fire"]
    describe(app, text)
    source(app).set_value("preset").run()
    source(app).set_value("describe").run()
    assert app.text_area(key="describe_text").value == text
    app.switch_page("app_pages/saved_runs.py").run()
    app.switch_page("app_pages/lab.py").run()
    assert not app.exception
    assert app.text_area(key="describe_text").value == text
    assert streamlit_warnings == []


def test_description_can_be_edited_in_the_form_or_as_json(app, streamlit_warnings):
    describe(app, EXAMPLES["Rock, paper, scissors"])
    button(app, "Edit in the form").click().run()
    assert source(app).value == "build"
    assert app.number_input(key="f_width").value == 60
    source(app).set_value("describe").run()
    button(app, "Edit as JSON").click().run()
    assert source(app).value == "json"
    states = json.loads(app.text_area(key="json_text").value)["states"]
    assert [s["name"] for s in states] == ["rock", "paper", "scissors"]
    assert not app.exception and streamlit_warnings == []


# --- questions ------------------------------------------------------------------------------

UNCLEAR = (
    "Cells are dead or alive.\nOnly adjacent cells count.\n"
    "A dead cell with 1 live neighbour becomes alive."
)


def test_a_question_is_answered_with_a_click_and_undone(app):
    describe(app, UNCLEAR)
    assert [e.value for e in app.error if "adjacent cells" in e.value] and len(app.error) == 1
    assert slip_reading(app) == ""  # nothing runs before the answer
    button(app, "The 4 orthogonal cells").click().run()
    assert app.text_area(key="describe_text").value == UNCLEAR.replace(
        "adjacent cells", "the 4 orthogonal cells"
    )
    assert not app.exception and not app.error
    assert "4 cells above" in slip_reading(app)
    assert not run_button(app).disabled
    button(app, "Undo the last answer").click().run()
    assert app.text_area(key="describe_text").value == UNCLEAR
    assert "Undo the last answer" not in [b.label for b in app.button]


def test_undo_goes_back_through_several_answers_until_the_text_is_edited(app):
    text = UNCLEAR + "\nThe grid is 40 by 30. The grid is 50 by 50."
    describe(app, text)
    assert len(app.error) == 2
    button(app, "The 8 surrounding cells").click().run()
    button(app, 'Use "50 by 50"').click().run()
    assert not app.error and "50 x 50" in slip_reading(app)
    button(app, "Undo the last answer").click().run()
    button(app, "Undo the last answer").click().run()
    assert app.text_area(key="describe_text").value == text
    button(app, "The 8 surrounding cells").click().run()
    app.text_area(key="describe_text").input(text + " ").run()
    assert "Undo the last answer" not in [b.label for b in app.button]


def test_a_quick_fix_shows_what_the_user_typed_as_typed(app):
    describe(app, UNCLEAR.replace("Only adjacent cells count.\n", "") + " A liv cell dies.")
    button(app, 'Change "liv" to "live"').click().run()
    assert app.text_area(key="describe_text").value.endswith("A live cell dies.")
    assert not app.error


def test_a_warning_with_a_fix_does_not_block_running(app):
    describe(
        app,
        "Cells are dead or alive. A dead cell with 3 live neighbours becomes alive. "
        "A live cell survives with 2 or 3 live neighbours.",
    )
    assert len(app.warning) == 1 and not app.error and not run_button(app).disabled
    button(app, 'Add "otherwise it dies"').click().run()
    assert not app.warning and "becomes dead if it has fewer than 2" in slip_reading(app)


def test_other_errors_are_shown_next_to_questions(app):
    describe(app, UNCLEAR + "\nMake it *pretty*.")
    assert len(app.error) == 2
    assert sum(r"\*pretty\*" in e.value for e in app.error) == 1
    button(app, "The 8 surrounding cells").click().run()
    assert len(app.error) == 1 and slip_reading(app) == ""


def test_fix_by_leaving_an_unread_sentence_out_and_undo(app):
    intro = "I want to simulate a fire in a forest. "
    rest = "Cells are empty, tree or fire. Fire becomes empty."
    describe(app, intro + rest)
    assert app.error[0].proto.title == "Can't read this sentence"
    button(app, "Leave this sentence out").click().run()
    assert app.text_area(key="describe_text").value == rest
    assert not app.exception and not app.error and not run_button(app).disabled
    button(app, "Undo the last answer").click().run()
    assert app.text_area(key="describe_text").value == intro + rest


def test_fix_that_may_lose_a_rule_says_so(app):
    describe(app, "Cells are ready, firing or tired. After firing, a cell is tired.")
    assert "Leaving it out can change the automaton" in app.error[0].value
    assert "Leave it out anyway" in [b.label for b in app.button]


# --- edit in English ------------------------------------------------------------------------


def slip_text(at) -> str:
    return at.text_area(key="describe_text").value


def json_of(at) -> dict:
    """The definition the slip hands on, by way of the JSON editor."""
    button(at, "Edit as JSON").click().run()
    return json.loads(at.text_area(key="json_text").value)


@pytest.mark.parametrize("preset", preset_ids())
def test_a_known_automaton_becomes_text_with_its_looks(app, preset):
    app.radio(key="preset_id").set_value(preset).run()
    button(app, "Edit in English").click().run()
    assert source(app).value == "describe"
    assert not app.exception and not app.error and not app.warning
    assert "Bring back my text" not in [b.label for b in app.button]
    original = json.loads(preset_path(preset).read_text(encoding="utf-8"))
    assert json_of(app)["states"] == original["states"]


def test_colours_survive_changing_the_text(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    button(app, "Edit in English").click().run()
    text = slip_text(app).replace("empty, tree or fire", "empty, tree, fire or ash")
    app.text_area(key="describe_text").input(text).run()
    assert not app.error
    states = json_of(app)["states"]
    original = json.loads(preset_path("forest-fire").read_text(encoding="utf-8"))["states"]
    assert states[:3] == original and states[3]["name"] == "ash"
    assert len({s["color"] for s in states}) == len({s["symbol"] for s in states}) == 4


def test_a_new_description_does_not_keep_the_old_colours(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    button(app, "Edit in English").click().run()
    app.text_area(key="describe_text").input("").run()
    app.text_area(key="describe_text").input(EXAMPLES["Forest fire"]).run()
    fresh = automaton_to_dict(parse(EXAMPLES["Forest fire"]).automaton)
    assert json_of(app)["states"] == fresh["states"]


def test_the_form_and_json_become_text(app, streamlit_warnings):
    button(app, "Edit in the form").click().run()
    app.number_input(key="f_width").set_value(77).run()
    button(app, "Edit in English").click().run()
    assert "The grid is 77 x 30" in slip_text(app)
    button(app, "Edit as JSON").click().run()
    data = json.loads(app.text_area(key="json_text").value)
    data["grid"]["width"] = 55
    app.text_area(key="json_text").input(json.dumps(data)).run()
    button(app, "Edit in English").click().run()
    assert "The grid is 55 x 30" in slip_text(app)
    assert not app.exception and not app.error and streamlit_warnings == []


def test_what_has_no_text_says_why(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    data["default_state"] = "alive"
    source(app).set_value("json").run()
    app.text_area(key="json_text").input(json.dumps(data)).run()
    edit = button(app, "Edit in English")
    assert edit.disabled and "dead would be the default cell type" in edit.help


def test_the_users_own_text_can_be_brought_back(app):
    mine = EXAMPLES["Rock, paper, scissors"]
    describe(app, mine)
    for preset in ("brians-brain", "voter"):  # also after writing over it twice
        source(app).set_value("preset").run()
        app.radio(key="preset_id").set_value(preset).run()
        button(app, "Edit in English").click().run()
        assert slip_text(app) != mine
    button(app, "Bring back my text").click().run()
    assert slip_text(app) == mine
    assert "Bring back my text" not in [b.label for b in app.button]


def test_bringing_back_does_not_lose_later_changes(app):
    mine = EXAMPLES["Rock, paper, scissors"]
    describe(app, mine)
    source(app).set_value("preset").run()
    button(app, "Edit in English").click().run()
    changed = slip_text(app).replace("40 x 30", "50 x 50")
    app.text_area(key="describe_text").input(changed).run()
    button(app, "Bring back my text").click().run()
    assert slip_text(app) == mine
    button(app, "Bring back my text").click().run()
    assert slip_text(app) == changed


# --- form builder ---------------------------------------------------------------------------


def group(at, key):
    return next(b for b in at.get("button_group") if b.key == key)


def open_in_form(at, preset_id):
    at.radio(key="preset_id").set_value(preset_id).run()
    button(at, "Edit in the form").click().run()
    assert source(at).value == "build"
    return at


def test_known_automaton_opens_in_the_form(app):
    open_in_form(app, "forest-fire")
    assert app.text_input(key="f_name").value == "Forest Fire"
    assert group(app, "f_boundary").value == "fixed"
    assert app.selectbox(key="f_fixed").value == "empty"
    assert "Forest Fire" in specimen_names(app)
    assert not app.error


def test_form_changes_show_in_the_summary(app):
    open_in_form(app, "game-of-life")
    app.text_input(key="f_name").input("Small Life").run()
    app.number_input(key="f_width").set_value(12).run()
    group(app, "f_neighborhood").set_value("von_neumann").run()
    shown = texts(app)
    assert "Small Life" in specimen_names(app)
    assert "12 x 30, edges wrap around" in shown
    assert "The 4 cells above, below, left and right" in shown


def test_elementary_neighbourhood_asks_for_a_rule_number(app):
    source(app).set_value("build").run()
    group(app, "f_neighborhood").set_value("elementary").run()
    app.number_input(key="f_code").set_value(90).run()
    assert app.number_input(key="f_height").disabled
    shown = texts(app)
    assert "Elementary rule 90" in shown and "81" not in shown
    assert not app.error


def test_form_edits_survive_switching_away(app):
    source(app).set_value("build").run()
    app.text_input(key="f_name").input("Kept").run()
    source(app).set_value("preset").run()
    source(app).set_value("build").run()
    assert app.text_input(key="f_name").value == "Kept"


def test_form_to_json_and_back(app):
    open_in_form(app, "brians-brain")
    app.text_input(key="f_name").input("Brain v2").run()
    button(app, "Edit as JSON").click().run()
    assert source(app).value == "json"
    assert json.loads(app.text_area(key="json_text").value)["name"] == "Brain v2"
    button(app, "Edit in the form").click().run()
    assert source(app).value == "build"
    assert app.text_input(key="f_name").value == "Brain v2"


def test_json_the_form_cannot_show_keeps_the_button_disabled(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    data["rules"][1]["when"] = {"all": [{"count": "alive", "eq": 3}, {"count": "dead", "ge": 1}]}
    use_json(app, json.dumps(data))
    edit = button(app, "Edit in the form")
    assert edit.disabled
    assert "combines several conditions" in edit.help


def test_builder_flows_do_not_trigger_state_warnings(app, streamlit_warnings):
    open_in_form(app, "rule-30")
    group(app, "f_neighborhood").set_value("moore").run()
    group(app, "f_boundary").set_value("wrap").run()
    source(app).set_value("json").run()
    source(app).set_value("build").run()
    assert not app.exception
    assert streamlit_warnings == []


def test_clear_the_form_resets_only_the_form(app):
    use_json(app, '{"name": "json draft"')
    source(app).set_value("preset").run()
    open_in_form(app, "forest-fire")
    app.text_input(key="f_name").input("To be cleared").run()
    next(b for b in app.button if b.key == "clear_form").click().run()
    assert app.text_input(key="f_name").value == "My automaton"
    assert group(app, "f_boundary").value == "wrap"
    assert "My automaton" in specimen_names(app)
    assert "There are no rules" in app.warning[0].value
    # the other sources keep their own state
    source(app).set_value("preset").run()
    assert app.radio(key="preset_id").value == "forest-fire"
    source(app).set_value("json").run()
    assert app.text_area(key="json_text").value == '{"name": "json draft"'


# --- initial world, run, viewer, saved runs -------------------------------------------------


def open_saved_runs(at):
    at.switch_page("app_pages/saved_runs.py").run()
    assert not at.exception
    return at


def run_button(at):
    return next(b for b in at.button if b.label.startswith("Run "))


def headline(at):
    """The stage header, as "**Name**: generation g of n." (the format the tests compare with)."""
    head = next(h.value for h in at.get("html") if "cl-stage-head" in h.value)
    name = re.search(r'cl-name"[^>]*>([^<]*)<', head).group(1).replace("&#x27;", "'")
    status = re.search(r'cl-gen">([^<]*)<', head).group(1)
    return f"**{name}**: {status[0].lower()}{status[1:]}."


NOISY = {
    "name": "Noisy",
    "grid": {"width": 12, "height": 10},
    "states": [
        {"name": "off", "symbol": ".", "color": "#F3F5F8"},
        {"name": "on", "symbol": "#", "color": "#2E2A5C"},
    ],
    "default_state": "off",
    "rules": [{"from": "off", "to": "on", "probability": 0.1}, {"from": "on", "to": "off"}],
}


def test_world_tab_previews_the_initial_world(app):
    assert app.tabs[0].label == "World"
    assert headline(app) == "**Game of Life**: initial world, not run yet."
    assert app.session_state["run"] is None if "run" in app.session_state else True


def test_run_and_browse_generations(app):
    assert run_button(app).label == "Run 50 generations"
    run_button(app).click().run()
    assert not app.exception
    assert app.session_state["run"].last_generation == 50
    assert headline(app) == "**Game of Life**: generation 50 of 50."
    dead = app.session_state["run"].population_table()[50, 0]
    assert dead > 1000 and f"dead<b>{dead:,}</b>" in texts(app)
    app.select_slider(key="run_view").set_value(10).run()
    assert headline(app) == "**Game of Life**: generation 10 of 50."
    assert "Cells: " in texts(app) and "dead<b>" in texts(app)


def test_continue_extends_the_run(app):
    run_button(app).click().run()
    button(app, "Continue").click().run()
    assert app.session_state["run"].last_generation == 100
    assert headline(app) == "**Game of Life**: generation 100 of 100."


def test_gif_menu_is_there_once_there_is_a_run(app):
    def downloads():
        return [b.label for b in app.get("download_button")]

    assert "Download GIF" not in downloads()
    run_button(app).click().run()
    assert "Download GIF" in downloads()
    assert "51 frames: every generation." in [c.value for c in app.caption]
    app.segmented_control(key="r_gif_speed").set_value("Fast").run()
    button(app, "Continue").click().run()
    assert not app.exception
    assert app.segmented_control(key="r_gif_speed").value == "Fast"
    assert "101 frames: every generation." in [c.value for c in app.caption]


def test_save_and_open_a_run(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    app.number_input(key="r_generations").set_value(12).run()
    run_button(app).click().run()
    button(app, "Save run").click().run()
    saved = app.success[0].value
    assert re.fullmatch(
        r"Saved: Game of Life, 12 generations, \d{1,2} \w{3} \d{4}, \d\d:\d\d\. "
        r"Find it under Saved runs\.",
        saved,
    ), saved
    assert len(list(tmp_path.iterdir())) == 1
    run_button(app).click().run()  # a new run replaces the shown one
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert not app.exception
    assert app.session_state["page"] == "", "Open run returns to the Lab page"
    assert app.session_state["run"].last_generation == 12
    opened = app.success[0].value
    assert re.fullmatch(
        r"Opened: Game of Life, 12 generations, \d{1,2} \w{3} \d{4}, \d\d:\d\d\.", opened
    )
    assert "_game-of-life" not in opened  # no folder names in messages


def panel_status(at) -> str:
    """The control panel's status sentence (the lamp's words)."""
    status = next(h.value for h in at.get("html") if 'class="cl-status"' in h.value)
    return re.sub(r"<[^>]+>", "", status)


def test_control_panel_says_what_the_stage_holds(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    assert panel_status(app) == "Not grown yet"
    run_button(app).click().run()
    assert panel_status(app) == "Grown to generation 50, not saved"
    button(app, "Save run").click().run()
    assert panel_status(app) == "Grown to generation 50, saved"
    button(app, "Continue").click().run()
    assert panel_status(app) == "Grown to generation 100, not saved", "saved only up to 50"
    app.segmented_control(key="w_kind").set_value("centre").run()
    assert panel_status(app) == "Settings changed since the last run"


def test_saved_runs_are_a_shelf_of_dishes(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    app.number_input(key="r_generations").set_value(5).run()
    run_button(app).click().run()
    button(app, "Save run").click().run()
    app.radio(key="preset_id").set_value("rule-30").run()
    run_button(app).click().run()
    button(app, "Save run").click().run()
    open_saved_runs(app)
    shelf = app.radio(key="open_choice")
    names = [o.split("  \n")[:2] for o in shelf.options]
    assert names == [["**Rule 30**", "5 generations"], ["**Game of Life**", "5 generations"]]
    life, rule = sorted(str(f) for f in tmp_path.iterdir())
    assert shelf.value == rule, "the newest run is picked"
    dishes = next(
        h.value for h in app.get("html") if "open_choice [role=radiogroup] > div:nth" in h.value
    )
    assert dishes.count("data:image/png;base64,") == 2  # each run's own culture
    shelf.set_value(life).run()
    button(app, "Open run").click().run()
    assert app.session_state["run"].automaton.name == "Game of Life"
    assert app.session_state["run"].last_generation == 5


def test_shelf_can_be_searched_and_filtered(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    app.number_input(key="r_generations").set_value(5).run()
    run_button(app).click().run()
    button(app, "Save run").click().run()
    app.radio(key="preset_id").set_value("rule-30").run()
    run_button(app).click().run()
    button(app, "Save run").click().run()
    open_saved_runs(app)
    app.text_input(key="shelf_query").input("life").run()
    shelf = app.radio(key="open_choice")
    assert [o.split("  \n")[0] for o in shelf.options] == ["**Game of Life**"]
    assert shelf.value.endswith("game-of-life"), "the pick follows the filter"
    app.text_input(key="shelf_query").input("").run()
    app.get("button_group")[0].set_value(["Rule 30"]).run()  # the automaton chips
    assert [o.split("  \n")[0] for o in app.radio(key="open_choice").options] == ["**Rule 30**"]
    app.text_input(key="shelf_query").input("life").run()
    assert "No saved run matches" in texts(app)
    assert not app.exception


def test_discarding_a_run_deletes_its_folder(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    app.number_input(key="r_generations").set_value(5).run()
    run_button(app).click().run()
    button(app, "Save run").click().run()
    open_saved_runs(app)
    discard_button(app).click().run()
    assert list(tmp_path.iterdir()) == []
    assert re.fullmatch(r"Discarded: Game of Life, 5 generations, .+\.", app.success[0].value)
    assert "No saved runs yet" in texts(app)
    assert "folder" not in app.session_state["run"].meta, "saved anew next time"
    assert not app.exception


def discard_button(at):
    return next(b for b in at.button if (b.key or "").startswith("discard_run_"))


def test_discarding_closes_its_popover_and_a_second_click_deletes_nothing(
    app, tmp_path, monkeypatch
):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    app.number_input(key="r_generations").set_value(5).run()
    for _ in range(2):
        run_button(app).click().run()
        button(app, "Save run").click().run()
    open_saved_runs(app)
    app.session_state["discard_menu"] = True  # opened by the user
    first = discard_button(app)
    first.click().run()
    assert app.session_state["discard_menu"] is False
    assert len(list(tmp_path.iterdir())) == 1
    assert discard_button(app).key != first.key, "a double click can not reach the next run"


def test_a_discarded_run_is_not_saved_any_more(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    run_button(app).click().run()
    button(app, "Save run").click().run()
    assert panel_status(app) == "Grown to generation 50, saved"
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert panel_status(app) == "Grown to generation 50, saved"
    open_saved_runs(app)
    discard_button(app).click().run()
    app.switch_page("app_pages/lab.py").run()
    assert panel_status(app) == "Grown to generation 50, not saved"


def test_a_run_whose_script_was_ended_by_a_click_is_shown_by_the_next_one(app):
    run_button(app).click().run()
    app.session_state["view_gen"] = 7
    run = app.session_state["run"]
    run.advance(50)  # as left by Continue when another tab was clicked meanwhile
    app.session_state["growth"].done = (run, app.session_state["run_context"])
    app.run()
    assert headline(app).endswith("generation 100 of 100.")
    assert panel_status(app) == "Grown to generation 100, not saved"
    app.session_state["view_gen"] = 7
    app.run()
    assert headline(app).endswith("generation 7 of 100."), "once only"


def test_one_dimensional_automata_start_from_a_centre_cell(app):
    app.radio(key="preset_id").set_value("rule-30").run()
    assert group(app, "w_kind").value == "centre"
    run_button(app).click().run()
    assert headline(app) == "**Rule 30**: generation 50 of 50."
    assert "time runs downwards" in texts(app)


def test_known_automaton_starts_from_its_suggested_world(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    assert group(app, "w_kind").value == "random"
    assert app.number_input(key="w_p_tree").value == 0.55
    assert app.number_input(key="w_p_fire").value == 0.005


def test_json_suggested_world_is_used_and_updates_when_edited(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    use_json(app, json.dumps(data | {"initial_world": {"kind": "centre", "state": "alive"}}))
    assert group(app, "w_kind").value == "centre"
    world = {"kind": "text", "text": "###"}
    app.text_area(key="json_text").input(json.dumps(data | {"initial_world": world})).run()
    assert group(app, "w_kind").value == "text"
    assert app.text_area(key="w_text").value == "###"


def test_text_world_errors_disable_running(app):
    group(app, "w_kind").set_value("text").run()
    app.text_area(key="w_text").input("#x#").run()
    assert "unknown symbol x" in app.error[0].value
    assert run_button(app).disabled


def test_random_rules_ask_for_a_seed_and_show_only_stored_generations(app):
    use_json(app, json.dumps(NOISY))
    assert app.number_input(key="r_seed").value == 1
    group(app, "r_history").set_value("final").run()
    run_button(app).click().run()
    assert not app.exception
    assert app.select_slider(key="run_view").options == ["0", "50"]
    assert "only the stored generations can be shown" in texts(app)


def test_changing_the_automaton_previews_its_world_and_keeps_the_run(app):
    run_button(app).click().run()
    app.radio(key="preset_id").set_value("brians-brain").run()
    assert headline(app) == "**Brian's Brain**: initial world for the current settings."
    assert not [b for b in app.button if b.label in ("Save run", "Continue")]
    app.radio(key="preset_id").set_value("game-of-life").run()
    assert headline(app) == "**Game of Life**: generation 50 of 50."


def test_changing_the_world_settings_shows_the_new_initial_world(app):
    run_button(app).click().run()
    app.number_input(key="w_seed").set_value(7).run()
    assert "initial world for the current settings" in headline(app)
    app.number_input(key="w_seed").set_value(1).run()  # back to the settings of the run
    assert headline(app) == "**Game of Life**: generation 50 of 50."


def by_key(at, key):
    return next(b for b in at.button if b.key == key)


def test_initial_world_shows_the_mix_and_a_new_seed(app):
    mix = next(h.value for h in app.get("html") if 'class="cl-mix"' in h.value)
    assert "alive <b>30%</b>" in mix and "dead <b>70%</b>" in mix
    button(app, "New seed").click().run()
    seed = app.number_input(key="w_seed").value
    assert seed != 1
    assert app.session_state["_saved_w_seed"] == seed, "kept while the step is hidden"
    app.radio(key="preset_id").set_value("forest-fire").run()
    app.number_input(key="w_p_fire").set_value(0.6).run()  # 55% trees + 60% fire
    assert not [h for h in app.get("html") if 'class="cl-mix"' in h.value], "no strip over 100%"
    assert not app.exception
    assert any("more than 1" in e.value or "100" in e.value for e in app.error)


def test_text_world_lists_its_symbols_as_stain_chips(app):
    group(app, "w_kind").set_value("text").run()
    key = next(h.value for h in app.get("html") if "cl-world-key" in h.value)
    assert key.count('class="cl-chip"') == 2 and "(default)" in key
    app.radio(key="preset_id").set_value("forest-fire").run()
    group(app, "w_kind").set_value("text").run()
    assert app.text_area(key="w_text").placeholder == ".T.\n..T\nTTT", "its own symbols"


def test_blank_text_world_is_a_hint_not_an_error(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    group(app, "w_kind").set_value("text").run()
    assert app.text_area(key="w_text").value == ""
    assert not app.error, "nothing typed yet is not a mistake"
    assert "Type the world here" in texts(app)
    assert run_button(app).disabled
    app.text_area(key="w_text").input("T#").run()
    assert r"unknown symbol \#" in app.error[0].value, "real mistakes still get the error tag"


def test_arrow_buttons_step_through_generations(app):
    run_button(app).click().run()
    assert by_key(app, "view_next").disabled  # already at the last generation
    by_key(app, "view_prev").click().run()
    by_key(app, "view_prev").click().run()
    assert headline(app) == "**Game of Life**: generation 48 of 50."
    by_key(app, "view_next").click().run()
    assert headline(app) == "**Game of Life**: generation 49 of 50."


def test_play_pause_resume_and_skip(app):
    run_button(app).click().run()
    app.select_slider(key="run_view").set_value(10).run()
    by_key(app, "play_pause").click().run()
    assert app.session_state["play_state"] == "playing"
    assert by_key(app, "play_pause").label == "Pause"
    assert group(app, "play_delay").disabled  # speed fixed while playing
    # while playing the slider is replaced by a progress bar (see _player)
    assert not [s for s in app.select_slider if s.key == "run_view"]
    by_key(app, "play_pause").click().run()
    assert app.session_state["play_state"] == "paused"
    assert by_key(app, "play_pause").label == "Resume"
    assert not group(app, "play_delay").disabled  # editable while paused
    group(app, "play_delay").set_value(0.5).run()
    by_key(app, "skip_end").click().run()
    assert headline(app) == "**Game of Life**: generation 50 of 50."
    assert app.session_state["play_state"] == "stopped"
    assert by_key(app, "play_pause").label == "Play"


def test_play_at_the_end_starts_again_from_the_beginning(app):
    run_button(app).click().run()
    by_key(app, "play_pause").click().run()
    # the first frame after pressing Play already shows generation 1
    assert headline(app) == "**Game of Life**: generation 1 of 50."


def test_run_flows_do_not_trigger_state_warnings(app, streamlit_warnings, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    group(app, "w_kind").set_value("centre").run()
    group(app, "r_history").set_value("every").run()
    run_button(app).click().run()
    app.select_slider(key="run_view").set_value(20).run()
    source(app).set_value("json").run()
    source(app).set_value("preset").run()
    assert group(app, "w_kind").value == "centre"  # kept while the step was redrawn
    assert not app.exception
    assert streamlit_warnings == []


def test_opening_a_saved_run_shows_the_world_tab(app, tmp_path, monkeypatch, streamlit_warnings):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    run_button(app).click().run()
    button(app, "Save run").click().run()
    app.session_state["result_tab"] = "Definition"  # the user was looking at another tab
    app.run()
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert app.session_state["result_tab"] == "World"
    assert not app.exception and streamlit_warnings == []


def test_running_from_another_tab_shows_the_world_tab(app):
    app.session_state["result_tab"] = "Definition"
    app.run()
    run_button(app).click().run()
    assert app.session_state["result_tab"] == "World"


def test_skip_while_playing_goes_to_the_end(app):
    """Regression: Skip during playback used to stop at the current generation (in the browser
    the old slider position was sent back with the click). While playing there is no slider."""
    run_button(app).click().run()
    app.select_slider(key="run_view").set_value(5).run()
    by_key(app, "play_pause").click().run()
    assert app.session_state["play_state"] == "playing"
    by_key(app, "skip_end").click().run()
    assert headline(app) == "**Game of Life**: generation 50 of 50."
    assert app.select_slider(key="run_view").value == 50
    assert by_key(app, "skip_end").disabled


def test_too_many_generations_are_explained_and_block_running(app):
    """Regression: a value over the limit used to stay in the field while 50 was used."""
    app.number_input(key="r_generations").set_value(20000).run()
    assert "Enter 10,000 generations or fewer" in app.error[0].value
    assert run_button(app).disabled
    app.number_input(key="r_generations").set_value(0).run()
    assert "1 generation or more" in app.error[0].value and run_button(app).disabled
    app.number_input(key="r_generations").set_value(10000).run()
    assert not app.error and not run_button(app).disabled


def test_arrow_buttons_have_text_labels(app):
    run_button(app).click().run()
    assert by_key(app, "view_prev").label == "Previous"
    assert by_key(app, "view_next").label == "Next"


# --- Analysis tab ---------------------------------------------------------------------------


def ask(at, question, **inputs):
    """Choose a question, fill its inputs (by widget key), press Ask."""
    group(at, "q_kind").set_value(question).run()
    for key, value in inputs.items():
        if key == "q_pattern":
            at.text_area(key=key).input(value).run()
        else:
            find = {"q_state": at.selectbox, "q_turn": at.checkbox}.get(key, at.number_input)
            find(key=key).set_value(value).run()
    by_key(at, "ask").click().run()
    assert not at.exception
    return at


def badges(at):
    return [m.value for m in at.markdown if "-badge[" in m.value]


def test_analysis_tab_waits_for_a_run(app):
    assert [t.label for t in app.tabs] == ["World", "Analysis", "Definition", "JSON"]
    assert "Run the automaton, then ask them here." in texts(app)
    assert not [b for b in app.button if b.key == "ask"]


def test_ask_state_after_n_inside_the_run(app):
    run_button(app).click().run()
    ask(app, "state_after", q_n=10)
    run = app.session_state["run"]
    assert [a.question for a in run.analyses] == ["state_after"]
    assert run.last_generation == 50  # asking never changes the run
    assert "Generation 10: " in texts(app)
    assert any("Answered" in b for b in badges(app))
    by_key(app, "answer_show").click().run()
    assert app.session_state["result_tab"] == "World"
    assert headline(app) == "**Game of Life**: generation 10 of 50."


def test_state_past_the_run_is_shown_in_the_tab(app):
    run_button(app).click().run()
    ask(app, "state_after", q_n=400)
    assert app.session_state["run"].last_generation == 50
    assert "after the end of the run" in texts(app)
    assert not [b for b in app.button if b.key == "answer_show"]


def test_every_question_can_be_asked(app):
    run_button(app).click().run()
    ask(app, "stable")
    ask(app, "cycle", q_limit=20)
    ask(app, "count", q_n=5, q_state="alive")
    ask(app, "pattern", q_pattern="##", q_turn=True)
    run = app.session_state["run"]
    assert [a.question for a in run.analyses] == ["stable", "cycle", "count", "pattern"]
    assert any("Not found within 50 generations" in b for b in badges(app))  # limit < run
    assert "4 answers, newest first" in texts(app)
    assert "Cells in state 'alive' after 5 generations" in texts(app)
    starts = ('<figure class="cl-taped"', '<div class="cl-timeline"')
    figures = [h.value for h in app.get("html") if h.value.startswith(starts)]
    assert "picked out" in "".join(figures) and "first match outlined" in "".join(figures)
    assert sum("cl-timeline" in f for f in figures) == 2  # stability and cycle


def test_notebook_invites_a_first_question(app):
    run_button(app).click().run()
    group(app, "q_kind").set_value("stable").run()
    assert "Nothing written yet." in texts(app)


def test_question_errors_are_explained(app):
    run_button(app).click().run()
    ask(app, "pattern", q_pattern="")
    assert "The pattern is empty" in texts(app)
    assert app.session_state["run"].analyses == []


@pytest.mark.parametrize("question,field", [("state_after", "q_n"), ("stable", "q_limit")])
def test_a_negative_number_is_explained_not_replaced(app, question, field):
    run_button(app).click().run()
    ask(app, question, **{field: -3})
    assert "0 or more" in app.error[0].value
    assert app.number_input(key=field).value == -3
    assert app.session_state["run"].analyses == []


def test_a_pattern_found_after_the_run_is_pictured(app):
    group(app, "w_kind").set_value("text").run()
    app.number_input(key="r_generations").set_value(2).run()
    app.text_area(key="w_text").input(".#.\n..#\n###").run()
    run_button(app).click().run()
    later = app.session_state["run"].automaton
    far = simulate(later, app.session_state["run"].stored[0], 20).generation(20)
    ask(app, "pattern", q_pattern=world_to_text(later, far))
    assert app.session_state["run"].analyses[-1].generation == 20
    assert "first match outlined" in texts(app)
    assert "after the end of the run" in texts(app)


def test_names_and_symbols_in_the_notebook_are_shown_as_typed(app):
    states = [
        {"name": "_low_", "symbol": "?", "color": "#FFFFFF"},
        {"name": "*hot*", "symbol": "h", "color": "#AA0000"},
    ]
    data = {
        "name": "Marks",
        "grid": {"width": 6, "height": 6},
        "states": states,
        "default_state": "_low_",
        "neighborhood": {"type": "moore", "radius": 1},
        "rules": [{"from": "*hot*", "to": "_low_", "when": {"count": "*hot*", "lt": 2}}],
    }
    use_json(app, json.dumps(data))
    run_button(app).click().run()
    ask(app, "count", q_state="*hot*")
    title = next(b for b in badges(app) if "Cells in state" in b)
    assert r"\*hot\*" in title
    group(app, "q_kind").set_value("pattern").run()
    symbols = next(c.value for c in app.caption if c.value.startswith("Symbols"))
    assert "any state" not in symbols, "here ? is a state's own symbol"


def test_random_rules_answers_say_this_seed_only(app):
    use_json(app, json.dumps(NOISY))
    run_button(app).click().run()
    ask(app, "cycle")
    assert any("This seed only" in b for b in badges(app))


def test_answers_are_saved_and_reopened(app, tmp_path, monkeypatch, streamlit_warnings):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    run_button(app).click().run()
    ask(app, "count", q_n=3)
    button(app, "Save run").click().run()
    app.session_state["run"] = None
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert [a.question for a in app.session_state["run"].analyses] == ["count"]
    assert "after 3 generations" in texts(app)
    assert not app.exception and streamlit_warnings == []


def test_changed_settings_hide_the_answers(app):
    run_button(app).click().run()
    ask(app, "stable")
    app.number_input(key="w_seed").set_value(7).run()
    assert "The settings have changed since the last run." in texts(app)
    app.number_input(key="w_seed").set_value(1).run()
    assert "Does the world become stable?" in texts(app)


# --- Draw -----------------------------------------------------------------------------------


def drawing(at):
    """What the drawing widget shows: its data, with the grid as rows of symbols."""
    widgets = at.get("bidi_component")
    if not widgets:
        return None
    data = json.loads(widgets[0].proto.json)
    w = data["width"]
    data["rows"] = [data["grid"][i : i + w] for i in range(0, len(data["grid"]), w)]
    return data


def test_draw_starts_from_the_text_world_and_shares_it(app, streamlit_warnings):
    group(app, "w_kind").set_value("text").run()
    app.text_area(key="w_text").input("###").run()
    group(app, "w_kind").set_value("draw").run()
    assert not app.exception
    data = drawing(app)
    assert (data["width"], data["height"]) == (40, 30)
    assert data["rows"][15] == "." * 19 + "###" + "." * 18
    assert data["names"] == ["dead", "alive"] and data["brush"] == 1  # a non-default state
    button(app, "Clear").click().run()
    assert "#" not in drawing(app)["grid"]
    group(app, "w_kind").set_value("text").run()
    assert app.text_area(key="w_text").value == "\n".join(["." * 40] * 30)
    assert streamlit_warnings == []


def test_draw_can_start_from_the_random_world(app):
    group(app, "w_kind").set_value("draw").run()
    app.get("menu_button")[0].set_value("random").run()
    assert not app.exception
    random = {"kind": "random", "probabilities": {"alive": 0.3}, "seed": 1}
    from cellab.presets import load_preset
    from cellab.ui.run_logic import build_world, drawing_text

    life = load_preset("game-of-life").automaton
    assert "\n".join(drawing(app)["rows"]) == drawing_text(life, build_world(life, random))


def test_a_drawn_world_runs_and_is_stored_as_text(app):
    group(app, "w_kind").set_value("text").run()
    app.text_area(key="w_text").input(".#.\n..#\n###").run()
    group(app, "w_kind").set_value("draw").run()
    run_button(app).click().run()
    assert not app.exception
    source_ = app.session_state["run"].world_source
    assert source_["kind"] == "draw"
    rows = source_["text"].splitlines()
    assert len(rows) == 30 and rows[14] == "." * 19 + ".#." + "." * 18
    assert drawing(app) is None  # the stage shows the run
    button(app, "Edit the drawing").click().run()
    assert drawing(app) is not None
    assert not any(b.label == "Edit the drawing" for b in app.button)


def test_shelf_labels_are_unique():
    from pathlib import Path

    from cellab.storage.runs import RunInfo
    from cellab.ui.run_panel import shelf_labels

    same = [RunInfo(Path(f"r{i}"), "Game of Life", 50, 51, f"2026-12-06T17:00:0{i}") for i in "123"]
    labels = list(shelf_labels(same).values())
    assert labels[0] == "**Game of Life**  \n50 generations  \n6 Dec 2026, 17:00"
    assert labels[1:] == [labels[0] + " (2)", labels[0] + " (3)"]


# --- Experiment page ---------------------------------------------------------------------------


def open_experiment(at):
    at.switch_page("app_pages/experiment.py").run()
    assert not at.exception
    return at


def test_experiment_compares_the_network_with_the_simulation(app):
    at = open_experiment(app)
    shown = texts(at)
    assert "predicted in one step" in shown and "simulated: the right answer" in shown
    assert [m.label for m in at.metric] == [
        "Cells right",
        "Changed cells right",
        "If nothing changed",
        "Whole world",
    ]
    assert at.metric[0].value == "100.0%"  # voter, n = 1: the one-step model is exact
    assert "On the whole test split" in shown


def test_experiment_choices_change_the_comparison(app):
    at = open_experiment(app)
    at.button_group(key="nn_automaton").set_value("game-of-life").run()
    at.button_group(key="nn_horizon").set_value(8).run()
    assert not at.exception
    assert "Generation 8, simulated" in re.sub("<[^>]+>", "", texts(at))
    seed = at.session_state["_saved_nn_seed"]
    button(at, "New world").click().run()
    assert at.session_state["_saved_nn_seed"] != seed
    # the start generation is limited so that t + n stays within the 64 stored generations
    assert at.number_input(key="nn_start").max == 64 - 8


def test_experiment_choices_survive_switching_pages(app):
    at = open_experiment(app)
    at.button_group(key="nn_automaton").set_value("rule-30").run()
    at.switch_page("app_pages/lab.py").run()
    at = open_experiment(at)
    assert at.button_group(key="nn_automaton").value == "rule-30"


def test_experiment_without_models_says_where_they_belong(app, monkeypatch, tmp_path):
    monkeypatch.setenv("CELLAB_NN_DIR", str(tmp_path))
    at = open_experiment(app)
    assert "No trained models found" in texts(at)
    assert not at.metric


# --- Analysis tab: questions in English -----------------------------------------------------


def type_question(at, text):
    at.text_input(key="ask_text").input(text)
    button(at, "Ask this").click().run()
    assert not at.exception
    return at


def test_a_typed_question_is_answered_and_fills_the_form(app):
    run_button(app).click().run()
    type_question(app, "How many dead cells after 7 steps?")
    (answer,) = app.session_state["run"].analyses
    assert (answer.question, answer.generation) == ("count", 7)
    assert group(app, "q_kind").value == "count"
    assert app.number_input(key="q_n").value == 7
    assert app.selectbox(key="q_state").value == "dead"
    assert "Cells in state 'dead' after 7 generations" in texts(app)
    assert '"How many dead cells after 7 steps?"' in texts(app)
    by_key(app, "ask").click().run()  # the form asks the same question: the same answer
    typed, picked = app.session_state["run"].analyses
    assert (typed.text, typed.value) == (picked.text, picked.value)
    assert "words" not in picked.params


@pytest.mark.parametrize(
    "text,question",
    [
        ("What does the world look like after 60 steps?", "state_after"),
        ("When does it stop changing?", "stable"),
        ("Does it repeat?", "cycle"),
    ],
)
def test_typed_questions_get_the_answer_of_the_form(app, text, question):
    run_button(app).click().run()
    type_question(app, text)
    by_key(app, "ask").click().run()
    typed, picked = app.session_state["run"].analyses
    assert typed.question == picked.question == question
    assert typed.params == picked.params | {"words": text}
    assert (typed.status, typed.text, typed.value) == (picked.status, picked.text, picked.value)


def test_the_limit_of_one_question_is_not_used_for_the_next(app):
    run_button(app).click().run()
    type_question(app, "Does it repeat within 60 steps?")
    assert app.number_input(key="q_limit").value == 60
    type_question(app, "Does it repeat?")
    assert [a.params["limit"] for a in app.session_state["run"].analyses] == [60, 10_000]


def test_an_unclear_question_is_settled_with_a_button(app):
    run_button(app).click().run()
    type_question(app, "How many cells after 5 steps?")
    assert app.session_state["run"].analyses == []
    assert "Which cell type should be counted?" in texts(app)
    button(app, "alive").click().run()
    assert app.session_state["run"].analyses[0].params["state"] == "alive"
    assert (
        app.text_input(key="ask_text").value
        == "How many alive cells are there after 5 generations?"
    )
    assert "Which cell type" not in texts(app)


def test_what_a_typed_question_can_not_do(app):
    run_button(app).click().run()
    for text, said in [
        ("Does a glider appear?", "Choose Pattern below"),
        ("How many alive cells in the top row?", '"top row"'),
        ("Does it repeat within 500000 steps?", "at most 100,000 generations"),
    ]:
        type_question(app, text)
        assert said in texts(app)
        assert app.session_state["run"].analyses == []
    type_question(app, "")
    assert not app.warning


def test_a_note_says_what_was_assumed_until_the_run_changes(app):
    run_button(app).click().run()
    type_question(app, "How many alive cells?")
    assert "the run's last one, 50." in texts(app)
    button(app, "Continue").click().run()
    assert "the run's last one" not in texts(app)


def test_example_questions_are_offered_until_something_is_typed(app):
    run_button(app).click().run()
    by_key(app, "ask_example_0").click().run()
    assert app.session_state["run"].analyses[0].question == "count"
    assert not [b for b in app.button if str(b.key).startswith("ask_example_")]


def test_the_typed_words_are_saved_with_the_run(app, tmp_path, monkeypatch, streamlit_warnings):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    run_button(app).click().run()
    type_question(app, "Does it <b>repeat</b>")
    type_question(app, "Does it repeat?")
    button(app, "Save run").click().run()
    app.session_state["run"] = None
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert '"Does it repeat?"' in texts(app)
    assert not app.exception and streamlit_warnings == []


# --- values survive a click before the browser has loaded a field ----------------------------


def sent_defaults(at):
    """(key, value shown, default sent with the field) of every field that is drawn. The browser
    falls back to the default if it missed the message that set the value."""
    found = []
    for field in [*at.number_input, *at.text_input, *at.text_area, *at.checkbox]:
        found.append((field.key, field.value, field.proto.default))
    for field in [*at.selectbox, *at.radio]:
        options = list(field.options)
        shown = options.index(field.format_func(field.value)) if field.value is not None else 0
        found.append((field.key, shown, field.proto.default))
    for field in at.get("button_group"):
        shown = [field.options.index(field.format_func(field.value))] if field.value else []
        found.append((field.key, shown, list(field.proto.default)))
    return {key: (value, default) for key, value, default in found}


@pytest.mark.parametrize(
    "steps,expected",
    [
        ([], ["r_generations", "w_seed", "w_p_alive", "w_kind", "source", "preset_id"]),
        (["Edit in English"], ["describe_text"]),
        (["Edit as JSON"], ["json_text"]),
        (["Edit in the form"], ["f_name", "f_width", "f_default", "f_boundary", "f_neighborhood"]),
    ],
)
def test_fields_send_their_value_as_the_default(app, steps, expected, streamlit_warnings):
    for step in steps:
        button(app, step).click().run()
    run_button(app).click().run()  # the values are not new any more: only the defaults carry them
    found = sent_defaults(app)
    assert set(expected) <= set(found)
    wrong = {key: pair for key, pair in found.items() if pair[0] != pair[1]}
    assert not wrong and not app.exception and streamlit_warnings == []


@pytest.mark.parametrize("question", ["state_after", "count", "pattern", "stable"])
def test_analysis_fields_send_their_value_as_the_default(app, question):
    run_button(app).click().run()
    ask(app, question, **({"q_pattern": "#."} if question == "pattern" else {}))
    app.run()
    assert not {k: p for k, p in sent_defaults(app).items() if p[0] != p[1]}


def test_changed_fields_send_the_new_value(app):
    app.number_input(key="r_generations").set_value(80).run()
    group(app, "w_kind").set_value("centre").run()
    app.run()
    found = sent_defaults(app)
    assert found["r_generations"] == (80, 80)
    assert found["w_centre"][0] == found["w_centre"][1]


def test_numbers_too_large_for_a_default_do_not_crash(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    data["initial_world"] = {"kind": "random", "probabilities": {"alive": 0.3}, "seed": 10**20}
    use_json(app, json.dumps(data))
    assert app.number_input(key="w_seed").value == 10**20
    run_button(app).click().run()
    type_question(app, f"How many alive cells after {10**20} steps?")
    assert len(app.session_state["run"].analyses) == 1  # type_question: and no exception


def test_a_definition_whose_symbols_clash_in_a_description(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    looks = {"dead": "d", "alive": "a", "ash": "."}
    data["states"] = [
        {"name": n, "symbol": s, "color": f"#11111{i}"} for i, (n, s) in enumerate(looks.items())
    ]
    data["initial_world"] = {"kind": "text", "text": "da."}
    use_json(app, json.dumps(data))
    button(app, "Edit in English").click().run()
    assert not app.exception and "ash" in app.session_state["describe_draft"]


def test_edit_in_english_keeps_the_colour_of_gray(app):
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    data |= {"rules": [], "default_state": "White"}
    data["states"] = [
        {"name": "White", "symbol": ".", "color": "#FFFFFF"},
        {"name": "Gray", "symbol": "g", "color": "#808080"},
    ]
    data.pop("initial_world", None)
    use_json(app, json.dumps(data))
    button(app, "Edit in English").click().run()
    assert app.session_state["describe_looks"]["grey"] == ("g", "#808080")
    assert "#808080" in "".join(h.value for h in app.get("html"))


def test_a_text_too_long_for_the_field_is_not_written(app, monkeypatch):
    monkeypatch.setattr("cellab.ui.order_slip.MAX_CHARACTERS", 50)
    data = json.loads(preset_path("game-of-life").read_text(encoding="utf-8"))
    use_json(app, json.dumps(data | {"name": "Not cached yet"}))
    edit = button(app, "Edit in English")
    assert edit.disabled and "longer than 50 characters" in edit.help


def test_a_damaged_run_is_marked_and_the_others_still_open(app, tmp_path, monkeypatch):
    from cellab.engine import centre_cell, simulate
    from cellab.presets import load_preset
    from cellab.storage import save_run

    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    life = load_preset("game-of-life").automaton
    good, bad = (
        save_run(simulate(life, centre_cell(life, "alive"), n), root=tmp_path) for n in (2, 3)
    )
    history = bad / "history.npz"
    history.write_bytes(history.read_bytes()[:400])
    open_saved_runs(app)
    assert not app.exception
    labels = app.radio(key="open_choice").options
    assert [("Damaged" in label, "3 gen" in label) for label in labels] in (
        [(True, True), (False, False)],
        [(False, False), (True, True)],
    )
    app.radio(key="open_choice").set_value(str(bad)).run()
    button(app, "Open run").click().run()
    assert not app.exception and any("damaged" in e.value for e in app.error)


def saved_run(tmp_path, monkeypatch, preset_id="rule-30", name=None):
    from dataclasses import replace

    from cellab.engine import centre_cell, simulate
    from cellab.presets import load_preset
    from cellab.storage import save_run

    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    automaton = load_preset(preset_id).automaton
    if name:
        automaton = replace(automaton, name=name)
    return save_run(simulate(automaton, centre_cell(automaton, "alive"), 10), root=tmp_path)


def test_an_opened_run_can_be_continued_whatever_step_1_holds(app, tmp_path, monkeypatch):
    saved_run(tmp_path, monkeypatch)
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert app.success[0].value.startswith("Opened: Rule 30")
    assert panel_status(app).startswith("Rule 30: grown to generation 10")
    button(app, "Continue").click().run()
    assert not app.exception
    assert app.session_state["run"].automaton.name == "Rule 30"
    assert app.session_state["run"].last_generation == 60
    assert not app.success, "the opened run is not what is shown any more"


def test_an_opened_run_can_be_continued_without_an_automaton(app, tmp_path, monkeypatch):
    saved_run(tmp_path, monkeypatch)
    use_json(app, "{")
    open_saved_runs(app)
    button(app, "Open run").click().run()
    assert not app.exception
    assert run_button(app).disabled
    button(app, "Continue").click().run()
    assert not app.exception and app.session_state["run"].last_generation == 60


def test_the_saved_message_goes_when_the_settings_change(app, tmp_path, monkeypatch):
    monkeypatch.setenv("CELLAB_RUNS_DIR", str(tmp_path))
    run_button(app).click().run()
    button(app, "Save run").click().run()
    assert app.success
    app.radio(key="preset_id").set_value("rule-30").run()
    assert not app.success
    app.radio(key="preset_id").set_value("game-of-life").run()
    assert not app.success, "gone for good"


def test_names_are_shown_as_typed_on_the_shelf(app, tmp_path, monkeypatch):
    saved_run(tmp_path, monkeypatch, "game-of-life", "a *b* _c_ " + "long" * 20)
    open_saved_runs(app)
    label = app.radio(key="open_choice").options[0].split("  \n")[0]
    assert label.startswith(r"**a \*b\* \_c\_ long") and label.endswith("...**")
    button(app, "Open run").click().run()
    assert r"a \*b\* \_c\_" in app.success[0].value


def test_a_late_message_of_the_slider_does_not_end_the_playback(app):
    from cellab.ui import run_panel

    class State(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__

    for play_state, shown in (("playing", 0), ("paused", 50)):
        ss = State(play_state=play_state, view_gen=0, run_view=50)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(run_panel.st, "session_state", ss)
            run_panel._on_slider()
        assert ss.view_gen == shown


def test_errors_of_json_are_next_to_the_field(app):
    use_json(app, "{")

    assert len(app.error) == 2, "in step 1 and in the Definition tab"


def test_every_page_has_one_main_heading(app):
    def main_headings():
        return [m for h in app.get("html") for m in re.findall(r"<h1[^>]*>([^<]*)", h.value)]

    assert main_headings() == ["Lab"]
    open_saved_runs(app)
    assert main_headings() == ["Saved runs"]
    app.switch_page("app_pages/experiment.py").run()
    assert main_headings() == ["Experiment"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16"])
def test_uploaded_files_of_windows_programs_are_read(encoding):
    from cellab.ui.definition_panel import decoded

    assert decoded('{"name": "Via\u021ba"}'.encode(encoding)) == '{"name": "Via\u021ba"}'


def test_the_pattern_example_uses_the_automatons_symbols(app):
    app.radio(key="preset_id").set_value("forest-fire").run()
    run_button(app).click().run()
    ask_for = next(g for g in app.segmented_control if "pattern" in str(g.options).lower())
    ask_for.set_value("pattern").run()
    assert app.text_area(key="q_pattern").placeholder == ".T.\n..T\nTTT"


@pytest.mark.parametrize("start", ["an empty grid", "all cells dead", "0% alive cells"])
def test_an_empty_start_is_empty(app, start):
    source(app).set_value("describe").run()
    text = f"Cells are dead or alive. Dead cells always become alive. Start with {start}."
    app.text_area(key="describe_text").input(text).run()
    assert not app.exception and app.number_input(key="w_p_alive").value == 0
    run_button(app).click().run()
    assert (app.session_state["run"].generation(0) == 0).all()


def test_a_stopped_run_keeps_its_generations(app, monkeypatch):
    """Stop, pressed while generation 7 is computed."""
    from cellab.ui import run_panel

    def press_stop(growth, total):
        def watch(done):
            growth.stop = done == 7
            return not growth.stop

        return watch

    monkeypatch.setattr(run_panel, "_watcher", press_stop)
    run_button(app).click().run()
    assert not app.exception and app.session_state["run"].last_generation == 7
    assert [i.value for i in app.info] == ["Stopped at generation 7. Continue goes on from there."]
    monkeypatch.undo()
    button(app, "Continue").click().run()
    assert app.session_state["run"].last_generation == 57
    assert not app.info


def test_a_long_run_shows_how_far_it_is(app, monkeypatch):
    from cellab.ui import run_panel

    shown = []
    bar = type("Bar", (), {"progress": lambda self, value, text: shown.append(text)})()
    monkeypatch.setattr(run_panel, "PROGRESS_AFTER", -1)
    monkeypatch.setattr(run_panel, "PROGRESS_EVERY", -1)
    monkeypatch.setattr(run_panel.st, "progress", lambda value: bar)
    run_button(app).click().run()
    assert not app.exception
    assert shown[0] == "1 of 50 generations" and shown[-1] == "50 of 50 generations"
    assert all(b.key != "stop_growing" for b in app.button), "gone when the run is there"


def test_a_run_goes_on_when_its_script_was_ended(monkeypatch):
    """A click elsewhere: the next update of the bar raises, the computing does not stop."""
    from cellab.ui import run_panel

    def ended(value):
        raise run_panel.StopException

    monkeypatch.setattr(run_panel, "PROGRESS_AFTER", -1)
    monkeypatch.setattr(run_panel, "PROGRESS_EVERY", -1)
    monkeypatch.setattr(run_panel.st, "progress", ended)
    watch = run_panel._watcher(run_panel.Growth(), 3)
    assert [watch(1), watch(2), watch(3)] == [True, True, True]
