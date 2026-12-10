import io
import pickle
import zipfile

import numpy as np
import pytest

from cellab.engine import random_world
from cellab.neural import (
    AUTOMATA,
    HORIZONS,
    CheckpointError,
    available_horizons,
    dataset_automaton,
    load_checkpoint,
    load_model,
    model_path,
    predict,
    start_world,
)
from cellab.neural.cnn import _erf
from cellab.neural.models import ROOT, start_probabilities
from experiments import make_dataset

RUNS = ROOT / "experiments" / "nn" / "runs"


def test_catalogue_matches_the_dataset_generator():
    ours = {a.id: (a.source, a.size, a.density, a.split) for a in AUTOMATA}
    theirs = {
        s["id"]: (s["source"], tuple(s["size"]), tuple(s["density"]), s["split"])
        for s in make_dataset.AUTOMATA
    }
    assert ours == theirs
    for spec in make_dataset.AUTOMATA:
        assert dataset_automaton(spec["id"]) == make_dataset.dataset_automaton(spec)


def test_start_worlds_are_drawn_like_the_dataset():
    for spec in AUTOMATA:
        automaton = dataset_automaton(spec.id)
        raw = {**vars(spec), "size": list(spec.size), "density": list(spec.density)}
        a = start_probabilities(automaton, spec, np.random.default_rng(7))
        b = make_dataset.start_probabilities(automaton, raw, np.random.default_rng(7))
        assert a == b
        world = start_world(spec.id, 7)
        assert world.shape == spec.size and world.dtype == np.uint8
        assert np.array_equal(world, start_world(spec.id, 7))


def test_every_model_is_committed():
    for spec in AUTOMATA:
        assert available_horizons(spec.id) == list(HORIZONS)


@pytest.mark.parametrize("automaton_id", [a.id for a in AUTOMATA])
def test_numpy_cnn_reproduces_the_saved_predictions(automaton_id):
    """predictions.npz holds the PyTorch model's own predictions on 8 test worlds per horizon.
    The NumPy forward pass must agree on (almost) every cell: the only differences allowed are
    near-ties between two states, where float32 on a GPU and here may round differently."""
    saved = np.load(RUNS / automaton_id / "predictions.npz")
    for n in HORIZONS:
        model = load_model(automaton_id, n)
        assert (model.automaton, model.horizon) == (automaton_id, n)
        inputs = saved[f"{automaton_id}__n{n}__input"]
        expected = saved[f"{automaton_id}__n{n}__predicted"]
        got = predict(model, inputs)
        assert got.shape == expected.shape and got.dtype == np.uint8
        assert (got == expected).mean() >= 0.998, (automaton_id, n)
        assert np.array_equal(predict(model, inputs[0]), got[0])  # one world = batch of one


def test_one_step_models_learnt_the_rule():
    # n = 1 is (nearly) perfect in the results; check it against the engine on fresh worlds
    from cellab.engine import step

    for spec in AUTOMATA:
        automaton = dataset_automaton(spec.id)
        model = load_model(spec.id, 1)
        worlds = np.stack([start_world(spec.id, seed) for seed in range(4)])
        truth = np.stack([step(automaton, w) for w in worlds])
        assert (predict(model, worlds) == truth).mean() >= 0.999, spec.id


def test_erf_approximation():
    import math

    x = np.linspace(-5, 5, 2001)
    exact = np.array([math.erf(v) for v in x])
    assert np.abs(_erf(x) - exact).max() < 2e-7


def test_predict_rejects_unknown_states():
    model = load_model("game-of-life", 1)
    with pytest.raises(ValueError):
        predict(model, np.full((32, 32), 2, dtype=np.uint8))


def _pt(tmp_path, payload: bytes, name="m"):
    path = tmp_path / "x.pt"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"{name}/data.pkl", payload)
        z.writestr(f"{name}/byteorder", "little")
    return path


class _Evil:
    def __reduce__(self):
        return (print, ("this must never run",))


def test_checkpoint_reader_refuses_code(tmp_path, capsys):
    path = _pt(tmp_path, pickle.dumps({"a": _Evil()}))
    with pytest.raises(CheckpointError, match="refused"):
        load_checkpoint(path)
    assert "must never run" not in capsys.readouterr().out


def test_checkpoint_reader_reads_plain_data_and_rejects_junk(tmp_path):
    assert load_checkpoint(_pt(tmp_path, pickle.dumps({"n": 4, "s": [1, "x"]}))) == {
        "n": 4,
        "s": [1, "x"],
    }
    junk = tmp_path / "junk.pt"
    junk.write_bytes(b"not a zip")
    with pytest.raises(CheckpointError):
        load_checkpoint(junk)
    with pytest.raises(CheckpointError):
        load_checkpoint(_pt(tmp_path, io.BytesIO(b"\x80\x04garbage").getvalue()))


def test_model_path_override(monkeypatch, tmp_path):
    monkeypatch.setenv("CELLAB_NN_DIR", str(tmp_path))
    assert model_path("voter", 8) == tmp_path / "voter" / "weights" / "voter_cnn_n8.pt"
    assert available_horizons("voter") == []


def test_random_world_used_like_the_dataset():
    # start_world draws its own seed for random_world; the world matches the drawn shares roughly
    world = start_world("voter", 3)
    automaton = dataset_automaton("voter")
    probabilities = start_probabilities(automaton, AUTOMATA[0], np.random.default_rng(3))
    rng = np.random.default_rng(3)
    start_probabilities(automaton, AUTOMATA[0], rng)
    assert np.array_equal(world, random_world(automaton, probabilities, int(rng.integers(2**32))))
