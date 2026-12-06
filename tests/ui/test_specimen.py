import base64
import re
from dataclasses import replace

import pytest

from cellab.model import validate_json
from cellab.model.definition import Neighborhood
from cellab.presets import preset_path
from cellab.ui.specimen import neighborhood_img, neighbour_cells, specimen_html, stain_chips


def preset(preset_id):
    return validate_json(preset_path(preset_id).read_text(encoding="utf-8")).automaton


@pytest.mark.parametrize(
    ("kind", "radius", "side"),
    [("moore", 1, 3), ("moore", 2, 5), ("von_neumann", 1, 3), ("von_neumann", 2, 5)],
)
def test_neighbour_cells_match_the_neighbourhood_size(kind, radius, side):
    nb = Neighborhood(kind, radius)
    rows, cols, cells = neighbour_cells(nb)
    assert (rows, cols) == (side, side)
    assert len(cells) == nb.size
    assert (radius, radius) not in cells  # the cell itself is not its own neighbour


def test_elementary_neighbours_are_left_and_right():
    assert neighbour_cells(Neighborhood("elementary")) == (1, 3, {(0, 0), (0, 2)})


def test_neighbourhood_drawing_has_one_square_per_cell():
    img = neighborhood_img(Neighborhood("von_neumann", 2))
    svg = base64.b64decode(re.search(r"base64,([^\"]+)", img).group(1)).decode("utf-8")
    assert svg.count("<rect") == 25
    assert svg.count('fill="#2E2A5C"') == 1  # the centre cell
    assert svg.count('fill="#8FB0D8"') == 12
    assert 'alt="12 neighbours around the centre cell"' in img


def test_stain_chips_show_symbol_name_and_default():
    chips = stain_chips(preset("brians-brain"))
    assert chips.count('class="cl-chip"') == 3
    assert '>off <span class="cl-chip-note">(default)</span>' in chips
    # light stains get dark symbols, dark stains white ones
    assert re.search(r'background:#[0-9A-Fa-f]{6};color:#FFFFFF">F<', chips)


def test_specimen_lists_world_rules_and_escapes_names():
    life = preset("game-of-life")
    page = specimen_html(life, "data:image/png;base64,AAAA")
    assert 'class="cl-label-name">Game of Life<' in page
    assert "40 x 30, edges wrap around" in page
    assert page.count("<li>") == len(life.rules)
    assert "40 x 30, 2 states" in page

    odd = replace(life, name="<Life & co>")
    assert "&lt;Life &amp; co&gt;" in specimen_html(odd, "x")
