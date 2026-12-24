"""Rules of kaggle/tolak.py, against an account that exists only in memory."""
import datetime as dt
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("tolak", ROOT / "kaggle" / "tolak.py")
tolak = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tolak)

NOW = dt.datetime(2026, 12, 24, 1, 0, tzinfo=dt.UTC)
NAME = "gantang-latih-uji"


class Account:
    def __init__(self):
        self.kernels = {"someone/other-entry": {"status": "COMPLETE", "gpu": True, "ran": "2026-12-24T00:30:00Z"}}
        self.quota = {"timeUsed": "3600s", "timeReserved": "0s", "totalTimeAllowed": "108000s"}
        self.pushed, self.push_error, self.private, self.output = [], None, True, {}

    def __call__(self, method, body):
        if method == "ListKernels":
            return {"kernels": [{"ref": ref, "lastRunTime": k["ran"]} for ref, k in self.kernels.items()]}
        if method == "GetAcceleratorQuotaStatistics":
            return {"gpuQuota": self.quota}
        if method == "SaveKernel":
            if self.push_error:
                raise self.push_error
            self.pushed.append(body)
            self.kernels[body["slug"]] = {"status": "RUNNING", "gpu": True, "ran": "2026-12-24T01:00:00Z"}
            return {"ref": body["slug"], "versionNumber": 1}
        kernel = self.kernels[f"{body['userName']}/{body['kernelSlug']}"]
        if method == "GetKernelSessionStatus":
            if kernel["status"] == "unreadable":
                raise tolak.ApiError(method, 403, "denied")
            return {"status": kernel["status"]} if kernel["status"] else {}
        if method == "GetKernel":
            return {"metadata": {"enableGpu": kernel["gpu"], "isPrivate": self.private}}
        assert method == "ListKernelSessionOutput"
        return self.output


@pytest.fixture
def account():
    return Account()


@pytest.fixture
def door(account, tmp_path):
    config = json.loads((ROOT / "config" / "latihan.json").read_text())
    return tolak.Door(config, tmp_path / "state", api=account, clock=lambda: NOW)


@pytest.fixture
def payload(tmp_path):
    path = tmp_path / "kerja.py"
    path.write_text("print('ok')\n")
    return path


def push(door, payload, hours=0.3, name=NAME, live=True):
    return door.push(name, payload, hours, [], live)


def test_push_is_private_and_reserved(door, account, payload):
    push(door, payload)
    body = account.pushed[0]
    assert body["isPrivate"] is True and body["enableGpu"] is True and body["sessionTimeoutSeconds"] == 1080
    assert door.ledger.hours() == pytest.approx(0.3)


def test_dry_run_sends_and_books_nothing(door, account, payload):
    assert push(door, payload, live=False)["dry"]
    assert not account.pushed and door.ledger.hours() == 0


def test_ninth_hour_is_refused(door, account, payload):
    door.ledger.add(event="reserve", run="a@1", kernel="someone/a", hours=8.0)
    with pytest.raises(tolak.Refused, match="limit"):
        push(door, payload, hours=1.0)
    assert not account.pushed


def test_exactly_eight_hours_is_allowed_and_no_more(door, account, payload):
    door.ledger.add(event="done", run="a@1", kernel="someone/a", hours=7.7)
    push(door, payload, hours=0.3)
    account.kernels[f"someone/{NAME}"]["status"] = "COMPLETE"
    with pytest.raises(tolak.Refused, match="limit"):
        push(door, payload, hours=0.01)


def test_config_cannot_raise_the_limit(door, account, tmp_path):
    config = json.loads(json.dumps(door.config))
    config["training"]["gpu_hours_total_max"] = 30
    assert tolak.Door(config, tmp_path, api=account).max_hours == 8


@pytest.mark.parametrize("status", ["RUNNING", "", "CANCEL_REQUESTED", "SOMETHING_NEW", "unreadable"])
def test_refused_while_another_gpu_kernel_runs(door, account, payload, status):
    account.kernels["someone/other-entry"]["status"] = status
    with pytest.raises(tolak.Refused, match="someone/other-entry"):
        push(door, payload)
    assert not account.pushed and door.ledger.hours() == 0


def test_a_cpu_kernel_does_not_block(door, account, payload):
    account.kernels["someone/other-entry"].update(status="RUNNING", gpu=False)
    push(door, payload)
    assert account.pushed


def test_weekly_quota_must_cover_the_request(door, account, payload):
    account.quota["timeUsed"] = "107500s"
    with pytest.raises(tolak.Refused, match="quota"):
        push(door, payload)


@pytest.mark.parametrize("name", ["tinta-14", "gantang-latih-", "gantang-latih-A", "x-gantang-latih-a"])
def test_only_our_kernel_names(door, payload, name):
    with pytest.raises(tolak.Refused, match="name"):
        push(door, payload, name=name)


def test_unclear_failure_keeps_the_reservation_and_a_rejection_frees_it(door, account, payload):
    account.push_error = tolak.ApiError("SaveKernel", 502, "bad gateway")
    with pytest.raises(tolak.ApiError):
        push(door, payload)
    assert door.ledger.hours() == pytest.approx(0.3)
    account.push_error = tolak.ApiError("SaveKernel", 400, "bad request")
    with pytest.raises(tolak.ApiError):
        push(door, payload, name=NAME + "-dua")
    assert door.ledger.hours() == pytest.approx(0.3)


def test_public_kernel_after_push_is_an_error(door, account, payload):
    account.private = False
    with pytest.raises(RuntimeError, match="not private"):
        push(door, payload)


def finished(account, files, log):
    account.kernels[f"someone/{NAME}"]["status"] = "COMPLETE"
    account.output = {"files": files, "log": log}


def test_collect_books_measured_hours_once(door, account, payload, tmp_path):
    push(door, payload)
    assert door.collect(NAME, tmp_path / "out", None)["status"] == "RUNNING"
    finished(account, [{"fileName": "keluar/a.json", "url": "u"}], json.dumps([{"time": 1.0, "data": "x"}, {"time": 720.0, "data": "y"}]))
    for _ in range(2):
        assert door.collect(NAME, tmp_path / "out", lambda url: b"{}")["hours"] == 0.2
    assert door.ledger.hours() == pytest.approx(0.2)
    assert (tmp_path / "out" / "keluar" / "a.json").read_bytes() == b"{}"


def test_unreadable_log_keeps_the_reservation(door, account, payload, tmp_path):
    push(door, payload)
    finished(account, [], "")
    door.collect(NAME, tmp_path / "out", None)
    assert door.ledger.hours() == pytest.approx(0.3)


def test_output_cannot_leave_the_folder(door, account, payload, tmp_path):
    push(door, payload)
    finished(account, [{"fileName": "../../x", "url": "u"}], "[]")
    with pytest.raises(RuntimeError, match="leaves"):
        door.collect(NAME, tmp_path / "out", lambda url: b"")


def test_source_carries_the_payload_and_compiles(door, payload):
    text = door.source(payload, 0.3, ["--x"])
    scope = {"__name__": "kernel"}
    exec(compile(text, "kernel.py", "exec"), scope)
    assert scope["PARAMS"]["args"] == ["--x"] and scope["PARAMS"]["kit_commit"] == door.config["kit"]["commit"]
    assert tolak.base64.b64decode(scope["PARAMS"]["payload"]) == payload.read_bytes()


def test_an_earlier_kernel_of_ours_can_be_read(door, account, payload):
    door.push(NAME + "-dua", payload, 0.3, [], True, earlier=NAME)
    assert account.pushed[0]["kernelDataSources"] == [f"someone/{NAME}"] and "'earlier': 'gantang-latih-uji'" in account.pushed[0]["text"]
    account.kernels[f"someone/{NAME}-dua"]["status"] = "COMPLETE"
    push(door, payload)
    assert account.pushed[1]["kernelDataSources"] == []


@pytest.mark.parametrize("earlier", ["other-entry", NAME])
def test_only_another_kernel_of_ours_is_read(door, account, payload, earlier):
    with pytest.raises(tolak.Refused):
        door.push(NAME, payload, 0.3, [], True, earlier=earlier)
    assert not account.pushed


def test_every_page_of_the_output_is_collected(door, account, payload, tmp_path):
    push(door, payload)
    finished(account, [], "[]")
    pages = {None: {"files": [{"fileName": "a", "url": "u"}], "log": "[]", "nextPageToken": "2"}, "2": {"files": [{"fileName": "b", "url": "u"}]}}
    door.api = lambda method, body: pages[body.get("pageToken")] if method == "ListKernelSessionOutput" else account(method, body)
    assert door.collect(NAME, tmp_path / "out", lambda url: b"x")["files"] == ["a", "b"]


def test_the_kernel_finds_the_earlier_output(tmp_path):
    scope = {"__name__": "kernel"}
    exec(compile((ROOT / "kaggle" / "kernel.py").read_text(), "kernel.py", "exec"), scope)
    with pytest.raises(RuntimeError):
        scope["earlier"](tmp_path)
    (tmp_path / "x" / "keluar").mkdir(parents=True)
    (tmp_path / "x" / "keluar" / "kernel.json").write_text("{}")
    assert scope["earlier"](tmp_path) == str(tmp_path / "x" / "keluar")


def test_words_after_two_dashes_go_to_the_payload(monkeypatch, payload, capsys):
    monkeypatch.setattr(tolak.Door, "push", lambda self, *a: {"got": [str(x) for x in a]})
    assert tolak.main(["hantar", NAME, str(payload), "--jam", "0.2", "--dari", "gantang-latih-a", "--hidup", "--", "run", "x", "--steps", "3"]) == 0
    assert json.loads(capsys.readouterr().out)["got"] == [NAME, str(payload), "0.2", "['run', 'x', '--steps', '3']", "True", "gantang-latih-a"]
