"""Asks the running scoring server which of two answers is better, with a held-out pair or with your own words.

  uv run --group live python skrip/tanya.py <slug> [--pair <n>]
  uv run --group live python skrip/tanya.py <slug> --question ... --reference ... --right ... --wrong ...
  uv run --group live python skrip/tanya.py <slug> [--pair <n>] --save <file>     only writes the request, for curl

The server reads tokens, as the node sends them, so the tokenizer of the foundation (8 MB) is fetched once from its official release and checked.
The adapter and the foundation alone (`foundation-only`) score the same two texts. Scores of a held-out pair are compared with rekod/skor/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import textwrap
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "skrip"), str(ROOT / "ukur")]
import skor_sama  # noqa: E402
import ulang  # noqa: E402

from penilai import nilai, tetapan  # noqa: E402

VOCABULARY_SHA256 = "8bfb874b90f3b3ea9481289bf351eef77462f0935f526ea107f53789708cc5d4"  # in SHA256SUMS of the pinned release
KEPT = ROOT / "data-besar" / "tokenizer.json"
SIDES = ("right", "wrong")


def tokenizer(config: dict):
    from tokenizers import Tokenizer

    if not KEPT.exists():
        kit = config["kit"]
        url = f"https://github.com/{kit['foundation_repo']}/releases/download/{kit['foundation_release']}/tokenizer.json"
        with urllib.request.urlopen(url, timeout=120) as reply:
            raw = reply.read()
        KEPT.parent.mkdir(exist_ok=True)
        KEPT.write_bytes(raw)
    if hashlib.sha256(KEPT.read_bytes()).hexdigest() != VOCABULARY_SHA256:
        raise SystemExit(f"{KEPT} is not the tokenizer of the pinned foundation; remove it and try again")
    tok = Tokenizer.from_file(str(KEPT))
    tok.enable_truncation(config["training"]["max_tokens"])
    return tok


def text(question: str, reference: str, answer: str, config: dict) -> str:
    """The text the node scores (docs/ADAPTER-CONTRACT.md). Training used the kit's own renderer; the comparison with rekod/skor/ shows that this one agrees."""
    cut = config["data"]
    return f"### Task:\n{question[:cut['question_chars']]}\n\n### Reference:\n{reference[:cut['reference_chars']]}\n\n### Answer:\n{answer}"


def request(pair: dict, tok, config: dict) -> dict:
    return {"batch": [{"tokens": tok.encode(text(pair["question"], pair["reference"], pair[side], config)).ids} for side in SIDES]}


def score(url: str, body: dict) -> list[float]:
    results = skor_sama.fetch(url, body, 300)["results"]
    if refused := [r["error"] for r in results if "score" not in r]:
        raise SystemExit(f"{url}: {refused[0]}")
    return [nilai.from_bits(r["score"]) for r in results]


def said(name: str, scores: list[float]) -> str:
    return f"{name:<17}{scores[0]:>9.4f}{scores[1]:>9.4f}   " + ("prefers the right answer" if scores[0] > scores[1] else "prefers the WRONG answer")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug")
    parser.add_argument("--pair", type=int, default=0, help="number of a held-out pair, from 0")
    for part in ("question", "reference", *SIDES):
        parser.add_argument(f"--{part}")
    parser.add_argument("--host", default=tetapan.load()["registration"]["public_url"])
    parser.add_argument("--save", type=pathlib.Path)
    args, config = parser.parse_args(argv), tetapan.load()
    [(slug, record)] = ulang.records([args.slug])
    pair, kept = {part: getattr(args, part) for part in ("question", "reference", *SIDES)}, None
    if not any(pair.values()):
        rows, sheets = ulang.held_out(slug, config), ulang.sheets(slug, record)
        if not 0 <= args.pair < len(rows):
            parser.error(f"--pair goes from 0 to {len(rows) - 1}")
        row = rows[args.pair]
        pair = {"question": row.prompt, "reference": row.truth.text, "right": row.chosen.text, "wrong": row.rejected.text}
        kept = {name: sheets[name]["scores"][args.pair] for name in ("foundation", "adapter")}
    elif not all(pair.values()):
        parser.error("your own words need all of --question, --reference, --right and --wrong")
    body = request(pair, tokenizer(config), config)
    if args.save:
        args.save.write_text(json.dumps(body, separators=(",", ":")) + "\n")
        return 0
    for part, words in pair.items():
        print(textwrap.fill(words, 96, initial_indent=f"{part:<11}", subsequent_indent=" " * 11))
    print(f"\n{'':<17}{'right':>9}{'wrong':>9}")
    apart = 0.0
    for name, path in (("foundation", "foundation-only"), ("adapter", slug)):
        now = score(f"{args.host}/skor/{path}", body)
        print(said(f"{name}" if name == "foundation" else f"{name} v{record['version']}", now), flush=True)
        apart = max([apart, *(abs(a - b) for a, b in zip(now, kept[name], strict=True))]) if kept else apart
    if kept:
        limit = config["gate"]["engine_tolerance"]
        print(f"\nLargest difference from the scores in rekod/skor/: {apart:.6f} (limit {limit})")
        return int(apart > limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
