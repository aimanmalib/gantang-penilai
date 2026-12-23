"""The step size and the training place follow from the measurement."""
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("ramal", ROOT / "ukur" / "ramal.py")
ramal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ramal)

TRAINING = {"shared_start_steps": 1500, "family_steps": 300, "max_hours_per_adapter": 3, "gpu_hours_total_max": 8, "pairs_per_step_options": [4, 8, 16]}


# With 14 families the GPU does 5,700 steps. Seconds per pair at which each size stops fitting in 8 hours: 0.316, 0.632, 1.263.
@pytest.mark.parametrize("gpu, pairs, fits", [(0.31, 16, True), (0.32, 8, True), (0.64, 4, True), (1.27, 4, False)])
def test_largest_step_that_fits(gpu, pairs, fits):
    best = ramal.choose(TRAINING, 14, {"lab-cpu": 100.0, "kaggle-gpu": gpu})
    assert (best["pairs_per_step"], best["fits"]) == (pairs, fits)
    assert best["place"] == {"shared_start": "kaggle-gpu", "family": "kaggle-gpu"}


def test_a_short_job_stays_on_the_lab_server():
    best = ramal.choose(TRAINING, 14, {"lab-cpu": 2.0, "kaggle-gpu": 0.1})  # family 2.7 h, shared start 13.3 h
    assert best["place"] == {"shared_start": "kaggle-gpu", "family": "lab-cpu"}
    assert best["gpu_total"] == pytest.approx(1500 * 16 * 0.1 / 3600)


def test_config_matches_the_measurement(capsys):
    assert ramal.main() == 0, capsys.readouterr().out


def test_node_batch_stays_under_twenty_minutes():
    measured = json.loads((ROOT / "rekod" / "ukuran.json").read_text())
    assert 30 * measured["score_seconds_per_text"] < 20 * 60


def test_step_seconds_come_from_the_measured_pair():
    measured = json.loads((ROOT / "rekod" / "ukuran.json").read_text())
    step = measured["train_step"]
    pair = next(r["s_per_pair"] for r in measured["lab_cpu"]["train"] if r["tokens"] == step["tokens"])
    assert measured["train_seconds_per_step"] == pytest.approx(step["pairs"] * pair)
