"""rekod/inventori.json: one unit for each registration, made from rekod/adapter/ and rekod/bebas.json, for whoever writes the entries of the hackathon.

`keadaan` is the word of the node (`active`, `pending`, `superseded`, `rejected`, `deregistered`). `active` and `superseded` adapters won their family;
only an `active` one still holds it. An adapter that lost stays in the list. The texts are in config/inventori.json. `python -m penilai.pantau catat` writes the file.
"""
from __future__ import annotations

import json
import pathlib
from collections import Counter

from penilai import bebas, nilai, tetapan

TEXTS = tetapan.ROOT / "config" / "inventori.json"


def unit(record: dict, slug: str, texts: dict, public_url: str, second: dict) -> dict:
    gate, said = record["gate"], record["decision"] or {}
    baseline = [texts["baseline"].format(pairs=gate["pairs"], base=f"{gate['base_accuracy']:.1%}", accuracy=f"{gate['accuracy']:.1%}")]
    if record["opponent"] != nilai.FOUNDATION:
        baseline.append(texts["rival"].format(opponent=record["opponent"].removesuffix(".safetensors").replace("-", " ")))
    measured = {"independent_pairs": second["pairs"], "independent_pct": f"{second['ours']['right'] / second['pairs']:.1%}",
                "independent_opponent_pct": f"{second['theirs']['right'] / second['pairs']:.1%}"}
    baseline.append(texts["second"].format(**measured, turned=bebas.persuaded(second, "ours"), opponent_turned=bebas.persuaded(second, "theirs"), tries=second["tries"]))
    if said.get("outcome") and said.get("reason"):
        baseline.append(texts["node_said"].format(reason=said["reason"]))
    if said.get("status") == "superseded":
        baseline.append(texts["replaced"])
    return {"id": str(record["registration_id"]), "nama": texts["name"].format(slug=slug, version=record["version"]), "intent": [record["family"]],
            "keadaan": said.get("status") or "pending", "why_distinct": texts["different"][slug], "access_url": f"{public_url}/skor/{slug}",
            "versi": str(record["version"]), "baseline": " ".join(baseline), "package_url": record["url"], "keccak256": record["keccak256"]} | measured


def build(records: list[dict], config: dict, texts: dict, second: dict[str, dict]) -> list[dict]:
    """Registered adapters only, in the order of their registration ids."""
    slugs = {f["name"]: f["slug"] for f in config["families"]}
    return [unit(r, slugs[r["family"]], texts, config["registration"]["public_url"], second[slugs[r["family"]]])
            for r in sorted((r for r in records if r["registration_id"]), key=lambda r: r["registration_id"])]


def write(source: pathlib.Path, target: pathlib.Path) -> str:
    """Writes the file and returns how many units are in which state."""
    units = build([json.loads(p.read_text()) for p in source.glob("*.json")], tetapan.load(), json.loads(TEXTS.read_text()), bebas.load())
    nilai.write_json(target, {"units": units})
    return ", ".join(f"{n} {state}" for state, n in Counter(u["keadaan"] for u in units).most_common())
