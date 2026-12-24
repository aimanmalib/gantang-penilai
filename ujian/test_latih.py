"""Training control (penilai/latih.py) with a learner that is only arithmetic: order, checkpoints, resuming, time limits, the session."""
import json
import pathlib
import subprocess
import sys
import threading
import zipfile

import pytest

from penilai import latih, tetapan

CONFIG = tetapan.load()
PLAN = latih.Plan(steps=23, per_step=4, seed=7, save_every=5, identity={"slug": "x", "pairs": 10})
PAIRS = list(range(10))
LATER = float("inf")


class Learner:
    """Its weight depends on the order of all steps, so a repeated, missing or changed step changes it."""

    def __init__(self, stop_at=None, die_in_save=None):
        self.weight, self.stop_at, self.die_in_save, self.steps = 1, stop_at, die_in_save, []

    def step(self, number, pairs):
        if number == self.stop_at:
            raise KeyboardInterrupt
        self.steps.append(number)
        for p in pairs:
            self.weight = (self.weight * 31 + number * 7 + p) % 1_000_003
        return 0.5

    def save(self, folder):
        (folder / "adapter").mkdir()
        (folder / "adapter" / "adapter_model.safetensors").write_text(str(self.weight))
        if self.die_in_save and self.steps[-1] + 1 == self.die_in_save:
            raise KeyboardInterrupt

    def load(self, folder):
        self.weight = int((folder / "adapter" / "adapter_model.safetensors").read_text())


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        self.now += 1
        return self.now


def weight(folder):
    return (latih.checkpoint(folder) / "adapter" / "adapter_model.safetensors").read_text()


@pytest.fixture
def whole(tmp_path):
    result = latih.train(Learner(), PAIRS, PLAN, tmp_path / "whole", LATER)
    assert result["finished"] and result["step"] == 23 and result["losses"] == [0.5] * 5
    return weight(tmp_path / "whole")


@pytest.mark.parametrize("broken, kept", [({"stop_at": 5}, 5), ({"stop_at": 13}, 10), ({"stop_at": 22}, 20), ({"die_in_save": 15}, 10)])
def test_a_crash_changes_nothing(tmp_path, whole, broken, kept):
    with pytest.raises(KeyboardInterrupt):
        latih.train(Learner(**broken), PAIRS, PLAN, tmp_path, LATER)
    assert latih.checkpoint(tmp_path).name == f"step-{kept:06d}"
    again = Learner()
    result = latih.train(again, PAIRS, PLAN, tmp_path, LATER)
    assert again.steps == list(range(kept, 23)) and result["finished"]
    assert weight(tmp_path) == whole and result["losses"] == [0.5] * 5


def test_a_crash_before_the_first_checkpoint_starts_again(tmp_path, whole):
    with pytest.raises(KeyboardInterrupt):
        latih.train(Learner(stop_at=3), PAIRS, PLAN, tmp_path, LATER)
    assert latih.checkpoint(tmp_path) is None
    latih.train(Learner(), PAIRS, PLAN, tmp_path, LATER)
    assert weight(tmp_path) == whole


def test_time_up_keeps_the_last_step_and_the_next_run_goes_on(tmp_path, whole):
    tmp_path /= "run"
    first = latih.train(Learner(), PAIRS, PLAN, tmp_path, 26, clock=Clock())
    assert not first["finished"] and 5 < first["step"] < 23 and first["step"] % 5
    assert latih.checkpoint(tmp_path).name == f"step-{first['step']:06d}" and [p.name for p in tmp_path.iterdir()] == [latih.checkpoint(tmp_path).name]
    second = latih.train(Learner(), PAIRS, PLAN, tmp_path, LATER)
    assert second["finished"] and weight(tmp_path) == whole and second["seconds"] >= first["seconds"]


def test_no_step_starts_after_the_limit(tmp_path):
    learner = Learner()
    result = latih.train(learner, PAIRS, PLAN, tmp_path, 0, clock=Clock())
    assert not learner.steps and not result["finished"] and latih.checkpoint(tmp_path) is None


def test_a_checkpoint_of_another_run_is_refused(tmp_path):
    latih.train(Learner(), PAIRS, PLAN, tmp_path, LATER)
    other = latih.Plan(23, 4, 7, 5, {"slug": "x", "pairs": 11})
    with pytest.raises(latih.RunError, match="pairs differ"):
        latih.train(Learner(), PAIRS, other, tmp_path, LATER)


def test_a_loss_that_is_not_a_number_stops_the_run(tmp_path):
    learner = Learner()
    learner.step = lambda number, pairs: float("nan") if number == 7 else 0.1
    with pytest.raises(latih.RunError, match="step 7"):
        latih.train(learner, PAIRS, PLAN, tmp_path, LATER)
    assert latih.checkpoint(tmp_path).name == "step-000005"


def test_every_pass_uses_every_pair_once_in_its_own_order():
    drawn = [i for step in range(25) for i in latih.batch(10, step, PLAN)]
    turns = [drawn[at:at + 10] for at in range(0, 100, 10)]
    assert all(sorted(t) == PAIRS for t in turns) and len({tuple(t) for t in turns}) == 10
    assert latih.batch(10, 2, PLAN) == drawn[8:12]


def test_the_learning_rate_rises_and_falls_to_zero():
    rates = [latih.rate(s, 300, 0.06) for s in range(301)]
    assert 0 < rates[0] < 0.1 and max(rates) == rates[18] == 1 and rates[300] == 0
    assert rates[:19] == sorted(rates[:19]) and rates[18:] == sorted(rates[18:], reverse=True)


def test_batch_size_follows_the_longest_text():
    training = CONFIG["training"]
    assert latih.micro_batch(217, training, True) == (4, False) and latih.micro_batch(261, training, True) == (4, False)
    assert latih.micro_batch(262, training, True) == (8, True) and latih.micro_batch(217, training, False) == (1, True)
    with pytest.raises(latih.RunError):
        latih.micro_batch(513, training, True)


# --- a session ---

GOOD = {"scores": [[2, 1]] * 95 + [[1, 2]] * 5}
WEAK = {"scores": [[2, 1]] * 94 + [[1, 2]] * 6}


class Jobs:
    """Stands in for the processes: writes what they would write."""

    def __init__(self, out, sheets=None, shared_finished=True, fail=()):
        self.out, self.sheets, self.shared_finished, self.fail = out, sheets or {}, shared_finished, fail
        self.log, self.busy, self.lock = [], set(), threading.Lock()

    def __call__(self, gpu, words):
        with self.lock:
            assert gpu not in self.busy
            self.busy.add(gpu)
            self.log.append(words)
        what, slug, *rest = words
        if what == "base":
            for s in [slug, *rest]:
                (self.out / s).mkdir(exist_ok=True)
                (self.out / s / "base.json").write_text(json.dumps(self.sheets.get(s, WEAK)))
        elif slug not in self.fail:
            (self.out / slug / "step-000001").mkdir(parents=True, exist_ok=True)
            (self.out / slug / "run.json").write_text(json.dumps({"finished": self.shared_finished or slug != "umum"}))
        with self.lock:
            self.busy.discard(gpu)
        return int(slug in self.fail)


@pytest.mark.parametrize("gpus", [[0, 1], [0], [None]])
def test_session_trains_the_shared_start_then_the_families(tmp_path, gpus):
    jobs = Jobs(tmp_path, {"b": GOOD}, fail={"c"})
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "run.json").write_text('{"finished": true}')  # left by an earlier run: the failure still counts
    states = latih.session(["a", "b", "c", "d"], tmp_path, gpus, LATER, jobs, CONFIG)
    assert states == {"umum": "finished", "a": "finished", "b": "skipped: the foundation is already good enough", "c": "failed: exit code 1", "d": "finished"}
    parts = [w[1] for w in jobs.log if w[0] == "part"]
    assert parts[0] == "umum" and sorted(parts[1:]) == ["a", "c", "d"]
    assert all(w[w.index("--start") + 1].endswith("umum/step-000001") for w in jobs.log if w[0] == "part" and w[1] != "umum")


def test_no_family_starts_from_an_unfinished_shared_start(tmp_path):
    jobs = Jobs(tmp_path, shared_finished=False)
    states = latih.session(["a"], tmp_path, [0, 1], LATER, jobs, CONFIG)
    assert states == {"umum": "out of time", "a": "waits for the shared start"}
    assert "a" not in [w[1] for w in jobs.log if w[0] == "part"]


def test_no_family_starts_after_the_limit(tmp_path):
    states = latih.session(["a"], tmp_path, [0], 0, Jobs(tmp_path), CONFIG)
    assert states["a"] == "not started: out of time"


def test_an_earlier_run_is_taken_over(tmp_path):
    earlier, out = tmp_path / "earlier", tmp_path / "out"
    for name in ("umum", "a"):
        (earlier / name / "step-000009").mkdir(parents=True)
    (earlier / "umum" / "run.json").write_text("{}")
    (earlier / "log").mkdir()
    assert sorted(latih.take_over(earlier, out)) == ["a", "umum"]  # `a` died before its run.json, its checkpoint counts
    assert latih.checkpoint(out / "a").name == "step-000009" and not (out / "log").exists()
    assert latih.take_over(None, out) == []
    with pytest.raises(latih.RunError):
        latih.take_over(tmp_path / "earlier" / "log", out)


# --- the one file for the kernel ---

def test_the_archive_holds_what_the_code_reads_and_starts(tmp_path):
    latih.pack(tmp_path / "a.pyz")
    latih.pack(tmp_path / "b.pyz")
    assert (tmp_path / "a.pyz").read_bytes() == (tmp_path / "b.pyz").read_bytes()
    names = set(zipfile.ZipFile(tmp_path / "a.pyz").namelist())
    assert {"penjana/kedua/umum.py", "penjana/templat/umum.yaml", "config/latihan.json", "config/unit.json", "teras/set-intent.json"} <= names
    assert not [n for n in names if n.startswith(("state", "data-besar", "dalaman", "ujian"))]
    # Without the kit it gets as far as reading its environment: every module and the configuration loaded from the archive.
    ran = subprocess.run([sys.executable, str(tmp_path / "a.pyz"), "run", "hotel-availability"], capture_output=True, text=True, cwd=tmp_path, env={"KELUAR": str(tmp_path)})
    assert "KeyError: 'HAD_SAAT'" in ran.stderr
    assert (tmp_path / "a.pyz").stat().st_size * 4 / 3 < CONFIG["kaggle"]["source_bytes_max"] / 2


def test_only_families_of_set_a_are_trained(tmp_path, monkeypatch):
    for key, value in {"KELUAR": str(tmp_path), "HAD_SAAT": "100", "KIT": "k", "BASE": "b"}.items():
        monkeypatch.setenv(key, value)
    with pytest.raises(StopIteration):
        latih.main(["run", "fx-now-eur"])
    assert not list(pathlib.Path(tmp_path).iterdir())
