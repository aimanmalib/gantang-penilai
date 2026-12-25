"""Rounds of the queue with a chain, a node, a GPU account and a lab server that exist only here. The jobs are real processes."""
import datetime as dt
import json
import os
import sys
import time

import pytest
from palsu import CONFIG, World

from penilai import kerja, kitar, nilai, tetapan
from penilai.rantai import Refused

HOTEL, CREDIT, CLOUD, FLIGHT = "hotel-availability", "credit-score-verify", "cloud-resource-usage", "flight-availability"
FORECAST = {"gpus": 2, "seconds_before": 100, "seconds_per_step": 2, "seconds_per_family": 50}
PLAN = {"forecast": FORECAST, "kernels": [{"name": "gantang-latih-satu", "families": [HOTEL, CREDIT], "hours": 1.3, "hours_min": 0.9}],
        "continue_max": 1, "export": {"tries_max": 3, "families_max": 4}}
LAB = '''
import hashlib, json, pathlib, sys
sys.path[:0] = {path!r}
from palsu import record
a = sys.argv
source, target, words = pathlib.Path(a[a.index("--dari") + 1]), pathlib.Path(a[a.index("--ke") + 1]), a[-1].split()
assert words[:3] == ["bash", "ukur/eksport.sh", "run"] and (source / "code").exists() and (source / "run" / "umum" / "run.json").exists()
assert not list(source.rglob("state.pt"))
how = json.loads(pathlib.Path({how!r}).read_text())
if how.get("exit") == 75:
    sys.exit(75)
target.mkdir()
for word in words[3:]:
    slug, version, *rival = word.split(":")
    name, raw = f"{{slug}}-v{{version}}", f"package of {{slug}} {{version}}".encode()
    (target / f"{{name}}.safetensors").write_bytes(raw)
    if slug in how.get("killed", []):
        continue
    run = json.loads((source / "run" / slug / "run.json").read_text())
    shared = json.loads((source / "run" / "umum" / "run.json").read_text())
    training = run["identity"] | {{"steps": run["step"], "steps_planned": run["steps"], "shared_start": {{"steps": shared["step"]}}}}
    change = {{"verdict": how["verdict"]}} if "verdict" in how else {{}}
    if rival:
        told = json.loads((source / rival[0]).read_text())
        assert told["url"] == "https://example.org/rival" and told["sha256"] == hashlib.sha256(b"rival").hexdigest()
        change["opponent"] = told["name"]
    (target / f"{{name}}.json").write_text(json.dumps(record(slug, int(version), raw, training=training, **change)))
sys.exit(1 if how.get("killed") else 0)
'''
tolak = kitar.load_door()


class Door:
    """The GPU account: `results` is what a kernel leaves, by name."""
    max_hours = 8.0

    def __init__(self, state, clock):
        self.ledger, self.pushes, self.results, self.left, self.refuse = tolak.Ledger(state / "gpu.jsonl"), [], {}, 1.46, None
        self.clock = clock

    def quota_left(self):
        return self.left

    def push(self, name, payload, hours, args, live, earlier):
        if self.refuse:
            raise tolak.Refused(self.refuse)
        assert live and payload.exists()
        self.ledger.add(event="reserve", run=f"{name}@x", hours=hours)
        self.pushes.append((name, args, hours, earlier))
        return {"kernel": f"user/{name}"}

    def collect(self, name, folder, fetch):
        if name not in self.results:
            return {"status": "RUNNING"}
        parts, change = self.results[name]
        status = change.get("status", "COMPLETE")
        if parts is None:
            return {"status": status}
        for slug, steps in (("umum", 1500), *((s, 300) for s, word in parts.items() if s != "umum" and word == "finished")):
            run = {"step": steps, "steps": steps, "finished": True, "identity": {"slug": slug, "steps": steps, "pairs_sha256": f"pairs of {slug}"}} | change.get(slug, {})
            nilai.write_json(folder / "keluar" / slug / "run.json", run)
            (folder / "keluar" / slug / f"step-{steps:06d}").mkdir(exist_ok=True)
            (folder / "keluar" / slug / f"step-{steps:06d}" / "state.pt").write_text("large")
        nilai.write_json(folder / "keluar" / "session.json", {"parts": parts})
        return {"status": status}


class Queue(World):
    def __init__(self, tmp_path, plan=PLAN):
        super().__init__(tmp_path)
        self.lines, self.how, self.plan = [], tmp_path / "how.json", plan
        self.do(verdict="pass")
        lab = tmp_path / "lab.py"
        lab.write_text(LAB.format(path=[str(tetapan.ROOT), str(tetapan.ROOT / "ujian" / "fikstur")], how=str(self.how)))
        self.door = Door(self.state, self.clock)
        self.jobs = kerja.Jobs(self.state / "kerja", f"{sys.executable} {lab}", lambda: self.clock().timestamp(), lambda target: (target / "code").touch())
        self.live = True

    def do(self, **how):
        self.how.write_text(json.dumps(how))

    def finish(self):
        until = time.time() + 300  # the machine may be busy
        while (one := self.jobs.uncounted()) and self.jobs.state(*one) == "running":
            assert time.time() < until
            time.sleep(0.05)

    def go(self, **minutes):
        """One round, ten minutes after the last one. Jobs of earlier rounds have ended by then."""
        self.clock.wait(**(minutes or {"minutes": 10}))
        self.finish()
        for made in self.desk.records.glob("*.safetensors"):  # the public server serves what was published
            if (self.state / "terbit" / made.stem).exists():
                self.node.files[f"{CONFIG['registration']['public_url']}/adapter/{made.name}"] = made.read_bytes()
        self.lines.clear()
        now = kitar.Round(CONFIG, self.plan, self.state, self.desk, self.jobs, tolak, self.door, self.live, "true", None, self.lines.append)
        return now.go()

    def trained(self, name="gantang-latih-satu", change=None, **parts):
        words = {s.replace("_", "-"): w for s, w in parts.items()} or {HOTEL: "finished", CREDIT: "finished"}
        self.door.results[name] = ({"umum": "finished"} | words, change or {})

    def names(self):
        return [s["name"] for s in self.journal.sends()]

    @property
    def text(self):
        return "\n".join(self.lines)


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setenv("PERANAN_HENTI", str(tmp_path / "henti"))
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    return Queue(tmp_path)


def test_from_training_to_two_registrations(queue):
    assert queue.go() == 0
    assert queue.door.pushes == [("gantang-latih-satu", ["run", HOTEL, CREDIT], 1.3, None)]
    queue.go()
    assert "is not finished" in queue.text and len(queue.door.pushes) == 1
    queue.trained()
    queue.go()  # collects the kernel, starts the export
    assert queue.jobs.uncounted() and queue.names() == []
    queue.go()  # brings the packages in and puts them online
    queue.go()
    assert queue.names() == [f"{HOTEL}-v1"]
    queue.node.say(2100, "HOTEL_AVAILABILITY")
    queue.go()
    assert queue.names() == [f"{HOTEL}-v1"] and "still at the endpoint" in queue.text
    queue.node.say(2100, "HOTEL_AVAILABILITY", stage="awaiting_compatible_material")
    queue.go()
    assert queue.names() == [f"{HOTEL}-v1", f"{CREDIT}-v1"]
    for _ in range(3):
        queue.go()
    assert len(queue.names()) == 2 and len(queue.door.pushes) == 1 and len(queue.jobs.all()) == 1


def test_the_message_about_a_start_says_when_it_should_end(queue):
    queue.go()
    end = queue.clock() + dt.timedelta(seconds=100 + 1500 * 2 + 1 * (300 * 2 + 50))  # two families fill one round of two GPUs
    assert f"expected end {end.astimezone(dt.UTC):%d %b %H:%M} UTC, at most 1.3 hours" in queue.text


def test_the_forecast_counts_rounds_and_a_shared_start_that_exists(queue):
    now = kitar.Round(CONFIG, PLAN, queue.state, queue.desk, queue.jobs, tolak, queue.door)
    assert now.forecast(["a", "b", "c"], None).total_seconds() == 100 + 3000 + 2 * 650
    for word, shared in (("finished", 0), ("out of time", 3000)):
        nilai.write_json(queue.state / "keluar" / "before" / "keluar" / "session.json", {"parts": {"umum": word}})
        assert now.forecast(["a"], "before").total_seconds() == 100 + shared + 650


def test_a_dry_round_starts_nothing(queue):
    queue.live = False
    assert queue.go() == 0
    assert "would push gantang-latih-satu" in queue.text
    assert not queue.door.pushes and not list(queue.state.iterdir())


def test_missing_gas_does_not_hold_up_training(queue):
    queue.chain.gas = 0
    queue.add()
    (queue.state / "terbit").mkdir()
    (queue.state / "terbit" / f"{HOTEL}-v1").touch()
    queue.go()
    assert "wei" in queue.text and queue.names() == [] and len(queue.door.pushes) == 1


# --- training ---

def test_an_unfinished_kernel_is_continued_from_its_output(queue):
    queue.go()
    queue.trained(hotel_availability="finished", credit_score_verify="out of time")
    queue.go()
    assert queue.door.pushes[1] == ("gantang-latih-satu-b", ["run", CREDIT], 1.3, "gantang-latih-satu")
    queue.trained("gantang-latih-satu-b", credit_score_verify="failed: exit code 1")
    queue.go()
    queue.go()
    assert len(queue.door.pushes) == 2  # continue_max
    queue.plan = PLAN | {"kernels": [*PLAN["kernels"], {"name": "gantang-latih-dua", "families": [CLOUD], "hours": 1, "hours_min": 0.5}]}
    queue.go()
    assert queue.door.pushes[2] == ("gantang-latih-dua", ["run", CLOUD], 1, "gantang-latih-satu-b")  # one given up does not hold up the next


def test_a_kernel_that_left_nothing_is_no_source(queue):
    queue.go()
    queue.door.results["gantang-latih-satu"] = (None, {"status": "ERROR"})
    queue.go()
    assert queue.door.pushes[1] == ("gantang-latih-satu-b", ["run", HOTEL, CREDIT], 1.3, None)


def test_a_kernel_that_ended_with_an_error_is_no_source_either(queue):
    """Kaggle does not hand on the output of a kernel that failed, even when we could download it."""
    queue.go()
    queue.trained(change={"status": "ERROR"}, hotel_availability="finished", credit_score_verify="out of time")
    queue.go()
    assert queue.door.pushes[1] == ("gantang-latih-satu-b", ["run", CREDIT], 1.3, None)


def test_a_push_that_never_arrived_is_repeated_under_another_name(queue, monkeypatch):
    queue.go()

    def unknown(*_):
        raise tolak.ApiError("GetKernelSessionStatus", 404, "")

    monkeypatch.setattr(queue.door, "collect", unknown)
    monkeypatch.setattr(kitar.Round, "is_old", lambda self, name: False)
    queue.go()
    assert len(queue.door.pushes) == 1
    monkeypatch.setattr(kitar.Round, "is_old", lambda self, name: name == "gantang-latih-satu")
    queue.go()
    assert [p[0] for p in queue.door.pushes] == ["gantang-latih-satu", "gantang-latih-satu-b"]


def test_a_later_kernel_waits_for_its_generators_and_reads_the_shared_start(queue):
    queue.plan = PLAN | {"kernels": [*PLAN["kernels"], {"name": "gantang-latih-dua", "families": [CLOUD, "agent-task"], "hours": 1, "hours_min": 0.5, "fresh": True}]}
    queue.go()
    queue.trained()
    known = (tetapan.ROOT / "penjana" / "agent_task.py").exists()
    queue.go()
    if not known:
        assert "waits for the generators of agent-task" in queue.text and len(queue.door.pushes) == 1
    queue.plan["kernels"][1]["families"] = [CLOUD, FLIGHT]
    queue.go()
    assert known or queue.door.pushes[1] == ("gantang-latih-dua", ["run", CLOUD, FLIGHT, "--fresh"], 1, "gantang-latih-satu")


def test_a_small_quota_shortens_the_request_and_a_smaller_one_waits(queue):
    queue.door.left = 0.89
    queue.go()
    assert not queue.door.pushes and "at least 0.9" in queue.text
    queue.door.left = 1.009
    queue.go()
    assert queue.door.pushes[0][2] == 1.0


def test_three_losses_stop_new_training_only(queue):
    for number, slug in enumerate((HOTEL, CREDIT, CLOUD)):
        queue.journal.add("status", name=f"{slug}-v1", id=number, status="rejected", stage="rejected", outcome="lost")
        assert not (queue.state / "henti-latihan").exists()
        if number < 2:
            queue.door.left = 0  # nothing is pushed in the meantime
        else:
            queue.door.left = 5
        queue.go()
    assert (queue.state / "henti-latihan").exists() and not queue.door.pushes and "all lost" in queue.text
    queue.add(FLIGHT)
    queue.go()
    queue.go()
    assert queue.names() == [f"{FLIGHT}-v1"]  # what was made before is still registered


def test_nothing_is_trained_after_the_last_day(queue):
    queue.go(days=5)
    assert not queue.door.pushes and "closed" in queue.text


# --- export ---

def losses(queue):
    return len(queue.journal.quality())


def test_a_package_without_a_record_is_a_technical_failure_and_tried_again(queue):
    """LS2: the checker was killed, the package stayed, the record never came."""
    queue.go()
    queue.trained()
    queue.do(killed=[HOTEL])
    queue.go()
    queue.finish()
    queue.do()
    queue.go()
    assert "interrupted" in queue.text and losses(queue) == 0
    first, second = queue.jobs.all()
    assert first[1]["versions"] == {HOTEL: 1, CREDIT: 1} and second[1]["versions"] == {HOTEL: 1}
    assert (first[0] / "hasil" / f"{HOTEL}-v1.safetensors").exists() and not (queue.desk.records / f"{HOTEL}-v1.safetensors").exists()
    queue.go()
    assert json.loads((queue.desk.records / f"{HOTEL}-v1.json").read_text())["verdict"] == "pass"
    assert losses(queue) == 0 and not (queue.state / "henti-latihan").exists() and len(queue.jobs.all()) == 2


def test_an_export_that_always_fails_is_given_up_and_is_no_loss(queue):
    queue.go()
    queue.trained(hotel_availability="finished", credit_score_verify="skipped: the foundation is already good enough")
    queue.do(killed=[HOTEL])
    for _ in range(6):
        queue.go()
    assert len(queue.jobs.all()) == 3 and losses(queue) == 0 and not (queue.state / "henti-latihan").exists()


def test_a_machine_without_room_is_not_a_try(queue):
    queue.go()
    queue.trained()
    queue.do(exit=75)
    for _ in range(5):
        queue.go()
    queue.finish()
    assert len(queue.jobs.all()) == 5 and queue.jobs.failures(HOTEL, 1) == 0
    queue.do()
    queue.go()
    queue.go()
    assert (queue.desk.records / f"{HOTEL}-v1.json").exists()


def test_a_job_whose_process_is_gone_is_tried_again(queue):
    queue.go()
    queue.trained()
    queue.go()
    queue.go()
    folder, job = queue.jobs.all()[0]
    (folder / "rc").unlink()
    (folder / "counted.json").unlink()
    assert queue.jobs.state(folder, job) == "lost"
    assert queue.jobs.state(folder, job | {"pid": os.getpid()}) == "lost"  # the number now belongs to somebody else
    assert queue.jobs.state(folder, job | {"pid": os.getpid(), "process": kerja.process_start(os.getpid())}) == "running"


def test_a_trial_run_is_neither_exported_nor_registered(queue):
    """LS1: 20 steps on a shared start of 60, with the verdict `pass`."""
    queue.go()
    queue.trained(change={HOTEL: {"steps": 20, "step": 20}})
    queue.go()
    assert "shortened trial" in queue.text and queue.jobs.all()[0][1]["versions"] == {CREDIT: 1}
    queue.add(CLOUD, training={"steps": 20, "steps_planned": 20, "shared_start": {"steps": 60}})
    queue.go()
    queue.go()
    assert f"{CLOUD}-v1 is not registered: a shortened trial" in queue.text and queue.names() == [f"{CREDIT}-v1"]


def test_a_shortened_shared_start_makes_every_family_a_trial(queue):
    queue.go()
    queue.trained(change={"umum": {"step": 60}})
    queue.go()
    assert queue.jobs.all() == []


def test_a_dry_round_does_not_export(queue):
    queue.go()
    queue.trained()
    queue.do(exit=75)
    queue.go()
    queue.go()
    queue.finish()
    tries, queue.live = len(queue.jobs.all()), False
    queue.go()
    assert "would export" in queue.text and len(queue.jobs.all()) == tries


def test_an_adapter_that_fails_the_gate_stays_here(queue):
    queue.go()
    queue.trained()
    queue.do(verdict="fail: too unlikely to win")
    for _ in range(4):
        queue.go()
    assert queue.names() == [] and len(queue.jobs.all()) == 1
    assert not (queue.state / "terbit").exists()
    rival(queue)  # a stronger opponent does not make it worth another look
    queue.go()
    assert len(queue.jobs.all()) == 1


def test_results_that_do_not_fit_are_not_taken(tmp_path):
    from palsu import record
    package, said = tmp_path / "p", tmp_path / "r"
    package.write_bytes(b"package")
    said.write_text(json.dumps(record()))
    assert kerja.broken(package, said, HOTEL, 1) is None
    assert kerja.broken(package, said, HOTEL, 2) and kerja.broken(package, said, CREDIT, 1)
    package.write_bytes(b"other")
    assert kerja.broken(package, said, HOTEL, 1) == "the record is about another package"
    said.write_text("{")
    assert "cannot be read" in kerja.broken(package, said, HOTEL, 1)
    said.unlink()
    said.symlink_to(package)
    assert "link" in kerja.broken(package, said, HOTEL, 1)


def rival(queue):
    from palsu import keccak
    queue.node.files["https://example.org/rival"] = b"rival"
    queue.node.champions["HOTEL_AVAILABILITY"] = {"registration_id": 900, "wasm_url": "https://example.org/rival", "wasm_hash": keccak(b"rival")[2:], "author_address": "0x1"}


def test_an_adapter_that_became_active_is_the_new_opponent(queue):
    queue.go()
    queue.trained(hotel_availability="finished")
    queue.go()
    queue.go()
    rival(queue)
    queue.go()  # the measurement is out of date: refused, and exported again against the rival
    assert queue.names() == [] and queue.jobs.uncounted()[1] | {"at": 0, "pid": 0, "process": 0} == {
        "versions": {HOTEL: 2}, "opponents": {HOTEL: "registration-900.safetensors"}, "at": 0, "pid": 0, "process": 0}
    queue.go()
    queue.go()
    assert queue.names() == [f"{HOTEL}-v2"]


def test_a_rival_with_another_hash_is_not_used(queue):
    rival(queue)
    queue.node.files["https://example.org/rival"] = b"something else"
    queue.go()
    queue.trained(hotel_availability="finished")
    queue.go()
    assert "another hash" in queue.text and queue.jobs.all() == []


def test_a_new_version_after_a_technical_refusal_only_when_asked(queue):
    queue.go()
    queue.trained(hotel_availability="finished")
    for _ in range(3):
        queue.go()
    (queue.state / "ulang").mkdir()
    (queue.state / "ulang" / HOTEL).touch()
    queue.go()
    assert len(queue.jobs.all()) == 1  # asked too early: the node has not refused anything
    (queue.state / "ulang" / HOTEL).unlink()
    queue.node.say(2100, "HOTEL_AVAILABILITY", "rejected", "rejected", None, "gave up after 3 failed evaluation attempts: remote executor unreachable")
    queue.go()
    assert len(queue.jobs.all()) == 1 and losses(queue) == 0
    (queue.state / "ulang" / HOTEL).touch()
    for _ in range(3):
        queue.go(hours=1)
    assert queue.names() == [f"{HOTEL}-v1", f"{HOTEL}-v2"] and not (queue.state / "ulang" / HOTEL).exists()


# --- registration ---

def test_an_interrupted_registration_is_repeated_by_the_queue(queue):
    queue.door.left = 0
    queue.add(), queue.add(CREDIT)
    queue.chain.fault = "before"
    queue.go()
    queue.chain.fault = None
    queue.go()
    assert "not settled" in queue.text and queue.chain.names() == []
    queue.go(minutes=30)
    assert [(s["name"], s["id"]) for s in queue.journal.sends()] == [(f"{HOTEL}-v1", 2100)] and queue.chain.names() == ["registerWasm"]


def test_the_owner_stops_registrations_but_not_the_round(queue, tmp_path):
    queue.add()
    (tmp_path / "henti").touch()
    queue.go()
    assert queue.go() == 5
    assert queue.chain.names() == [] and len(queue.door.pushes) == 1


def test_a_fault_of_one_step_does_not_stop_the_others(queue):
    def broken(*_):
        raise Refused("the node is down")

    queue.node.champion = broken
    queue.add()
    assert queue.go() == 0 and len(queue.door.pushes) == 1
    queue.door.refuse = "a GPU kernel of this account is still running"
    assert queue.go() == 0


# --- the marks others wait for ---

def test_a_wave_is_ready_and_later_decided(queue):
    queue.plan = {**PLAN, "kernels": [{**PLAN["kernels"][0], "families": [HOTEL, CREDIT, CLOUD, FLIGHT]}]}
    ready, decided = queue.state / "gelombang-1-siap", queue.state / "gelombang-1-diputuskan"
    queue.go()
    skipped = "skipped: the foundation is already good enough"
    queue.trained(hotel_availability="finished", credit_score_verify=skipped, cloud_resource_usage=skipped, flight_availability=skipped)
    queue.go()
    queue.go()
    assert not ready.exists()
    queue.go()
    assert ready.exists() and not decided.exists() and not (queue.state / "gelombang-2-siap").exists()
    queue.node.say(2100, "HOTEL_AVAILABILITY", "active", "canonical", "won")
    queue.go()
    assert decided.exists()


def test_the_real_plan_and_the_real_door():
    plan, config = json.loads(kitar.PLAN.read_text()), tetapan.load()
    names = [n for e in plan["kernels"] for n in (e["name"], e["name"] + "-b")]
    assert len(names) == len(set(names)) and all(n.startswith(config["kaggle"]["name_prefix"]) for n in names)
    assert {s for e in plan["kernels"] for s in e["families"]} <= {f["slug"] for f in config["families"]}
    assert all(0 < e["hours_min"] <= e["hours"] for e in plan["kernels"]) and plan["continue_max"] < len(kitar.SUFFIXES)
    assert sum(e["hours"] for e in plan["kernels"]) <= config["training"]["gpu_hours_total_max"]


def test_a_record_of_the_repository_counts_as_a_version(queue, monkeypatch, tmp_path):
    """On a fresh clone state/ is empty, and the next package still may not take the name of an old one."""
    monkeypatch.setattr(tetapan, "RECORDS", tmp_path / "kept")
    nilai.write_json(tmp_path / "kept" / f"{HOTEL}-v1.json", {"version": 1})
    now = kitar.Round(CONFIG, PLAN, queue.state, queue.desk, queue.jobs, tolak, queue.door)
    assert set(now.records(HOTEL)) == {1}
