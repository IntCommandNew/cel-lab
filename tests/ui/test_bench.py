import base64
import re
import xml.etree.ElementTree as ET

import pytest

from cellab.ui.bench import _OBJECTS, bench_html, bench_svg


@pytest.mark.parametrize("thing", sorted(_OBJECTS))
def test_each_drawing_is_valid_svg_on_the_bench(thing):
    root = ET.fromstring(bench_svg(thing))
    assert root.tag.endswith("svg")
    assert root.findall("{http://www.w3.org/2000/svg}line"), "the bench line"


def test_bench_html_is_a_decorative_image_and_the_message():
    page = bench_html("dish", "No saved runs yet.")
    assert 'alt=""' in page  # decorative: the sentence says it all
    assert "<p>No saved runs yet.</p>" in page
    svg = base64.b64decode(re.search(r"base64,([^\"]+)", page).group(1)).decode("utf-8")
    assert "<ellipse" in svg


def test_unknown_objects_are_refused():
    with pytest.raises(KeyError):
        bench_svg("microscope")
