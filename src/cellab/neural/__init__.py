"""Run the Deliverable 3 models in the app, with NumPy only (never torch; see AGENTS.md).

The models are trained in experiments/ (the notebooks); this package only reads their committed
weights and computes predictions, so the app can compare a network's guess with the simulation.
"""

from cellab.neural.checkpoint import CheckpointError, load_checkpoint
from cellab.neural.cnn import CNN, load_cnn, predict
from cellab.neural.models import (
    AUTOMATA,
    BY_ID,
    HORIZONS,
    DatasetAutomaton,
    available_horizons,
    dataset_automaton,
    load_model,
    model_path,
    start_world,
)

__all__ = [
    "AUTOMATA",
    "BY_ID",
    "CNN",
    "HORIZONS",
    "CheckpointError",
    "DatasetAutomaton",
    "available_horizons",
    "dataset_automaton",
    "load_checkpoint",
    "load_cnn",
    "load_model",
    "model_path",
    "predict",
    "start_world",
]
