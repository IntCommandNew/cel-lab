from dataclasses import replace

import numpy as np

from cellab.analysis import count_cells, cycle_answer, find_pattern, stable_answer, state_after
from cellab.engine import simulate
from cellab.presets import load_preset
from cellab.ui.answer_view import (
    DIM,
    MARK,
    answer_grid,
    highlight_state,
    match_mask,
    outline_match,
    split_headline,
    thumb_cell,
    timeline_svg,
)
from cellab.ui.run_logic import build_world, default_world, render


def life_run(generations=20):
    life = load_preset("game-of-life").automaton
    return simulate(life, build_world(life, default_world(life)), generations)


def blinker_run():
    life = load_preset("game-of-life").automaton
    world = build_world(life, {"kind": "text", "text": ".....\n..#..\n..#..\n..#..\n....."})
    return simulate(life, world, 6)


def test_split_headline_takes_the_first_sentence():
    assert split_headline("Generation 50: 1,091 dead, 109 alive. The world repeats.") == (
        "Generation 50: 1,091 dead, 109 alive.",
        "The world repeats.",
    )
    assert split_headline("A share of 0.5 stays. Then more.")[0] == "A share of 0.5 stays."
    assert split_headline("Only one sentence.") == ("Only one sentence.", "")


def test_answer_grid_uses_the_run_or_the_answer():
    run = life_run()
    inside = state_after(run, 10)
    assert (answer_grid(run, inside) == run.generation(10)).all()
    reopened = type(inside).from_dict(inside.to_dict())  # saved answers have no grid
    assert (answer_grid(run, reopened) == run.generation(10)).all()
    past = state_after(run, 40)
    assert answer_grid(run, past) is past.grid


def test_highlight_state_fades_the_other_cells():
    run = life_run()
    grid = run.current
    image = highlight_state(run, grid, 1)
    cell = thumb_cell(grid.shape[1])
    plain = render(run.automaton, grid, cell)
    alive = np.argwhere(grid == 1)[0] * cell + cell // 2
    dead = np.argwhere(grid == 0)[0] * cell + cell // 2
    assert (image[tuple(alive)] == plain[tuple(alive)]).all()
    expected = plain[tuple(dead)] + (255 - plain[tuple(dead)].astype(float)) * DIM
    assert np.allclose(image[tuple(dead)], expected, atol=1)


def test_pattern_match_is_outlined():
    run = blinker_run()
    answer = find_pattern(run, "#\n#\n#")
    grid = run.generation(answer.generation)
    mask = match_mask(run, answer, grid.shape)
    assert (mask == (grid == 1)).all()  # the blinker's three cells
    image = outline_match(run, grid, mask)
    cell = thumb_cell(grid.shape[1])
    top, left = np.argwhere(mask)[0]
    assert (image[top * cell, left * cell] == MARK).all()  # top-left corner of the match


def test_pattern_match_found_rotated_uses_the_turned_shape():
    run = blinker_run()
    answer = find_pattern(run, "###", transforms=True)
    mask = match_mask(run, answer, run.current.shape)
    assert mask.sum() == 3


def test_a_pattern_that_only_fits_turned_is_outlined():
    life = load_preset("game-of-life").automaton
    life = replace(life, grid=replace(life.grid, width=9, height=4))
    run = simulate(life, build_world(life, {"kind": "text", "text": "#####"}), 0)
    answer = find_pattern(run, "\n".join("#####"), transforms=True)
    mask = match_mask(run, answer, run.current.shape)
    assert (mask == (run.current == 1)).all()


def test_timelines():
    run = blinker_run()
    cycle = cycle_answer(run)
    svg = timeline_svg(cycle)
    assert svg.startswith('<div class="cl-timeline"><img src="data:image/svg+xml;base64,')
    assert "repeats every 2 generations" in svg  # the alt text
    assert "Never" in stable_answer(run).text
    assert "repeats every 2" in timeline_svg(stable_answer(run))
    life = run.automaton
    still = simulate(life, build_world(life, {"kind": "text", "text": "##\n##"}), 3)
    assert "stays the same" in timeline_svg(stable_answer(still))
    long = life_run(50)
    nothing = cycle_answer(long, limit=5)
    assert nothing.status == "not_found"
    assert "Searched generations 0 to 50" in timeline_svg(nothing)
    assert timeline_svg(count_cells(long, 3, "alive")) is None


def test_page_header_is_filled_in_like_a_notebook():
    import datetime as dt

    from cellab.ui.answer_view import page_header

    run = life_run()
    run.world_source = {"kind": "random", "probabilities": {"alive": 0.3}, "seed": 1}
    assert page_header(run, today=dt.date(2026, 12, 6)) == [
        ("Experiment", "Game of Life"),
        ("Run", "20 generations, random world, seed 1"),
        ("Date", "6 Dec 2026"),
    ]
    run.world_source = {"kind": "draw", "text": "#"}
    run.meta["created"] = "2026-11-06T01:32:29"
    assert page_header(run)[1:] == [("Run", "20 generations, drawn world"), ("Date", "6 Nov 2026")]


def test_slide_prints_draw_no_hairlines():
    from cellab.ui.run_logic import GRID_LINE, LINE_MIN_CELL_PX

    assert thumb_cell(40) == LINE_MIN_CELL_PX - 1
    assert thumb_cell(1000) == 1
    run = life_run()
    image = highlight_state(run, run.current, 1)
    assert not (image == GRID_LINE).all(axis=2).any()
