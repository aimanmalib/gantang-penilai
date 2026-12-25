"""Turns a trained adapter into the package that can be registered, and writes its record.

  python -m penilai.eksport <slug> --run <session output> --version <n> --kit <checkout> --checker <semak> --out <folder> [--active <scores.json>]

Needs the kit with its foundation and `adapterexec`, and our `semak` (ukur/eksport.sh runs it on the lab server). In order:
  1. the kit's exporter writes the package from the last checkpoint, and the training record goes into its header;
  2. `semak` checks it as the kit's `adapterbuild lora --score` does, with the node's own parser, and scores it twice;
  3. `adapterexec`, the engine the node runs, scores a sample of the held-out texts, which must agree with the scores of the gate;
  4. the local gate decides, and <out>/<slug>-v<n>.json records everything. Nothing is registered here.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import pathlib
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.request

from penilai import latih, model, nilai, pasangan, tetapan

CLASS = "judgment"
ORIGIN = "pairs computed by code; no language model, no row of an evaluation pool"
EASIER = "The held-out pairs come from our own generators and are easier than the hidden pairs of the node."
ENGINE = "127.0.0.1:18080"


class ExportError(RuntimeError):
    """The package must not be used."""


def read_package(raw: bytes) -> tuple[dict, bytes]:
    size = struct.unpack("<Q", raw[:8])[0]
    return json.loads(raw[8:8 + size]), raw[8 + size:]


def check_header(raw: bytes, family: str) -> None:
    meta = read_package(raw)[0]["__metadata__"]
    if meta.get("class") != CLASS:
        raise ExportError(f"class {meta.get('class')}: only {CLASS} adapters are made here")
    if meta.get("intent") != family:
        raise ExportError(f"the package names {meta.get('intent')}, not {family}")


def with_record(raw: bytes, record: dict, version: int) -> bytes:
    """The package with the training record, the origin of the data and our version in its header, laid out as the kit does: sorted, padded to 8 bytes.
    With the version in it, the same weights under a new version have a new hash."""
    header, data = read_package(raw)
    meta = header.pop("__metadata__") | {"training": json.dumps(record, separators=(",", ":")), "x-data": ORIGIN, "x-version": str(version)}
    text = json.dumps({"__metadata__": dict(sorted(meta.items()))} | header, separators=(",", ":")).encode()
    text += b" " * (-(8 + len(text)) % 8)
    return struct.pack("<Q", len(text)) + text + data


def training_record(family: str, run: dict, sheet: dict) -> dict:
    """The self-reported record in the kit's format; accuracy and rank correlation are measured on the held-out pairs."""
    child = {"intent": family, "dataset_version": run["identity"]["pairs_sha256"][:16], "pairs": run["identity"]["pairs"],
             "accuracy": round(nilai.accuracy(sheet), 4), "spearman": nilai.rank_correlation(sheet["scores"]), "held_out": True}
    return {"family": family, "children": [child], "trainer": "gantang-penilai", "backbone": "minicheck-deberta-v3-large"}


def package(slug: str, family: str, run_folder: pathlib.Path, kit: pathlib.Path, target: pathlib.Path, record: dict, version: int = 1) -> None:
    last = latih.checkpoint(run_folder / slug)
    if last is None:
        raise ExportError(f"{slug}: no checkpoint in {run_folder}")
    draft = target.with_suffix(".draft")
    limit = tetapan.load()["training"]["max_tokens"]
    subprocess.run([sys.executable, "tools/minicheck/export_adapter.py", "--peft", str((last / "adapter").resolve()), "--manifest", "foundation/foundation.json",
                    "--class", CLASS, "--intent", family, "--max-tokens", str(limit), "--out", str(draft.resolve())], cwd=kit, check=True)
    raw = draft.read_bytes()
    draft.unlink()
    check_header(raw, family)
    target.write_bytes(with_record(raw, record, version))


def check_built(built: dict, raw: bytes, family: str) -> dict:
    """What `semak` printed must be about this package. Returns the part for the record."""
    if built["class"] != CLASS or built["intent"] != family:
        raise ExportError(f"the check reports {built['intent']}, class {built['class']}")
    if built["sha256"] != hashlib.sha256(raw).hexdigest():
        raise ExportError("the check read other bytes")
    if not built.get("score_hex"):
        raise ExportError("the check did not score the package")
    return {"sha256": built["sha256"], "keccak256": built["keccak256"], "bytes": built["bytes"]}


def build(package_path: pathlib.Path, family: str, record: dict, checker: pathlib.Path, kit: pathlib.Path, out: pathlib.Path, config: dict) -> dict:
    given = out / f"{package_path.stem}.training.json"
    given.write_text(json.dumps(record))
    done = subprocess.run(
        [str(checker), "-classes", str(tetapan.ROOT / "rekod/kelas.json"), "-intent", family, "-package", str(package_path), "-training", str(given),
         "-foundation", str(kit / "foundation/foundation.json"), "-engine", str(kit / "foundation/foundation_engine.wasm"),
         "-engine-hash", config["kit"]["engine_sha256"], "-out", str(out / "manifest")], capture_output=True, text=True)
    given.unlink()
    if done.returncode:
        raise ExportError(done.stderr.strip()[-600:])
    return json.loads(done.stdout.strip().splitlines()[-1])


@contextlib.contextmanager
def engine(package_path: pathlib.Path, kit: pathlib.Path, config: dict, log: pathlib.Path):
    """The kit's own scoring server with this package, until the block ends."""
    model_file, wasm = kit / "foundation/foundation.json", kit / "foundation/foundation_engine.wasm"
    env = dict(os.environ, FOUNDATION_MODEL_PATH=str(model_file), FOUNDATION_MODEL_HASH=config["kit"]["foundation_sha256"], FOUNDATION_MODEL_VERSION="kit",
               FOUNDATION_ENGINE_WASM_PATH=str(wasm), FOUNDATION_ENGINE_WASM_HASH=config["kit"]["engine_sha256"])
    with log.open("w") as f, subprocess.Popen([str(kit / "adapterexec"), "--package", str(package_path), "--listen", ENGINE], env=env, stdout=f, stderr=f) as server:
        try:
            while True:
                if server.poll() is not None:
                    raise ExportError(f"adapterexec stopped: {log.read_text()[-600:]}")
                try:
                    urllib.request.urlopen(f"http://{ENGINE}/", timeout=5)
                except urllib.error.HTTPError:
                    break  # it answers, a GET is only not allowed
                except OSError:
                    time.sleep(0.5)
            yield f"http://{ENGINE}/"
        finally:
            server.terminate()


def ask(url: str, ids: list[list[int]]) -> list[int]:
    """Score bits of every text. One error is an error of the package: the node would count it too."""
    body = json.dumps({"batch": [{"tokens": t} for t in ids]}).encode()
    with urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": "application/json"}), timeout=1800) as reply:
        results = json.load(reply)["results"]
    if wrong := [r for r in results if "score" not in r]:
        raise ExportError(f"the engine refused {len(wrong)} texts: {wrong[0]}")
    return [r["score"] for r in results]


def adapter_record(slug: str, version: int, built: dict, sheets: dict, run: dict, shared: dict, checked: dict, config: dict) -> dict:
    """rekod/adapter/<slug>-v<n>.json. `sheets`: scores, base and, when an adapter is active on the family, active."""
    result, active = nilai.gate(sheets["scores"], sheets["base"], config, sheets.get("active")), sheets.get("active")
    verdict = result["verdict"] if checked["same"] else "fail: the engine does not repeat the scores"
    made_from = {"steps": run["step"], "steps_planned": run["steps"], "finished": run["finished"], "seconds": run["seconds"], "device": run["device"],
                 "data": ORIGIN, "shared_start": {"steps": shared["step"], "pairs": shared["identity"]["pairs"], "pairs_sha256": shared["identity"]["pairs_sha256"]}}
    return {
        "family": tetapan.family_name(config, slug), "version": version, "url": f"{config['registration']['public_url']}/adapter/{slug}-v{version}.safetensors",
        **built, "opponent": active["judge"] if active else nilai.FOUNDATION, "gate": result["gate"], "verdict": verdict, "note": EASIER,
        "engine_check": checked, "training": made_from | {k: v for k, v in run["identity"].items() if k not in ("slug", "steps")}, "registration_id": None, "decision": None}


def export(slug: str, run_folder: pathlib.Path, version: int, kit: pathlib.Path, checker: pathlib.Path, out: pathlib.Path,
           active: pathlib.Path | None) -> dict:
    config, name = tetapan.load(), f"{slug}-v{version}"
    family, target = tetapan.family_name(config, slug), out / f"{name}.safetensors"
    if (out / f"{name}.json").exists() or (tetapan.ROOT / "rekod/adapter" / f"{name}.json").exists():
        raise ExportError(f"{name} exists already; a new package is a new version")
    target.unlink(missing_ok=True)  # a package without a record is what an interrupted export leaves behind
    out.mkdir(parents=True, exist_ok=True)

    def read(path: pathlib.Path) -> dict:
        return json.loads(path.read_text())

    run, shared = read(run_folder / slug / "run.json"), read(run_folder / tetapan.SHARED / "run.json")
    sheets = {"scores": read(run_folder / slug / "scores.json"), "base": read(run_folder / slug / "base.json")} | ({"active": read(active)} if active else {})
    if sheets["scores"]["judge"] != f"{slug}@{run['step']}":
        raise ExportError(f"the scores are about {sheets['scores']['judge']}, the run stands at step {run['step']}")
    _, rows, _ = pasangan.build(pasangan.load(slug, config), config)
    if nilai.digest(rows) != sheets["scores"]["pairs_sha256"]:
        raise ExportError("the scores are about other pairs than this code builds")
    nilai.gate(sheets["scores"], sheets["base"], config, sheets.get("active"))  # sheets that cannot be compared stop here, before the slow part
    record = training_record(family, run, sheets["scores"])
    package(slug, family, run_folder, kit, target, record, version)
    built = check_built(build(target, family, record, checker, kit, out, config), target.read_bytes(), family)

    trainer = model.load_kit(kit)
    tok, chosen = trainer.load_foundation_tokenizer(kit / "foundation/training-base"), nilai.sample(len(rows), config)
    some = [t for pair in model.as_pairs(trainer, [rows[i] for i in chosen]) for t in model.texts(trainer, pair)]
    with engine(target, kit, config, out / f"{name}.engine.log") as url:
        bits = ask(url, model.tokens(tok, some, config["training"]["max_tokens"]))
    checked = nilai.compare_engine([sheets["scores"]["scores"][i] for i in chosen], bits, config)
    result = adapter_record(slug, version, built, sheets, run, shared, checked, config)
    nilai.write_json(out / f"{name}.json", result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug")
    parser.add_argument("--run", type=pathlib.Path, required=True)
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--kit", type=pathlib.Path, required=True)
    parser.add_argument("--checker", type=pathlib.Path, required=True, help="the program built from pelayan/semak")
    parser.add_argument("--out", type=pathlib.Path, required=True)
    parser.add_argument("--active", type=pathlib.Path, help="scores of the adapter that is active on the family now (penilai.nilai score)")
    args = parser.parse_args(argv)
    try:
        result = export(args.slug, args.run, args.version, args.kit.resolve(), args.checker.resolve(), args.out.resolve(), args.active)
    except (ExportError, ValueError, subprocess.CalledProcessError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    print(json.dumps({k: result[k] for k in ("family", "version", "keccak256", "opponent", "gate", "verdict", "engine_check")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
