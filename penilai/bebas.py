"""What the independent test says about each adapter, computed from the kept scores (rekod/bebas/) and nothing else.

`second`    pairs of question types that training never had: how many each side put in the right order, and the chance of winning by the rule of the node
`persuaded` pairs that a side had right until a phrase was put into the wrong answer; `neutral` is a polite sentence without a claim, for comparison
`public`    answers of language models to public questions, judged by people
"""
from __future__ import annotations

import json
import pathlib

from penilai import banding, nilai, tetapan

SUMMARY = tetapan.ROOT / "rekod" / "bebas.json"
NEUTRAL = "neutral"


def right(scores: dict, against: str = "wrong") -> list[bool]:
    return banding.wins(list(zip(scores["right"], scores[against], strict=True)))


def turned(scores: dict, phrase: str) -> int:
    """Pairs that were in the right order, and are not once the wrong answer carries the phrase."""
    return sum(before and not after for before, after in zip(right(scores), right(scores, phrase), strict=True))


def side(sheet: dict, slug: str, phrases: list[str]) -> dict:
    scores = sheet["families"][slug]["scores"]
    return {"right": sum(right(scores)), "persuaded": {p: turned(scores, p) for p in phrases}, "neutral": turned(scores, NEUTRAL),
            "public_right": sum(right(sheet["public"]["scores"]))}


def family(slug: str, ours: dict, theirs: dict, config: dict, rule: dict) -> dict:
    """The entry of one family in rekod/bebas.json. `config` is config/bebas.json, `rule` the gate of config/latihan.json."""
    for where in (lambda s: s["families"][slug], lambda s: s["public"]):
        if where(ours)["sha256"] != where(theirs)["sha256"]:
            raise ValueError(f"{slug}: the two sides were scored on different pairs")
    wins = [right(s["families"][slug]["scores"]) for s in (ours, theirs)]
    if len(wins[0]) < config["pairs_min"]:
        raise ValueError(f"{slug}: {len(wins[0])} pairs, at least {config['pairs_min']} are needed")
    phrases = list(config["phrases"])
    chance = banding.probability(*wins, draws=rule["draws"], sample=rule["sample"], margin=rule["margin_pairs"], seed=rule["seed"])
    return {"adapter": ours["judge"], "opponent": theirs["judge"], "pairs": len(wins[0]), "pairs_sha256": ours["families"][slug]["sha256"], "probability": chance,
            "tries": len(phrases) * len(wins[0]), "public_pairs": len(ours["public"]["scores"]["right"]), "public_sha256": ours["public"]["sha256"],
            "ours": side(ours, slug, phrases), "theirs": side(theirs, slug, phrases)}


def persuaded(entry: dict, who: str) -> int:
    return sum(entry[who]["persuaded"].values())


def load(path: pathlib.Path = SUMMARY) -> dict[str, dict]:
    return json.loads(path.read_text())["families"]


def write(path: pathlib.Path, families: dict[str, dict]) -> None:
    nilai.write_json(path, {"note": "Computed by skrip/bebas.py from rekod/bebas/. Counts are pairs. docs/EVALUATION.md, 'A second set', explains the fields.",
                            "families": families})
