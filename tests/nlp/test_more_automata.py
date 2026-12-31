"""HighLife, Seeds and Wireworld: their names, their own starting patterns and their wording."""

import pytest
from test_corpus import behaviour

from cellab.nlp import parse
from cellab.presets import load_preset


def read(text):
    result = parse(text)
    assert result.automaton is not None, [str(i) for i in result.issues]
    return result.automaton


def notices(text):
    return " ".join(i.message for i in parse(text).issues)


@pytest.mark.parametrize(
    ("text", "preset_id"),
    [
        ("HighLife", "highlife"),
        ("B36/S23", "highlife"),
        ("Seeds.", "seeds"),
        ("Seeds on a 60x60 grid.", "seeds"),
        ("The Seeds automaton", "seeds"),
        ("Brian Silverman's Seeds.", "seeds"),
        ("Simulate the Seeds cellular automaton on a 50 by 50 grid.", "seeds"),
        ("B2/S", "seeds"),
        ("Wireworld.", "wireworld"),
        ("Simulate Wire World on a 60 by 40 grid.", "wireworld"),
    ],
)
def test_names_bring_the_preset_and_its_start(text, preset_id):
    known = load_preset(preset_id).automaton
    a = read(text)
    assert (a.name, a.states) == (known.name, known.states)
    assert a.initial_world == known.initial_world
    assert behaviour(a) == behaviour(known)


@pytest.mark.parametrize(
    "text",
    [
        "Cells are dead or alive. Start with 5 seeds.",
        "Seeds on a 60x60 grid grow into plants.",
        "Seeds become plants.",
    ],
)
def test_seeds_as_things_are_not_the_automaton(text):
    assert "Seeds (B2/S)" not in notices(text)


def test_seeds_can_be_a_cell_type():
    assert read("Cells are dirt or seeds. Seeds become dirt.").state_names == ("dirt", "seeds")


def test_own_start_wins():
    assert read("HighLife. Start with 30% alive cells.").initial_world.kind == "random"
    drawn = "Cells are dead or alive. B36/S23. Start with this pattern:\n#..#\n.##."
    assert read(drawn).initial_world.text.split() == ["#..#", ".##."]


@pytest.mark.parametrize(
    ("text", "size"),
    [
        ("Wireworld on a 20 x 20 grid.", "32 x 13"),
        ("Wireworld on a 40 x 12 grid.", "32 x 13"),
        ("HighLife on a 4 x 4 grid.", "5 x 5"),
    ],
)
def test_a_start_that_does_not_fit_is_left_out_and_said(text, size):
    assert read(text).initial_world is None
    assert f"needs a grid of at least {size}" in notices(text)


def test_a_start_that_just_fits_is_kept():
    assert read("Wireworld on a 32 x 13 grid.").initial_world is not None


def test_electron_head_and_conductor():
    a = read(
        "Cells can be empty, electron head, electron tail or conductor. "
        "An electron head becomes an electron tail. An electron tail becomes a conductor. "
        "A conductor becomes an electron head if exactly one or two of its neighbours are "
        "electron heads."
    )
    assert a.state_names == ("empty", "head", "tail", "conductor")
    assert behaviour(a) == behaviour(
        read(
            "Cells are empty, head, tail or conductor. Head becomes tail. Tail becomes conductor. "
            "Conductor becomes head if it has 1 or 2 head neighbours."
        )
    )


@pytest.mark.parametrize(
    ("said", "plain"),
    [
        ("No live cell survives.", "Every alive cell dies."),
        ("No cell survives.", "Every alive cell dies."),
        (
            "No live cell survives with more than 3 live neighbours.",
            "An alive cell dies with more than 3 alive neighbours.",
        ),
    ],
)
def test_no_cell_survives(said, plain):
    world = "Cells are dead or alive. A dead cell becomes alive with 2 alive neighbours. "
    assert behaviour(read(world + said)) == behaviour(read(world + plain))
