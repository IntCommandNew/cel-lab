import time

import pytest
from test_corpus import behaviour, preset

from cellab.model import describe_rule, validate
from cellab.nlp import UNREAD
from cellab.nlp.parser import parse
from cellab.nlp.rules import MAX_LENGTH
from cellab.presets import preset_ids

LIFE = "Cells are dead or alive. "
BRAIN = "Cells are off, firing or dying. "


def rules(text):
    """The rules read from the text, as a function that says what they do."""
    result = parse(text)
    assert result.ok, [str(i) for i in result.errors]
    return behaviour(result.automaton)


def expected(states, *rule_dicts):
    definition = {
        "name": "Expected",
        "grid": {"width": 5, "height": 5},
        "states": [
            {"name": n, "symbol": n[0].upper() if i else ".", "color": "#000000"}
            for i, n in enumerate(states)
        ],
        "default_state": states[0],
        "rules": list(rule_dicts),
    }
    result = validate(definition)
    assert result.ok, result.issues
    return behaviour(result.automaton)


def life(*rule_dicts):
    return expected(["dead", "alive"], *rule_dicts)


def alive(**op):
    return {"count": "alive", **op}


BIRTH = {"from": "dead", "to": "alive", "when": alive(eq=3)}
DEATH = {"from": "alive", "to": "dead", "when": alive(not_in=[2, 3])}


@pytest.mark.parametrize(
    "text",
    [
        "A dead cell becomes alive if it has exactly 3 alive neighbours.",
        "Dead cells become alive when 3 neighbours are alive.",
        "Any dead cell with three live neighbours comes to life.",
        "Dead becomes alive with 3 alive neighbours.",
        "If a dead cell has exactly 3 alive neighbours, it becomes alive.",
        "When a dead cell has 3 live neighbours then it is born.",
        "A dead cell will be alive only if 3 of its 8 neighbours are alive.",
        "A cell that is dead turns into an alive one in the next step if 3 neighbours are alive.",
        "A cell becomes alive if it has exactly 3 alive neighbours.",
        "A dead cell with 3 alive neighbours becomes alive, and all other cells stay the same.",
        "A dead cell stays dead unless it has 3 live neighbours, otherwise it becomes alive.",
    ],
)
def test_ways_to_say_birth(text):
    assert rules(LIFE + text) == life(BIRTH)


@pytest.mark.parametrize(
    "text",
    [
        "A live cell survives with 2 or 3 live neighbours; otherwise it dies.",
        "A live cell survives with 2 or 3 live neighbours, otherwise it dies.",
        "A live cell with 2 or 3 live neighbours lives on and dies otherwise.",
        "A live cell dies unless it has 2 or 3 live neighbours.",
        "Live cells with 2 or 3 live neighbours stay alive. All other live cells die.",
        "All other live cells die. Live cells with 2 or 3 live neighbours survive.",
        "A live cell with fewer than 2 or more than 3 live neighbours dies.",
        "A live cell with fewer than 2 live neighbours dies and one with more than 3 live "
        "neighbours dies.",
        "A cell survives if it has 2 or 3 live neighbours. The other live cells die.",
    ],
)
def test_ways_to_say_death(text):
    assert rules(LIFE + text) == life(DEATH)


def test_life_told_by_the_next_state():
    text = "A cell with 3 live neighbours becomes alive. A live cell with 2 live neighbours stays "
    assert rules(LIFE + text + "alive. All other cells die.") == life(BIRTH, DEATH)


def test_always_and_two_clauses():
    text = "Every firing cell becomes dying, and every dying cell turns off."
    assert rules(BRAIN + text) == expected(
        ["off", "firing", "dying"],
        {"from": "firing", "to": "dying"},
        {"from": "dying", "to": "off"},
    )


def test_several_starting_states():
    text = "Firing or dying cells become off if no neighbour is firing."
    result = parse(BRAIN + text)
    assert result.ok and len(result.automaton.rules) == 1
    assert result.automaton.rules[0].from_states == ("firing", "dying")


def test_one_can_be_a_state():
    """ "One" is not "any one" here; "two neighbours" is a number, "are two" a state."""
    text = "Cells are zero, one or two. One becomes two if two neighbours are two."
    assert rules(text) == expected(
        ["zero", "one", "two"], {"from": "one", "to": "two", "when": {"count": "two", "eq": 2}}
    )


def test_a_can_be_a_state():
    text = "Cells are A or B. An A cell becomes B if a neighbour is B. B becomes A."
    assert rules(text) == expected(
        ["a", "b"],
        {"from": "a", "to": "b", "when": {"count": "b", "ge": 1}},
        {"from": "b", "to": "a"},
    )


def test_neighbours_in_a_rule_set_the_neighbourhood():
    text = LIFE + "A dead cell becomes alive if 1 of its four neighbours is alive."
    assert parse(text).automaton.neighborhood.type == "von_neumann"
    clash = parse("Use the Moore neighbourhood. " + text)
    assert not clash.ok and "contradicts" in clash.errors[0].message


def test_own_rules_with_a_known_automaton():
    result = parse("Game of Life. A dead cell becomes alive if it has 2 alive neighbours.")
    assert behaviour(result.automaton) == life({**BIRTH, "when": alive(eq=2)})
    assert any("replace" in i.message for i in result.notices)


@pytest.mark.parametrize("preset_id", [p for p in preset_ids() if not preset(p).is_elementary])
def test_our_own_wording_of_every_preset_reads_back(preset_id):
    automaton = preset(preset_id)
    text = f"The states are {', '.join(automaton.state_names)}. "
    text += {"moore": "", "von_neumann": "Von Neumann neighbourhood. "}[automaton.neighborhood.type]
    text += " ".join(describe_rule(rule) for rule in automaton.rules)
    assert rules(text) == behaviour(automaton)


# --- What is wrong or unclear ---------------------------------------------------------------


def test_survival_alone_invents_no_death():
    result = parse(LIFE + "A live cell survives with 2 or 3 live neighbours.")
    assert result.ok and result.automaton.rules == ()
    assert any("nothing says what happens to other alive cells" in str(i) for i in result.warnings)


def test_clauses_that_disagree():
    text = "A live cell with 2 or 3 live neighbours survives. A live cell with 3 or more dies."
    assert not parse(LIFE + text).ok  # "3 or more" of what?
    text = text.replace("3 or more", "3 or more live neighbours")
    result = parse(LIFE + text)
    assert any("disagree about 3: the first one counts" in str(i) for i in result.warnings)
    assert behaviour(result.automaton) == life({**DEATH, "when": alive(gt=3)})


def test_a_stay_after_an_unconditional_change():
    result = parse(LIFE + "A live cell dies. A live cell with 2 live neighbours survives.")
    assert any('survives" never counts' in str(i) for i in result.warnings)


@pytest.mark.parametrize(
    "text",
    [
        "A cell with no live neighbours dies.",
        "Dead cells stay dead. A dead cell with 3 live neighbours becomes alive.",
        "A dead cell with 3 live neighbours becomes alive. Otherwise it stays dead.",
    ],
)
def test_clear_rules_give_no_warnings(text):
    result = parse(LIFE + text)
    assert result.ok and len(result.automaton.rules) == 1 and result.warnings == []


def test_lives_can_mean_survives():
    result = parse(LIFE + "A cell lives if it has 2 or 3 live neighbours, otherwise it dies.")
    assert result.ok and len(result.warnings) == 1
    assert "also brings dead cells to life" in str(result.warnings[0])
    for clear in ("A live cell lives", "A cell survives", "A dead cell comes to life"):
        text = LIFE + clear + " with 2 or 3 live neighbours, otherwise it dies."
        assert not any("brings" in str(i) for i in parse(text).warnings)


def test_two_different_otherwise():
    text = "A firing cell with 1 firing neighbour stays firing. All other firing cells become off. "
    result = parse(BRAIN + text + "All other firing cells become dying.")
    assert not result.ok and "contradicts" in result.errors[0].message


def test_a_verb_whose_state_does_not_exist():
    result = parse("Cells are red or blue. A red cell dies.")
    assert not result.ok and "needs a cell type called dead" in result.errors[0].message


@pytest.mark.parametrize(
    "text",
    [
        "A dead cell becomes purple.",
        "A dead cell does not become alive.",
        "A dead cell might become alive.",
        "A dead cell becomes alive after 2 generations.",
        "A dead cell becomes alive if it has 3 alive neighbours and it is Tuesday.",
        "A dead cell becomes alive with probability 0.5.",
        "A dead cell becomes alive, and something else happens.",
        "A cell is dead.",
        "Otherwise it dies.",
        "It dies.",
    ],
)
def test_not_understood_is_an_error_with_the_words(text):
    result = parse(LIFE + text)
    assert not result.ok
    assert [result.quote(s) for s in result.unread] == [text[:-1]]


def test_half_a_sentence_leaves_no_rule_behind():
    from cellab.nlp.normalize import sentences
    from cellab.nlp.rules import read_rules
    from cellab.nlp.world import read_world

    text = LIFE + "A dead cell becomes alive, and something else happens."
    found, unread = read_rules(read_world(text, sentences(text)))
    assert found == [] and len(unread) == 1


def test_spans_of_a_rule():
    text = "Cells are dead or alive. A dead cell turns into  alive if 3 Neighbors are alive."
    result = parse(text)
    quotes = {s.kind: result.quote(s) for s in result.spans}
    assert quotes["rule"] == text[25:-1]
    assert quotes["condition"] == "3 Neighbors are alive"
    assert UNREAD not in quotes


@pytest.mark.parametrize("length", [MAX_LENGTH, 5000], ids=["longest rule", "far too long"])
@pytest.mark.parametrize(
    "part", ["a dead cell ", "alive and ", "3 alive neighbours and ", "with 3 ", "it becomes "]
)
def test_long_nonsense_is_rejected_quickly(part, length):
    sentence = ("A dead cell becomes alive if " + part * length)[:length].rstrip()
    start = time.perf_counter()
    assert not parse(LIFE + sentence).ok
    assert time.perf_counter() - start < 2
