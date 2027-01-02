import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from cellab.engine import RunSettings, WorldError, centre_cell, simulate, step
from cellab.model import load_definition
from cellab.presets import load_preset
from cellab.ui.run_logic import (
    CHART_FALLBACK,
    GRID_LINE,
    apply_stroke,
    apply_strokes,
    build_world,
    cell_size,
    chart_colors,
    culture,
    default_world,
    drawing_text,
    drawing_world,
    generations_label,
    match_runs,
    paint,
    render,
    space_time,
)

PRESETS = Path(__file__).resolve().parents[2] / "src" / "cellab" / "presets"


def preset(preset_id):
    return load_preset(preset_id).automaton


def test_default_worlds():
    assert default_world(preset("game-of-life")) == {
        "kind": "random",
        "probabilities": {"alive": 0.3},
        "seed": 1,
    }
    # no suggested world: non-default states share 30%
    assert default_world(preset("brians-brain"))["probabilities"] == {"firing": 0.15, "dying": 0.15}
    assert default_world(preset("rule-30")) == {"kind": "centre", "state": "alive"}


def test_the_definitions_suggested_world_is_the_default():
    assert default_world(preset("forest-fire")) == {
        "kind": "random",
        "probabilities": {"tree": 0.55, "fire": 0.005},
        "seed": 1,
    }
    crystal = load_definition(PRESETS / "crystal-growth.json").automaton
    assert default_world(crystal) == {"kind": "centre", "state": "crystal"}


def test_cyclic_example_starts_with_equal_shares_and_keeps_cycling():
    # with the old default (70% zero) it froze into a single state within 15 generations
    cyclic = load_definition(PRESETS / "cyclic-4.json").automaton
    setting = default_world(cyclic)
    assert setting["probabilities"] == {"one": 0.25, "two": 0.25, "three": 0.25}
    run = simulate(cyclic, build_world(cyclic, setting), 200)
    last = run.population_table()[-1]
    assert (last > 0.15 * last.sum()).all()  # every state still present after 200 generations
    assert run.hashes[-1] != run.hashes[-2]


def test_build_world_kinds():
    life = preset("game-of-life")
    random = build_world(life, {"kind": "random", "probabilities": {"alive": 0.5}, "seed": 3})
    again = build_world(life, {"kind": "random", "probabilities": {"alive": 0.5}, "seed": 3})
    np.testing.assert_array_equal(random, again)
    centre = build_world(life, {"kind": "centre", "state": "alive"})
    assert np.argwhere(centre).tolist() == [[15, 20]]
    text = build_world(life, {"kind": "text", "text": "###"})
    assert text.sum() == 3 and text.shape == (30, 40)


def test_build_world_errors_are_readable():
    with pytest.raises(WorldError, match="unknown symbol x"):
        build_world(preset("game-of-life"), {"kind": "text", "text": "#x#"})
    with pytest.raises(WorldError, match="more than 1"):
        build_world(
            preset("forest-fire"),
            {"kind": "random", "probabilities": {"tree": 0.8, "fire": 0.5}, "seed": 1},
        )


def test_cell_size_fits_the_image_width():
    assert cell_size(40) == 18
    assert cell_size(10) == 24  # capped
    assert cell_size(1000) == 1


def test_render_uses_state_colours_and_hairlines():
    life = preset("game-of-life")
    grid = np.zeros((2, 3), np.uint8)
    grid[0, 1] = 1
    image = render(life, grid, cell=10)
    assert image.shape == (20, 30, 3) and image.dtype == np.uint8
    assert tuple(image[5, 15]) == (0x2E, 0x2A, 0x5C)  # inside the alive cell
    assert tuple(image[5, 5]) == (0xF3, 0xF5, 0xF8)  # inside a dead cell
    assert tuple(image[0, 5]) == GRID_LINE and tuple(image[5, 10]) == GRID_LINE


def test_small_cells_have_no_hairlines():
    life = preset("game-of-life")
    image = render(life, np.ones((4, 4), np.uint8), cell=2)
    assert (image == (0x2E, 0x2A, 0x5C)).all()


def test_scale_bar_is_a_round_fifth_of_the_width_or_less():
    from cellab.ui.run_logic import scale_cells

    assert [scale_cells(w) for w in (1, 4, 10, 40, 64, 100, 3000)] == [1, 1, 2, 5, 10, 20, 500]


def test_space_time_stacks_generations():
    rule30 = preset("rule-30")
    rule30 = replace(rule30, grid=replace(rule30.grid, width=9))
    run = simulate(rule30, build_world(rule30, default_world(rule30)), 3)
    picture = space_time(run, 3)
    assert picture.shape == (4, 9)
    assert ["".join(map(str, row)) for row in picture] == [
        "000010000",
        "000111000",
        "001100100",
        "011011110",
    ]


def test_pale_state_colours_are_replaced_in_charts():
    assert chart_colors(preset("game-of-life")) == [CHART_FALLBACK, "#2E2A5C"]


def test_generations_label():
    assert generations_label(1) == "1 generation"
    assert generations_label(50) == "50 generations"


def test_next_view_during_playback():
    from cellab.ui.run_logic import next_view

    assert next_view([0, 1, 2, 3], 0) == (1, False)
    assert next_view([0, 1, 2, 3], 2) == (3, True)
    assert next_view([0, 1, 2, 3], 3) == (3, True)
    assert next_view([0, 10, 20, 25], 10) == (20, False)  # only stored generations


def test_neighbour_view_stays_in_range():
    from cellab.ui.run_logic import neighbour_view

    assert neighbour_view([0, 1, 2], 1, -1) == 0
    assert neighbour_view([0, 1, 2], 0, -1) == 0
    assert neighbour_view([0, 1, 2], 2, +1) == 2
    assert neighbour_view([0, 10, 20], 10, +1) == 20


def test_png_data_uri_round_trips():
    import base64
    import io

    from PIL import Image

    from cellab.ui.run_logic import png_data_uri

    image = render(preset("game-of-life"), np.eye(4, dtype=np.uint8), cell=10)
    uri = png_data_uri(image)
    assert uri.startswith("data:image/png;base64,")
    decoded = np.array(Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))))
    np.testing.assert_array_equal(decoded, image)


def test_fastest_playback_is_0_2_seconds():
    from cellab.ui.run_logic import DEFAULT_PLAY_DELAY, PLAY_DELAYS

    assert min(PLAY_DELAYS) == 0.2 and DEFAULT_PLAY_DELAY in PLAY_DELAYS


def test_friendly_date():
    from cellab.ui.run_logic import friendly_date

    assert friendly_date("2026-11-06T01:32:29") == "6 Nov 2026, 01:32"
    assert friendly_date("") == ""
    assert friendly_date("yesterday") == "yesterday"


def test_run_label_is_the_same_everywhere():
    from cellab.ui.run_logic import run_label

    assert (
        run_label("Rule 30", 1, "2026-11-06T02:27:54") == "Rule 30, 1 generation, 6 Nov 2026, 02:27"
    )


# --- drawing --------------------------------------------------------------------------------


def test_drawing_world_centres_text_and_falls_back_to_empty():
    life = preset("game-of-life")
    world = drawing_world(life, "###")
    assert world.shape == (30, 40)
    assert world.sum() == 3 and world[15, 19:22].tolist() == [1, 1, 1]
    assert drawing_world(life, "").sum() == 0
    assert drawing_world(life, "#x#").sum() == 0  # unreadable text: an empty drawing


def test_drawing_text_is_the_whole_grid_and_reads_back():
    life = preset("game-of-life")
    world = build_world(life, {"kind": "random", "probabilities": {"alive": 0.4}, "seed": 2})
    text = drawing_text(life, world)
    rows = text.splitlines()
    assert len(rows) == 30 and {len(r) for r in rows} == {40}
    assert " " not in text
    assert (build_world(life, {"kind": "draw", "text": text}) == world).all()


def test_paint_copies_and_ignores_cells_outside_the_grid():
    world = np.zeros((3, 4), dtype=np.uint8)
    out = paint(world, [0, 5, 11, 12, -1], 2)
    assert world.sum() == 0
    assert out.ravel().tolist() == [2, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 2]


def test_apply_stroke_paints_and_erases():
    life = preset("game-of-life")
    text = apply_stroke(life, "", {"seq": 1, "state": 1, "cells": [0, 1, 41]})
    world = build_world(life, {"kind": "draw", "text": text})
    assert world.sum() == 3 and world[0, :2].tolist() == [1, 1] and world[1, 1] == 1
    text = apply_stroke(life, text, {"seq": 2, "state": 0, "cells": [1]})
    assert build_world(life, {"kind": "draw", "text": text}).sum() == 2
    # a centred text pattern becomes the whole grid on the first stroke
    text = apply_stroke(life, "###", {"seq": 3, "state": 1, "cells": [0]})
    assert build_world(life, {"kind": "draw", "text": text}).sum() == 4


def test_apply_strokes_skips_acknowledged_and_keeps_order():
    life = preset("game-of-life")
    # strokes 1-2 were applied already; 3-5 arrive together (out of order) after lost triggers
    strokes = [
        {"seq": 5, "state": 0, "cells": [2]},
        {"seq": 1, "state": 1, "cells": [7]},
        {"seq": 3, "state": 1, "cells": [1]},
        {"seq": 4, "state": 1, "cells": [2]},
        {"seq": 2, "state": 1, "cells": [8]},
    ]
    text, ack = apply_strokes(life, "", strokes, ack=2)
    world = build_world(life, {"kind": "draw", "text": text})
    assert ack == 5
    assert world.ravel().nonzero()[0].tolist() == [1]  # 7 and 8 skipped, 2 painted then erased
    # the same message again changes nothing
    assert apply_strokes(life, text, strokes, ack=5) == (text, 5)


def test_apply_stroke_ignores_unknown_states():
    life = preset("game-of-life")
    assert apply_stroke(life, "###", {"state": 7, "cells": [0]}) == "###"
    assert apply_stroke(life, "###", {"state": None, "cells": [0]}) == "###"


@pytest.mark.parametrize("preset_id", ["game-of-life", "brians-brain", "forest-fire", "rule-30"])
def test_culture_is_a_square_showing_every_state(preset_id):
    from cellab.ui.run_logic import culture

    a = preset(preset_id)
    grid = culture(a)
    assert grid.shape[0] == grid.shape[1] > 0
    assert set(np.unique(grid)) == set(range(len(a.states)))  # a fire is caught while burning


def test_culture_png_leaves_the_default_state_transparent():
    import base64
    import io

    from PIL import Image

    from cellab.ui.run_logic import culture, culture_png

    life = preset("game-of-life")
    uri = culture_png(life)
    image = np.array(Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))))
    grid = culture(life)
    cell = image.shape[0] // grid.shape[0]
    assert image.shape[2] == 4
    assert ((image[::cell, ::cell, 3] == 0) == (grid == 0)).all()


def test_run_dish_is_the_last_generation_as_a_centred_square():
    from cellab.ui.run_logic import run_dish

    life = preset("game-of-life")
    run = simulate(life, build_world(life, default_world(life)), 7)
    dish = run_dish(run)
    height, width = run.current.shape
    side = min(height, width)
    top, left = (height - side) // 2, (width - side) // 2
    assert (dish == run.current[top : top + side, left : left + side]).all()


def test_run_dish_of_a_1d_run_ends_with_its_last_generation():
    from cellab.engine import RunSettings
    from cellab.ui.run_logic import run_dish

    rule = preset("rule-30")
    width = rule.grid.width
    run = simulate(rule, build_world(rule, default_world(rule)), 100, RunSettings("final"))
    dish = run_dish(run)  # unstored generations of a deterministic rule are recomputed
    assert dish.shape == (width // 2, width // 2)
    left = (width - width // 2) // 2
    assert (dish[-1] == run.current[0, left : left + width // 2]).all()

    short = simulate(rule, build_world(rule, default_world(rule)), 3)
    assert run_dish(short).shape == (4, 4)  # generations 0..3


def test_run_dish_of_a_random_1d_run_skips_generations_not_stored():
    from cellab.engine import RunSettings
    from cellab.model import validate
    from cellab.ui.run_logic import run_dish

    noisy = validate(
        {
            "name": "Noisy line",
            "grid": {"width": 20, "height": 1},
            "states": [
                {"name": "off", "symbol": ".", "color": "#F3F5F8"},
                {"name": "on", "symbol": "#", "color": "#2E2A5C"},
            ],
            "default_state": "off",
            "rules": [{"from": "off", "to": "on", "probability": 0.5}],
        }
    ).automaton
    world = build_world(noisy, {"kind": "centre", "state": "on"})
    run = simulate(noisy, world, 30, RunSettings("final", seed=1))
    assert run_dish(run).shape == (1, 1)  # only the last generation is in range and stored


def test_match_runs_by_words_and_automata():
    from cellab.storage import RunInfo

    runs = [
        RunInfo(Path("a"), "Game of Life", 50, 51, "2026-12-06T18:02:00"),
        RunInfo(Path("b"), "Rule 30", 50, 51, "2026-12-05T09:15:00"),
        RunInfo(Path("c"), "Game of Life", 120, 121, "2026-11-30T10:00:00"),
    ]
    folders = lambda found: [r.folder.name for r in found]  # noqa: E731
    assert folders(match_runs(runs)) == ["a", "b", "c"]
    assert folders(match_runs(runs, "life")) == ["a", "c"]
    assert folders(match_runs(runs, "LIFE 6 dec")) == ["a"]  # every word, any case
    assert folders(match_runs(runs, "6 dec")) == ["a"], "not 2026"
    assert folders(match_runs(runs, "06 dec")) == ["a"]
    assert folders(match_runs(runs, "12 dec")) == [], "not the month's number"
    assert folders(match_runs(runs, "rule 30")) == ["b"]
    assert folders(match_runs(runs, "18:02")) == ["a"]
    assert folders(match_runs(runs, "2026-11")) == ["c"]  # the ISO date works too
    assert folders(match_runs(runs, "", ["Rule 30"])) == ["b"]
    assert folders(match_runs(runs, "life", ["Rule 30"])) == []


def test_chips_of_names_that_start_the_same_can_be_told_apart():
    from cellab.ui.run_panel import kind_labels

    start, end = "A very long name of an automaton ", " that ends the very same way"
    names = ["Rule 30", start + "with fire", start + "with water"]
    names += [start + "one" + end, start + "two" + end]
    labels = kind_labels(names)
    assert labels["Rule 30"] == "Rule 30"
    assert labels[names[1]] == "A very long name o...automaton with fire"
    assert len(set(labels.values())) == len(names)
    assert all(len(label) <= 44 for label in labels.values())


def test_space_time_computes_each_generation_once(monkeypatch):
    rule = load_preset("rule-30").automaton
    run = simulate(rule, centre_cell(rule, "alive"), 60, RunSettings("final"))
    whole = simulate(rule, centre_cell(rule, "alive"), 60)
    steps = []
    monkeypatch.setattr(
        sys.modules["cellab.analysis.walk"], "step", lambda *a: steps.append(1) or step(*a)
    )
    np.testing.assert_array_equal(space_time(run, 60), space_time(whole, 60))
    assert len(steps) < 60


@pytest.mark.parametrize("preset_id", ["forest-fire-lightning", "sir-epidemic-chances"])
def test_the_dish_of_random_rules_is_the_same_every_time(preset_id):
    automaton = preset(preset_id)
    assert (culture(automaton) == culture(automaton)).all()
