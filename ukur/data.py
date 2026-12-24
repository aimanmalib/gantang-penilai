"""Builds the full set of every generator, runs the kit's data check on it and measures text lengths. Runs on the lab server, see ukur/data.sh.

  python ukur/data.py measure <slug> --kit <checkout> --out <folder>   one generator: writes <folder>/<slug>.json, exit code 1 when a check fails
  python ukur/data.py record <folder>                                  puts the results of a folder into rekod/data.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from penilai import pasangan, tetapan  # noqa: E402

RECORD = ROOT / "rekod" / "data.json"


def digest(slug: str) -> str:
    """Changes when anything that shapes the texts of a generator changes, so an old measurement is noticed."""
    module = slug.replace("-", "_")
    files = [f"penjana/{module}.py", f"penjana/kedua/{module}.py", f"penjana/templat/{module}.yaml", "penilai/bentuk.py", "config/unit.json"]
    body = b"".join((ROOT / f).read_bytes() for f in files) + json.dumps(tetapan.load()["data"], sort_keys=True).encode()
    return hashlib.sha256(body).hexdigest()


def lengths(rows: list, kit: pathlib.Path, planned: int) -> dict:
    """Tokens of the whole text the judge sees, for both answers."""
    sys.path.insert(0, str(kit))
    from float_runtime import train_adapter

    tok = train_adapter.load_foundation_tokenizer(kit / "foundation" / "training-base")
    texts = [train_adapter.render_with_ref(r.prompt, r.truth.text, a.text) for r in rows for a in (r.chosen, r.rejected)]
    sizes = sorted(len(ids) for ids in tok(texts)["input_ids"])
    return {"median": sizes[len(sizes) // 2], "longest": sizes[-1], "within_planned": round(sum(s <= planned for s in sizes) / len(sizes), 4)}


def measure(slug: str, kit: pathlib.Path, out: pathlib.Path) -> int:
    config = tetapan.load()
    train, test, report = pasangan.build(pasangan.load(slug, config), config)
    data = out / f"{slug}.train.jsonl"
    data.write_text("".join(pasangan.as_json(r) + "\n" for r in train))
    # The shared start belongs to no family; the check reads the name only to tell a judgment intent.
    family = "UMUM" if slug == tetapan.SHARED else tetapan.family_name(config, slug)
    refused, output = pasangan.kit_findings(family, data, kit, sys.executable)
    shares = {name.strip(): float(value) for name, value in re.findall(r"^  (\w[\w =-]*?) +([\d.]+)%", output, re.M)}
    (out / f"{slug}.json").write_text(json.dumps({
        "digest": digest(slug), "train": report["train"], "test": report["test"], "tried": report["tried"], "dropped": report["dropped"], "findings": report["findings"],
        "errors": report["errors"], "kit_refused": refused, "kit_percent": shares,
        "tokens": lengths(train + test, kit, config["training"]["planning_tokens"])}, indent=1) + "\n")
    print(slug, report["train"], report["test"], report["dropped"], report["findings"], refused, shares, flush=True)
    return 1 if refused or report["findings"] else 0


def record(folder: pathlib.Path) -> None:
    known = json.loads(RECORD.read_text())["generators"] if RECORD.exists() else {}
    known |= {p.stem: json.loads(p.read_text()) for p in folder.glob("*.json")}
    note = "Every generator at full size: rows, the kit's own data check (percent) and tokens. Written by ukur/data.py; a test compares `digest` with the generator."
    RECORD.write_text(json.dumps({"note": note, "generators": dict(sorted(known.items()))}, indent=1) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("measure")
    one.add_argument("slug")
    one.add_argument("--kit", type=pathlib.Path, required=True)
    one.add_argument("--out", type=pathlib.Path, required=True)
    sub.add_parser("record").add_argument("folder", type=pathlib.Path)
    args = parser.parse_args()
    if args.command == "record":
        record(args.folder)
        return 0
    return measure(args.slug, args.kit, args.out)


if __name__ == "__main__":
    sys.exit(main())
