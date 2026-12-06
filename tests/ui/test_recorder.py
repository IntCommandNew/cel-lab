import base64
import re

import numpy as np
import pytest

from cellab.ui.recorder import MAX_POINTS, nice_step, recorder_html, scale


@pytest.mark.parametrize(
    ("span", "divisions", "step"),
    [(50, 10, 5), (237, 10, 50), (410, 4, 200), (3, 10, 1), (0, 4, 1), (10_000, 10, 1000)],
)
def test_nice_step(span, divisions, step):
    assert nice_step(span, divisions) == step


def test_scale_covers_the_span():
    assert scale(237, 10) == (50, 5)  # 0..250
    assert scale(50, 10) == (5, 10)
    assert scale(0, 4) == (1, 1)  # an empty run still has one division


def _svg(page: str) -> str:
    data = re.search(r'src="data:image/svg\+xml;base64,([^"]+)"', page).group(1)
    return base64.b64decode(data).decode("utf-8")


def test_ink_up_to_the_pen_and_faded_after():
    table = np.arange(51).reshape(-1, 1)
    page = recorder_html(table, ["alive"], ["#2E2A5C"], 20)
    lines = re.findall(r"<polyline[^>]*>", _svg(page))
    assert len(lines) == 2
    faded, ink = lines
    assert 'opacity="0.28"' in faded and "opacity" not in ink
    assert ink.count(",") == 21  # generations 0..20
    assert faded.count(",") == 31  # generations 20..50
    assert 'class="cl-rec-pen" style="left:40.00%"' in page  # 20 of 0..50


def test_pen_at_the_end_has_no_faded_ink_and_one_nib_per_trace():
    table = np.array([[1, 5], [2, 4], [3, 3]])
    page = recorder_html(table, ["a", "b"], ["#111111", "#222222"], 2)
    assert "opacity" not in _svg(page)
    assert page.count('class="cl-rec-nib"') == 2
    assert "pen is at generation 2" in page and "state a, b" in page


def test_long_runs_are_thinned_but_keep_the_pen_point():
    table = np.arange(10_001).reshape(-1, 1)
    page = recorder_html(table, ["x"], ["#000000"], 4_321)
    points = sum(line.count(",") for line in re.findall(r"<polyline[^>]*>", _svg(page)))
    assert points <= 2 * MAX_POINTS + 4
    x = 4_321 * 1000 / 10_000
    assert f"{x:.1f}," in _svg(page)


def test_axis_labels_on_round_numbers():
    table = np.array([[0], [410]] + [[100]] * 48)  # 50 generations, max 410
    page = recorder_html(table, ["alive"], ["#000000"], 0)
    assert re.findall(r'bottom:[\d.]+%">([\d,]+)<', page) == ["0", "200", "400", "600"]
    xs = re.findall(r'left:[\d.]+%">([\d,]+)<', page)
    assert xs[0] == "0" and xs[-1] == "50" and len(xs) == 11
    assert "--nx:10;--ny:3" in page
