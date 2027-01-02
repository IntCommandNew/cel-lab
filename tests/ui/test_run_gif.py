import io
from dataclasses import replace

import numpy as np
import pytest
from PIL import Image, ImageSequence

from cellab.engine import RunSettings, simulate
from cellab.presets import load_preset
from cellab.ui import run_gif as gif
from cellab.ui.run_logic import build_world, default_world


def make_run(preset_id, generations, history="all", every=1, size=None):
    a = load_preset(preset_id).automaton
    if size:
        a = replace(a, grid=replace(a.grid, width=size[0], height=size[1]), initial_world=None)
    settings = RunSettings(history, every, seed=1)
    return simulate(a, build_world(a, default_world(a)), generations, settings)


def frames(data):
    """Each frame as RGB, and how long it is shown."""
    image = Image.open(io.BytesIO(data))
    assert (image.format, image.info["loop"]) == ("GIF", 0)
    return [(np.array(f.convert("RGB")), f.info["duration"]) for f in ImageSequence.Iterator(image)]


def picture(run, grid):
    cell = gif.picture_size(run)[2]
    colors = [[int(s.color[i : i + 2], 16) for i in (1, 3, 5)] for s in run.automaton.states]
    return np.array(colors, dtype=np.uint8)[grid].repeat(cell, 0).repeat(cell, 1)


@pytest.mark.parametrize("preset_id", ["wireworld", "brians-brain", "cyclic-4", "forest-fire"])
def test_every_generation_is_a_frame_in_the_exact_colours(preset_id):
    run = make_run(preset_id, 12)
    seen = frames(gif.run_gif(run, range(13), 100))
    assert len(seen) == 13
    for g, (image, _) in enumerate(seen):
        assert np.array_equal(image, picture(run, run.generation(g)))
    assert [ms for _, ms in seen] == [100] * 12 + [gif.LAST_FRAME]


@pytest.mark.parametrize("delay", gif.SPEEDS.values())
def test_speed(delay):
    assert frames(gif.run_gif(make_run("wireworld", 3), range(4), delay))[0][1] == delay


@pytest.mark.parametrize(("history", "every"), [("final", 1), ("every", 5)])
def test_generations_that_were_not_stored_are_computed(history, every):
    all_stored = make_run("game-of-life", 23)
    run = make_run("game-of-life", 23, history, every)
    assert gif.run_gif(run, range(24), 100) == gif.run_gif(all_stored, range(24), 100)
    some = [0, 7, 14, 21, 23]
    assert gif.run_gif(run, some, 100) == gif.run_gif(all_stored, some, 100)


def test_random_rules_show_the_stored_generations():
    run = make_run("forest-fire-lightning", 20, "every", 6)
    stored = run.stored_generations
    seen = frames(gif.run_gif(run, stored, 100))
    assert len(seen) == len(stored)
    for g, (image, _) in zip(stored, seen, strict=True):
        assert np.array_equal(image, picture(run, run.stored[g]))


def test_a_world_that_stands_still_keeps_its_time():
    a = load_preset("game-of-life").automaton
    world = build_world(a, {"kind": "text", "text": "##\n##"})
    seen = frames(gif.run_gif(simulate(a, world, 10), range(11), 100))
    assert sum(ms for _, ms in seen) == 10 * 100 + gif.LAST_FRAME


def test_1d_runs_grow_downwards():
    run = make_run("rule-30", 20)
    seen = frames(gif.run_gif(run, range(21), 100))
    rows = np.concatenate([run.generation(g) for g in range(21)])
    assert np.array_equal(seen[-1][0], picture(run, rows))
    after = rows.copy()
    after[8:] = 0
    assert np.array_equal(seen[7][0], picture(run, after))


def test_long_1d_runs_scroll():
    run = make_run("rule-30", gif.MAX_ROWS + 40)
    shown, every = gif.gif_generations(run, range(run.last_generation + 1))
    assert every == 2
    last = frames(gif.run_gif(run, shown, 50))[-1][0]
    rows = np.concatenate([run.generation(g) for g in range(41, run.last_generation + 1)])
    assert np.array_equal(last, picture(run, rows))


@pytest.mark.parametrize(
    ("count", "every", "frames"),
    [(2, 1, 2), (51, 1, 51), (300, 1, 300), (301, 2, 151), (1001, 5, 201), (10_001, 50, 201)],
)
def test_long_runs_skip_generations(count, every, frames):
    run = make_run("wireworld", 1)
    shown, used = gif.gif_generations(run, range(count))
    assert (used, len(shown)) == (every, frames)
    assert (shown[0], shown[-1]) == (0, count - 1)


def test_the_last_generation_is_shown_when_the_step_misses_it():
    shown, every = gif.gif_generations(make_run("wireworld", 1), range(1004))
    assert every == 5
    assert shown[-2:] == [1000, 1003]


def test_large_worlds_have_fewer_frames():
    run = make_run("game-of-life", 1, size=(1000, 1000))
    shown, every = gif.gif_generations(run, range(201))
    assert gif.picture_size(run) == (1000, 1000, 1)
    assert every == 2 and len(shown) * 1000 * 1000 <= gif.MAX_PIXELS


@pytest.mark.parametrize(
    ("last", "available", "note"),
    [
        (50, range(51), "51 frames: every generation."),
        (1000, range(1001), "201 frames: 1 in 5 generations, to keep the file small."),
        (50, range(0, 51, 10), "6 frames: the stored generations. The rules are random."),
        (
            9000,
            range(0, 9001, 10),
            "181 frames: 1 in 5 stored generations, to keep the file small.",
        ),
    ],
)
def test_note(last, available, note):
    run = make_run("wireworld", 1)
    run.hashes = [""] * (last + 1)  # as many generations as that
    shown, every = gif.gif_generations(run, available)
    assert gif.gif_note(run, available, shown, every) == note


@pytest.mark.parametrize(
    ("name", "file"),
    [
        ("Brian's Brain", "brians-brain-1-generation.gif"),
        ("HighLife (B36/S23)", "highlife-b36-s23-1-generation.gif"),
        ("D\u0103nu\u021b / ../x", "danut-x-1-generation.gif"),
        ("\u751f\u547d", "run-1-generation.gif"),
    ],
)
def test_file_name(name, file):
    run = make_run("wireworld", 1)
    run.automaton = replace(run.automaton, name=name)
    assert gif.gif_name(run) == file


def test_the_grids_are_found_in_one_pass():
    """Searching all stored grids for each one took 40 seconds for 30,000 generations."""
    run = make_run("rule-30", 40)
    del run.stored[7], run.stored[8]

    class Counted(dict):
        passes = 0

        def __iter__(self):
            Counted.passes += 1
            return super().__iter__()

    run.stored = Counted(run.stored)
    grids = list(gif._grids(run, range(41)))
    assert Counted.passes == 1
    assert all((grid == run.generation(g)).all() for g, grid in enumerate(grids))
