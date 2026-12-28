"""The package and its record, with stand-ins for the kit's programs (the real ones run through ukur/eksport.sh)."""
import hashlib
import http.server
import json
import pathlib
import stat
import struct
import sys
import threading

import pytest

from penilai import eksport, latih, model, nilai, pasangan, tetapan

CONFIG = tetapan.load()
SLUG, FAMILY = "hotel-availability", "HOTEL_AVAILABILITY"
IDENTITY = {"slug": SLUG, "steps": 300, "pairs": 3000, "pairs_sha256": "ab" * 32, "kit": "702b82c", "seed": 42}
EXPORTER = '''
import json, pathlib, struct, sys
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
data = pathlib.Path(a["--peft"], "adapter_model.safetensors").read_bytes()
header = {"__metadata__": {"abi": "lora-v2", "class": (pathlib.Path.cwd() / "class").read_text(), "intent": a["--intent"]},
          "head.bias": {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}}
text = json.dumps(header).encode()
pathlib.Path(a["--out"]).write_bytes(struct.pack("<Q", len(text)) + text + data)
'''
BUILDER = '''#!{python}
import hashlib, json, pathlib, sys
a = sys.argv
get = lambda name: a[a.index(name) + 1]
raw = pathlib.Path(get("-package")).read_bytes()
size = int.from_bytes(raw[:8], "little")
assert json.loads(json.loads(raw[8:8 + size])["__metadata__"]["training"]) == json.loads(pathlib.Path(get("-training")).read_text())
print(json.dumps({{"intent": get("-intent"), "class": "judgment", "sha256": hashlib.sha256(raw).hexdigest(), "keccak256": "0x12", "bytes": len(raw),
                  "score_hex": "3f800000" if "-engine" in a else ""}}))
'''


@pytest.fixture
def kit(tmp_path):
    folder = tmp_path / "kit"
    (folder / "tools/minicheck").mkdir(parents=True)
    (folder / "tools/minicheck/export_adapter.py").write_text(EXPORTER)
    (folder / "class").write_text("judgment")
    (folder / "semak").write_text(BUILDER.format(python=sys.executable))
    (folder / "semak").chmod(stat.S_IRWXU)
    return folder


@pytest.fixture(scope="module")
def held_out():
    return pasangan.build(pasangan.load(SLUG, CONFIG), CONFIG | {"data": CONFIG["data"] | {"pairs_min": 12}})[1]


class Engine(http.server.BaseHTTPRequestHandler):
    shift = 0.0

    def do_POST(self):
        batch = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["batch"]
        body = json.dumps({"results": [{"score": struct.unpack("<I", struct.pack("<f", item["tokens"][0] + self.shift))[0]} for item in batch]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def setup(tmp_path, kit, held_out, monkeypatch):
    """A finished family run whose better answers score 3 and worse ones 1; the engine repeats it, since a text's only token is its score."""
    run = tmp_path / "run"
    for slug, steps in (("umum", 1500), (SLUG, 300)):
        folder = run / slug / f"step-{steps:06d}" / "adapter"
        folder.mkdir(parents=True)
        (folder / "adapter_model.safetensors").write_bytes(struct.pack("<2f", 0.5, 0.25))
        nilai.write_json(run / slug / "run.json", {"step": steps, "steps": steps, "finished": True, "seconds": 9.5, "device": "gpu", "identity": IDENTITY | {"slug": slug}})
    nilai.write_json(run / SLUG / "scores.json", nilai.sheet(f"{SLUG}@300", held_out, [(3.0, 1.0)] * 300))
    nilai.write_json(run / SLUG / "base.json", nilai.sheet("foundation", held_out, [(1.0, 0.0)] * 200 + [(0.0, 1.0)] * 100))
    server = http.server.HTTPServer(("127.0.0.1", 0), Engine)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    class Trainer:
        load_foundation_tokenizer = staticmethod(lambda folder: None)

    class Running:
        def __init__(self, *a):
            pass

        def __enter__(self):
            return f"http://127.0.0.1:{server.server_port}/"

        def __exit__(self, *a):
            pass

    monkeypatch.setattr(eksport, "engine", Running)
    monkeypatch.setattr(pasangan, "build", lambda gen, config: ([], held_out, {}))
    monkeypatch.setattr(model, "load_kit", lambda folder: Trainer)
    monkeypatch.setattr(model, "as_pairs", lambda trainer, rows: rows)
    monkeypatch.setattr(model, "texts", lambda trainer, row: ("better", "worse"))
    monkeypatch.setattr(model, "tokens", lambda tok, some, longest: [[3 if t == "better" else 1] for t in some])
    yield run, kit, tmp_path / "out"
    server.shutdown()


def test_a_passing_adapter_gets_a_package_and_a_complete_record(setup):
    run, kit, out = setup
    record = eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)
    assert record == json.loads((out / f"{SLUG}-v1.json").read_text())
    assert (record["family"], record["version"], record["opponent"], record["verdict"]) == (FAMILY, 1, "foundation", "pass")
    assert record["url"].endswith(f"/adapter/{SLUG}-v1.safetensors") and record["keccak256"] == "0x12" and record["registration_id"] is None
    assert record["gate"]["pairs"] == 300 and record["gate"]["probability"] >= 0.7 and record["engine_check"]["texts"] == 30
    assert record["training"]["shared_start"]["steps"] == 1500 and record["note"] == nilai.PAIRS_NOTE
    raw = (out / f"{SLUG}-v1.safetensors").read_bytes()
    assert record["sha256"] == hashlib.sha256(raw).hexdigest()
    header, data = eksport.read_package(raw)
    child = json.loads(header["__metadata__"]["training"])["children"][0]
    assert (child["intent"], child["pairs"], child["accuracy"], child["spearman"], child["held_out"]) == (FAMILY, 3000, 1.0, 1.0, True)
    assert "computed by code" in header["__metadata__"]["x-data"] and data == struct.pack("<2f", 0.5, 0.25)
    with pytest.raises(eksport.ExportError, match="new version"):
        eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)


def test_a_package_left_by_an_interrupted_export_is_made_again(setup):
    run, kit, out = setup
    out.mkdir()
    (out / f"{SLUG}-v1.safetensors").write_bytes(b"half")
    assert eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)["verdict"] == "pass"


def test_a_new_version_of_the_same_weights_has_another_hash(setup):
    run, kit, out = setup
    first, second = (eksport.export(SLUG, run, n, kit, kit / "semak", out, None) for n in (1, 2))
    assert first["sha256"] != second["sha256"] and first["gate"] == second["gate"]


def test_another_class_is_refused(setup):
    run, kit, out = setup
    (kit / "class").write_text("hybrid")
    with pytest.raises(eksport.ExportError, match="class hybrid"):
        eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)
    assert not list(out.glob("*.safetensors")) and not list(out.glob("*.json"))


@pytest.mark.parametrize("change, message", [({"class": "hybrid"}, "class hybrid"), ({"intent": "OTHER"}, "OTHER"), ({"sha256": "00"}, "other bytes"),
                                             ({"score_hex": ""}, "did not score")])
def test_the_builders_answer_is_checked(change, message):
    built = {"class": "judgment", "intent": FAMILY, "sha256": hashlib.sha256(b"x").hexdigest(), "score_hex": "3f", "keccak256": "0x", "bytes": 1}
    assert eksport.check_built(built, b"x", FAMILY)["bytes"] == 1
    with pytest.raises(eksport.ExportError, match=message):
        eksport.check_built(built | change, b"x", FAMILY)


def test_the_last_checkpoint_of_a_run_that_ran_out_of_time_is_exported(setup):
    run, kit, out = setup
    (run / SLUG / "step-000300").rename(run / SLUG / "step-000140")
    path = run / SLUG / "run.json"
    nilai.write_json(path, json.loads(path.read_text()) | {"step": 140, "finished": False})
    with pytest.raises(eksport.ExportError, match="step 140"):  # scores of another step do not count
        eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)
    sheet = json.loads((run / SLUG / "scores.json").read_text())
    nilai.write_json(run / SLUG / "scores.json", sheet | {"judge": f"{SLUG}@140"})
    record = eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)
    assert record["verdict"] == "pass" and record["training"]["finished"] is False and record["training"]["steps"] == 140


def test_an_engine_that_disagrees_fails_the_adapter(setup, monkeypatch):
    run, kit, out = setup
    monkeypatch.setattr(Engine, "shift", 0.05)
    record = eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)
    assert record["verdict"].startswith("fail: the engine") and record["gate"]["probability"] >= 0.7


def test_an_active_adapter_is_the_opponent(setup, held_out, tmp_path):
    run, kit, out = setup
    nilai.write_json(tmp_path / "active.json", nilai.sheet("0xabc.safetensors", held_out, [(1.0, 0.0)] * 299 + [(0.0, 1.0)]))
    record = eksport.export(SLUG, run, 1, kit, kit / "semak", out, tmp_path / "active.json")
    assert record["opponent"] == "0xabc.safetensors" and record["verdict"].startswith("fail: too unlikely")


def test_scores_of_other_pairs_stop_the_export(setup, held_out):
    run, kit, out = setup
    nilai.write_json(run / SLUG / "scores.json", nilai.sheet(f"{SLUG}@300", held_out[::-1], [(3.0, 1.0)] * 300))
    with pytest.raises(eksport.ExportError, match="other pairs"):
        eksport.export(SLUG, run, 1, kit, kit / "semak", out, None)


def test_the_header_is_laid_out_like_the_kits():
    text = b'{"__metadata__":{"intent":"X","abi":"lora-v2"},"a":{"dtype":"F32","shape":[1],"data_offsets":[0,4]}}'
    raw = eksport.with_record(struct.pack("<Q", len(text)) + text + b"\1\2\3\4", {"family": "X"}, 2)
    size = struct.unpack("<Q", raw[:8])[0]
    header = json.loads(raw[8:8 + size])
    assert (8 + size) % 8 == 0 and raw[8 + size:] == b"\1\2\3\4" and list(header["__metadata__"]) == ["abi", "intent", "training", "x-data", "x-version"]


def test_one_refused_text_is_an_error(monkeypatch):
    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def read(self, *a):
            return json.dumps({"results": [{"score": 1}, {"error": "too long"}]}).encode()

    monkeypatch.setattr(eksport.urllib.request, "urlopen", lambda *a, **k: Reply())
    with pytest.raises(eksport.ExportError, match="1 texts"):
        eksport.ask("http://x/", [[1], [2]])


def test_the_node_judges_every_family_of_set_a_by_our_class():
    recorded = json.loads((tetapan.ROOT / "rekod" / "kelas.json").read_text())["classes"]
    assert recorded == {f["name"]: eksport.CLASS for f in CONFIG["families"]}
    for path in (pathlib.Path(__file__).parent / "fikstur" / "intent").glob("*.json"):
        assert json.loads(path.read_text())["class"] == eksport.CLASS == json.loads((tetapan.ROOT / "config/pelayan.json").read_text())["class"]


def test_nothing_to_export(tmp_path, kit):
    (tmp_path / SLUG).mkdir()
    with pytest.raises(eksport.ExportError, match="no checkpoint"):
        eksport.package(SLUG, FAMILY, tmp_path, kit, tmp_path / "x.safetensors", {})
    assert latih.checkpoint(tmp_path / SLUG) is None
