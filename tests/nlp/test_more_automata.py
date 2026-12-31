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


# --- The names in the sentences people put them in -------------------------------------------

NAMES = {
    "highlife": ["HighLife", "high life", "High-Life", "B36/S23", "S23/B36"],
    "seeds": ["Seeds", "SEEDS", "B2/S", "Brian Silverman's Seeds"],
    "wireworld": ["Wireworld", "wire world", "Wire-World", "Brian Silverman's Wireworld"],
}
FRAMES = [
    "{}",
    "The {} automaton.",
    "Simulate {}.",
    "I want to simulate {}.",
    "Show me {}.",
    "Let's simulate the {} automaton.",
    "Create a {} automaton.",
    "{} rules.",
    "The {} rule.",
    "Use the rules of {}.",
    "This is {}.",
    "{} by Brian Silverman.",
]
SIZED = [
    "{} on a 50 x 40 grid.",
    "{} with a 50 x 40 grid.",
    "{} on a grid of 50 x 40 cells.",
    "{}, 50 x 40.",
    "The grid is 50 x 40. {}.",
    "A 50 x 40 {} world.",
    "{} on a 50x40 torus.",
    "Simulate {} on a 50 x 40 grid.",
]


@pytest.mark.parametrize("preset_id", NAMES)
@pytest.mark.parametrize("frame", FRAMES + SIZED)
def test_names_in_sentences(frame, preset_id):
    known = load_preset(preset_id).automaton
    for name in NAMES[preset_id]:
        a = read(frame.format(name))
        assert (a.states, a.rules, a.initial_world) == (
            known.states,
            known.rules,
            known.initial_world,
        ), name
        assert (a.grid.width, a.grid.height) == ((50, 40) if frame in SIZED else (40, 30)), name


@pytest.mark.parametrize("name", ["HighLife", "Seeds", "B2/S", "Game of Life", "B3/S23"])
def test_a_share_of_cells_after_the_name(name):
    a = read(f"{name} with 10% alive cells.")
    assert a.initial_world.probabilities == (("alive", 0.1),)


@pytest.mark.parametrize("text", ["Use seeds.", "The seeds automaton.", "Seeds."])
def test_seeds_as_a_cell_type_and_a_name_are_asked_about(text):
    result = parse(f"Cells are dirt or seeds. {text}")
    assert result.automaton is None
    assert "seeds are one of the cell types" in " ".join(i.message for i in result.issues)


# --- Free wording ---------------------------------------------------------------------------

WORDINGS = [
    (
        "highlife",
        "Cells are alive or dead. A dead cell with 3 or 6 live neighbours comes to life. A live "
        "cell with 2 or 3 live neighbours stays alive. Every other cell dies or stays dead.",
    ),
    (
        "highlife",
        "Cells are dead or alive. A cell is born with 3 or 6 live neighbours. Live cells with 2 "
        "or 3 live neighbours survive. All other cells die.",
    ),
    (
        "highlife",
        "Two cell types: dead, alive. dead -> alive if 3 or 6 alive neighbours. alive -> dead if "
        "fewer than 2 alive neighbours. alive -> dead if more than 3 alive neighbours.",
    ),
    (
        "seeds",
        "Cells are dead or alive. A cell is born if it has exactly two live neighbours. Live cells "
        "always die.",
    ),
    (
        "seeds",
        "Cells are dead or alive. Live cells always die. A cell is born if it has exactly two live "
        "neighbours.",
    ),
    (
        "seeds",
        "Cells are dead or alive. Live cells never survive. A dead cell comes to life when it has "
        "exactly 2 live neighbours.",
    ),
    (
        "wireworld",
        "Cells are empty, wire, electron-head or electron-tail. An electron-head becomes an "
        "electron-tail. An electron-tail becomes wire. A wire becomes an electron-head if it has "
        "between 1 and 2 electron-head neighbours.",
    ),
    (
        "wireworld",
        "Cells are empty, wire, head or tail. A wire becomes a head if it has at least 1 and at "
        "most 2 head neighbours. A head turns to a tail. A tail turns back to wire.",
    ),
]


@pytest.mark.parametrize(("preset_id", "text"), WORDINGS)
def test_free_wording(preset_id, text):
    result = parse(text)
    assert not [i for i in result.issues if i.level != "info"]
    assert behaviour(result.automaton) == behaviour(load_preset(preset_id).automaton)


def test_born_is_not_about_living_cells():
    world = "Cells are dead or alive. A cell is born with 6 live neighbours. "
    plain = "Cells are dead or alive. A dead cell becomes alive with 6 live neighbours. "
    rest = "A live cell survives with 2 or 3 live neighbours, otherwise it dies."
    assert behaviour(read(world + rest)) == behaviour(read(plain + rest))


def test_born_otherwise_dies_keeps_the_cells_that_would_be_born():
    a = read("Cells are dead or alive. A cell is born with 3 live neighbours, otherwise it dies.")
    assert behaviour(a) == behaviour(
        read(
            "Cells are dead or alive. A dead cell becomes alive with 3 live neighbours. "
            "A live cell survives with 3 live neighbours, otherwise it dies."
        )
    )
