"""Scores held-out pairs and turns the scores into the local gate.

  python -m penilai.nilai score <judge> <slug>... --kit <checkout> --base <weights> --out <folder> --as <name>

`judge` is `foundation`, an adapter folder or a lora-v2 package (such as the adapter that is active on the family now). Writes
<folder>/<slug>/<name>.json: every score, and a digest of the pairs, so scores of different pairs are never compared.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import random
import struct

from penilai import banding, model, pasangan, tetapan

FOUNDATION = "foundation"
PAIRS_NOTE = ("The held-out pairs come from our own generators. Over the node's rounds with our adapters, they were easier for ours than the hidden pairs, "
              "and harder for the foundation.")


def digest(rows: list) -> str:
    return hashlib.sha256("".join(pasangan.as_json(r) + "\n" for r in rows).encode()).hexdigest()


def write_json(path: pathlib.Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(path.name + ".tmp")
    draft.write_text(json.dumps(value, indent=1) + "\n")
    draft.replace(path)


def sheet(judge: str, rows: list, scores: list) -> dict:
    if len(rows) != len(scores):
        raise ValueError(f"{len(scores)} scores for {len(rows)} pairs")
    return {"judge": judge, "pairs_sha256": digest(rows), "scores": [list(s) for s in scores]}


def won(sheet: dict) -> list[bool]:
    return banding.wins([tuple(p) for p in sheet["scores"]])


def accuracy(sheet: dict) -> float:
    return sum(won(sheet)) / len(sheet["scores"])


def gate(candidate: dict, base: dict, config: dict, active: dict | None = None) -> dict:
    """`banding.judge` on score sheets of the same pairs."""
    sheets = [s for s in (candidate, base, active) if s is not None]
    if len({s["pairs_sha256"] for s in sheets}) != 1:
        raise ValueError("the sheets are about different pairs")
    if base["judge"] != FOUNDATION:
        raise ValueError(f"the base sheet is about {base['judge']}, not the foundation")
    return banding.judge(won(candidate), won(base), config, None if active is None else won(active))


def rank_correlation(scores: list) -> float:
    """Spearman's rho between a score and whether the answer is the better one. Equal scores share their mean rank."""
    values = [(s, label) for better, worse in scores for s, label in ((better, 1), (worse, 0))]
    ordered, ranks, at = sorted(v for v, _ in values), {}, 0
    while at < len(ordered):
        end = at
        while end < len(ordered) and ordered[end] == ordered[at]:
            end += 1
        ranks[ordered[at]] = (at + end - 1) / 2
        at = end
    x, y = [ranks[v] for v, _ in values], [label for _, label in values]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    spread = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return round(sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / spread, 4) if spread else 0.0


def sample(count: int, config: dict) -> list[int]:
    """Pairs whose texts the real engine scores again: at least `engine_texts` texts, two for each pair."""
    rule = config["gate"]
    return sorted(random.Random(rule["seed"]).sample(range(count), math.ceil(rule["engine_texts"] / 2)))


def from_bits(bits: int) -> float:
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def compare_engine(ours: list, engine_bits: list[int], config: dict) -> dict:
    """Our scores of the sampled pairs against the engine's. A text that differs too much means that the package is not the model that was judged."""
    engine = [from_bits(b) for b in engine_bits]
    flat = [s for pair in ours for s in pair]
    if len(engine) != len(flat) or len(flat) < config["gate"]["engine_texts"]:
        raise ValueError(f"{len(engine)} engine scores for {len(flat)} texts, at least {config['gate']['engine_texts']} are needed")
    apart = max(abs(a - b) for a, b in zip(flat, engine, strict=True))
    theirs = list(zip(engine[::2], engine[1::2], strict=True))
    changed = sum(a != b for a, b in zip(banding.wins([tuple(p) for p in ours]), banding.wins(theirs), strict=True))
    return {"texts": len(flat), "largest_difference": round(apart, 6), "changed_wins": changed, "same": apart <= config["gate"]["engine_tolerance"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    one = parser.add_subparsers(dest="command", required=True).add_parser("score")
    one.add_argument("judge")
    one.add_argument("slugs", nargs="+")
    for name in ("kit", "base", "out"):
        one.add_argument(f"--{name}", type=pathlib.Path, required=True)
    one.add_argument("--as", dest="name", required=True)
    args = parser.parse_args(argv)
    config, kit = tetapan.load(), model.load_kit(args.kit)
    net, tok = model.open_model(kit, args.base, config["training"])
    if args.judge != FOUNDATION:
        model.put_adapter(net, args.judge)
    for slug in args.slugs:
        _, rows, _ = pasangan.build(pasangan.load(slug, config), config)
        found = sheet(args.judge if args.judge == FOUNDATION else pathlib.Path(args.judge).name, rows,
                      model.score(kit, net, tok, model.as_pairs(kit, rows), config["training"]))
        write_json(args.out / slug / f"{args.name}.json", found)
        print(slug, args.name, sum(won(found)), "of", len(rows), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
