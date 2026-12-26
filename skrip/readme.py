"""Writes every figure about the adapters into README.md, README.ms.md and docs/EVALUATION.md from rekod/, so that no figure is typed.

  uv run python skrip/readme.py           writes the blocks between <!-- figures:NAME --> and <!-- /figures -->
  uv run python skrip/readme.py --check   exit 1 when a file does not say what the records say

Run it after `python -m penilai.pantau catat`. The words are in config/readme.json; everything outside the blocks is written by hand.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "skrip")]
import ulang  # noqa: E402

from penilai import nilai, tetapan  # noqa: E402

WORDS = json.loads((ROOT / "config" / "readme.json").read_text())
FILES = {"README.md": "en", "README.ms.md": "ms", "docs/EVALUATION.md": "en"}
BLOCK = re.compile(r"(<!-- figures:(\w+) -->\n).*?(<!-- /figures -->)", re.S)
NODE = "https://devnode.telegraphprotocol.com/api/wasm/"


def state(record: dict) -> str:
    """The key of the word for what the node said. Only won adapters are ever called active."""
    said = record["decision"] or {}
    return "superseded" if said.get("status") == "superseded" else said.get("outcome") or "pending"


def opponent_share(record: dict) -> float:
    return record["gate"].get("active_accuracy", record["gate"]["base_accuracy"])


def opponent(record: dict, language: str) -> str:
    name = record["opponent"]
    return WORDS["foundation"][language] if name == nilai.FOUNDATION else WORDS["active"][language].format(id=re.search(r"\d+", name)[0])


def headline(found: list, language: str) -> str:
    states = Counter(state(r) for _, r in found)
    theirs, ours = [opponent_share(r) for _, r in found], [r["gate"]["accuracy"] for _, r in found]
    named = ", ".join(f"{states[k]} {word}" for k, word in WORDS["states"][language].items() if states[k])
    return WORDS["headline"][language].format(count=len(found), states=named, low=f"{min(theirs):.1%}", high=f"{max(theirs):.1%}",
                                              own_low=f"{min(ours):.1%}", own_high=f"{max(ours):.1%}")


def table(found: list, language: str) -> str:
    head = WORDS["table"][language]
    lines = [head, "|---|---|---|---|--:|--:|--:|---|"]
    for _, r in found:
        lines.append(f"| `{r['family']}` | [{r['registration_id']}]({NODE}{r['registration_id']}) | {r['version']} | {opponent(r, language)} | {opponent_share(r):.1%} "
                     f"| {r['gate']['accuracy']:.1%} | {r['gate']['probability']:.4f} | {WORDS['states'][language][state(r)]} |")
    if read := [r["decision"]["read_at"] for _, r in found if r["decision"]]:
        last = dt.datetime.fromisoformat(max(read)).astimezone(dt.UTC)
        lines += ["", WORDS["read"][language].format(when=f"{last.day} {WORDS['months'][language][last.month - 1]} {last:%Y, %H:%M}")]
    return "\n".join(lines)


def mistakes(found: list, language: str) -> str:
    """Every held-out pair that an adapter still puts in the wrong order, by its number (skrip/tanya.py --pair) and the slip in the wrong answer."""
    config, lines, sums = tetapan.load(), [WORDS["mistakes"]["table"], "|---|--:|--:|---|"], Counter()
    for slug, record in found:
        kept, rows = ulang.sheets(slug, record), ulang.held_out(slug, config)
        ours, theirs = nilai.won(kept["adapter"]), nilai.won(kept.get("active", kept["foundation"]))
        wrong = [i for i, right in enumerate(ours) if not right]
        sums.update(pairs=len(rows), theirs=theirs.count(False), missed=len(wrong), broken=sum(theirs[i] for i in wrong))
        named = ", ".join(f"{i} `{rows[i].error}`" for i in wrong) or WORDS["mistakes"]["none"]
        lines.append(f"| `{record['family']}` | {theirs.count(False)} | {len(wrong)} | {named} |")
    totals = WORDS["mistakes"]["totals"].format(pairs=f"{sums['pairs']:,}", fixed_and_missed=sums["theirs"], missed=sums["missed"], broken=sums["broken"],
                                                both=sums["missed"] - sums["broken"])
    return "\n".join([totals, "", *lines])


BLOCKS = {"headline": headline, "table": table, "mistakes": mistakes}


def filled(text: str, found: list, language: str) -> str:
    return BLOCK.sub(lambda m: f"{m[1]}{BLOCKS[m[2]](found, language)}\n{m[3]}", text)


def main(argv: list[str]) -> int:
    found, stale = ulang.records(), []
    for name, language in FILES.items():
        path = ROOT / name
        now = path.read_text()
        new = filled(now, found, language)
        if new != now:
            stale.append(name)
            if argv != ["--check"]:
                path.write_text(new)
    print("not what the records say:" if argv == ["--check"] and stale else "written:", ", ".join(stale) or "nothing, every figure is right")
    return int(argv == ["--check"] and bool(stale))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
