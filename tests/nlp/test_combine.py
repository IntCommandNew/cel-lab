"""Rules added to a known automaton."""

import pytest

from cellab.engine import RunSettings, random_world, simulate
from cellab.model import describe_rule
from cellab.nlp import parse
from cellab.presets import load_preset

LIFE_DIES = "An alive cell becomes dead if it has fewer than 2 or more than 3 alive neighbours."
LIFE_BIRTH = "A dead cell becomes alive if it has exactly 3 alive neighbours."


def read(text):
    result = parse(text)
    assert result.ok, result.errors
    return result.automaton, " ".join(i.message for i in result.issues)


def said(text):
    return [describe_rule(rule) for rule in read(text)[0].rules]


def grown(automaton, seed=3):
    world = random_world(automaton, {automaton.state_names[1]: 0.35}, seed=seed)
    return simulate(automaton, world, 40, RunSettings(seed=1)).hashes


def test_an_extra_birth_makes_highlife():
    life, messages = read("Game of Life. A dead cell with 6 live neighbours becomes alive.")
    assert grown(life) == grown(load_preset("highlife").automaton)
    assert "Your rules are added to the ones of Game of Life." in messages


@pytest.mark.parametrize(
    "extra,same_as",
    [
        ("A live cell survives with 3 or 4 live neighbours.", "B3/S34"),
        ("A live cell survives with 2 live neighbours. A live cell survives with 5.", None),
        ("Live cells stay alive.", "B3/S012345678"),
        ("A dead cell becomes alive only if it has 6 live neighbours.", "B6/S23"),
        ("A dead cell with 6 live neighbours becomes alive, otherwise it stays dead.", "B6/S23"),
        ("A dead cell stays dead if it has 3 live neighbours.", "B/S23"),
        ("Every cell with 6 live neighbours becomes alive.", "B36/S236"),
        ("A live cell with exactly 2 live neighbours dies.", "B3/S3"),
        ("A cell is born with 6 live neighbours and survives with 1 or 2.", "B36/S12"),
        ("A cell is born with 3 live neighbours and survives with 2 or 3.", "B3/S23"),
    ],
)
def test_life_with_other_rules_is_the_life_like_automaton_expected(extra, same_as):
    if same_as is None:
        assert not parse(f"Game of Life. {extra}").ok, "a number alone needs its own sentence"
        return
    expected = parse(f"{same_as}.")
    if same_as == "B/S23":
        dies = "A live cell with 2 or 3 live neighbours survives, otherwise it dies."
        expected = parse(f"Cells are dead or alive. {dies}")
    assert expected.ok, expected.errors
    assert grown(read(f"Game of Life. {extra}")[0]) == grown(expected.automaton)


def test_a_chance_is_not_undone_by_the_known_rule():
    extra = "A dead cell with 3 live neighbours becomes alive with probability 0.5."
    rules = said(f"Game of Life. {extra}")
    assert len(rules) == 2 and LIFE_BIRTH not in rules and LIFE_DIES in rules
    fire = said("Forest fire with lightning. A tree becomes fire with probability 0.1.")
    assert "A tree cell becomes fire with probability 0.0005." not in fire
    assert "A tree cell becomes fire if it has at least 1 fire neighbour." in fire


def test_a_chance_of_another_change_leaves_the_known_rules():
    rules = said("Game of Life. A live cell dies with probability 0.1.")
    assert rules[1:] == [LIFE_DIES, LIFE_BIRTH]


def test_life_said_again_in_full_stays_life():
    text = (
        "Game of Life. A dead cell with 3 live neighbours becomes alive. "
        "A live cell with 2 or 3 live neighbours survives, otherwise it dies."
    )
    automaton, messages = read(text)
    assert grown(automaton) == grown(load_preset("game-of-life").automaton)
    assert len(automaton.rules) == 2
    assert "What alive cells do comes only from your rules." in messages


def test_a_known_rule_left_out_or_changed_is_reported():
    assert (
        f"Left out because of yours: {LIFE_DIES}" in read("Game of Life. Live cells stay alive.")[1]
    )
    messages = read("Game of Life. A live cell survives with 3 or 4 live neighbours.")[1]
    assert "is the whole list: An alive cell becomes dead if it has fewer than 3" in messages
    assert "nothing says what happens" not in messages


def test_more_than_two_states():
    rules = said("Brian's Brain. A firing cell stays firing if it has 2 firing neighbours.")
    assert len(rules) == 3 and "other than 2" in " ".join(rules)
    rules = said("Wireworld. A wire cell with 3 head neighbours becomes a head.")
    assert len(rules) == 4


def test_a_rule_for_every_cell_replaces_all():
    automaton, messages = read(
        "Game of Life. Each cell takes the state of the majority of its neighbours."
    )
    assert "Your rules replace Game of Life" in messages and len(automaton.rules) == 2


def test_nothing_can_be_added_to_a_rule_number():
    result = parse("Rule 30. A dead cell with 1 live neighbour becomes alive.")
    assert result.ok and any("Your rules replace Rule 30" in w.message for w in result.warnings)
    result = parse("Rule 30. Live cells stay alive.")
    assert not result.ok and "nothing can be added to it" in result.errors[0].message


def test_with_the_users_own_cell_types():
    rules = said(
        "Cells are white or black. B3/S23. A white cell with 6 black neighbours turns black."
    )
    assert rules[0] == "A white cell becomes black if it has exactly 6 black neighbours."
    assert len(rules) == 3


# --- counts that take their neighbours from the clause before -------------------------------

CELLS = "Cells are dead or alive. "


@pytest.mark.parametrize(
    "text",
    [
        "A cell is born with 3 live neighbours and survives with 2 or 3. All other cells die.",
        "A cell survives with 2 or 3 live neighbours and is born with 3. All other cells die.",
        "A cell is born with 3 live neighbours and survives with 2 or 3 live neighbours, "
        "otherwise it dies.",
    ],
)
def test_born_and_survives_in_one_sentence(text):
    result = parse(CELLS + text)
    assert result.ok and not result.warnings, result.issues
    assert grown(result.automaton) == grown(load_preset("game-of-life").automaton)


def test_a_number_with_no_kind_of_neighbour_is_refused():
    assert not parse(CELLS + "A cell is born with 3 neighbours.").ok
    assert not parse(
        CELLS + "A dead cell with 3 live neighbours is born. Live cells die with 2."
    ).ok


# --- names and suggestions ------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,name,width",
    [
        ("Call it Big World, on a 50x50 grid.", "Big World", 50),
        ("Call it Big World on a 50 x 50 grid.", "Big World", 50),
        ("Call it Night sky, and the grid is 50 cells wide.", "Night sky", 50),
        ("Call it Fire, water and earth.", "Fire, water and earth", 40),
        ('Call it "Big World, on a 50x50 grid".', "Big World, on a 50x50 grid", 40),
    ],
)
def test_a_name_ends_where_the_settings_start(text, name, width):
    automaton = read(f"Game of Life. {text}")[0]
    assert (automaton.name, automaton.grid.width) == (name, width)


def test_settings_after_a_name_are_not_ignored():
    result = parse("Game of Life. Call it Mine, the cells sing.")
    assert not result.ok and "the cells sing" in result.errors[0].message


def test_without_is_not_a_typo_of_with():
    result = parse(CELLS + "A dead cell without 3 live neighbours becomes alive.")
    assert not result.ok
    assert not any("becomes alive" in o.label and "with 3" in o.label for o in result.offers)
    assert "Did you mean" not in result.errors[0].message


def test_a_chance_that_is_not_clear_gets_advice_about_chances():
    result = parse(CELLS + "A dead cell becomes alive with a 50/50 chance.")
    assert not result.ok and "1 in 50" in result.errors[0].message
