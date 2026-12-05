from dataclasses import replace

import pytest

from cellab.model import validate
from cellab.presets import load_preset


def _resized(name, width, height):
    a = load_preset(name).automaton
    return replace(a, grid=replace(a.grid, width=width, height=height))


@pytest.fixture
def resized():
    """resized(preset name, width, height) -> the preset's automaton on a smaller grid."""
    return _resized


@pytest.fixture
def life():
    return _resized("game-of-life", 12, 10)


@pytest.fixture
def noisy():
    """A small automaton with random rules."""
    result = validate(
        {
            "name": "Noisy",
            "grid": {"width": 6, "height": 5},
            "states": [
                {"name": "off", "symbol": ".", "color": "#F3F5F8"},
                {"name": "on", "symbol": "#", "color": "#2E2A5C"},
            ],
            "default_state": "off",
            "rules": [
                {"from": "off", "to": "on", "when": {"count": "on", "ge": 1}, "probability": 0.3},
                {"from": "on", "to": "off", "probability": 0.6},
            ],
        }
    )
    assert result.ok, result.issues
    return result.automaton
