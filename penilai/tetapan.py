"""Loads config/latihan.json and refuses a file that is looser than the project's fixed limits."""
from __future__ import annotations

import datetime as dt
import json
import operator
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "latihan.json"
SHARED = "umum"  # the generator of the shared start; every other generator is a family
SETS = ROOT / "teras" / "set-intent.json"
RECORDS = ROOT / "rekod" / "adapter"  # records that are in the repository; those of the queue are in state/adapter

# The configuration may be stricter than these, never looser.
LIMITS = [
    ("data", "pairs_min", operator.ge, 3000),
    ("data", "test_pairs", operator.ge, 300),
    ("data", "templates_min", operator.ge, 12),
    ("data", "test_templates_min", operator.ge, 3),
    ("data", "reworded_share_min", operator.ge, 0.5),
    ("data", "reference_chars", operator.le, 700),
    ("data", "question_chars", operator.le, 400),
    ("data", "shared_start_pairs", operator.ge, 3000),
    ("gate", "draws", operator.ge, 2000),
    ("gate", "sample", operator.eq, 30),
    ("gate", "margin_pairs", operator.ge, 2),
    ("gate", "probability_min", operator.ge, 0.7),
    ("gate", "skip_if_base_at_least", operator.le, 0.95),
    ("gate", "engine_texts", operator.ge, 30),
    ("gate", "engine_tolerance", operator.le, 0.001),
    ("registration", "chain_id", operator.eq, 11155111),
    ("registration", "batch", operator.le, 2),
    ("registration", "gap_hours_min", operator.ge, 3),
    ("registration", "pair_wait_minutes", operator.ge, 30),
    ("registration", "stop_after_first_losses", operator.eq, 3),
    ("registration", "attempts_max", operator.le, 14),
    ("training", "gpu_hours_total_max", operator.le, 8),
    ("training", "max_hours_per_adapter", operator.le, 3),
]
CLOSES_AT_LATEST = dt.datetime.fromisoformat("2026-12-29T12:00:00+08:00")


class ConfigError(ValueError):
    """The configuration breaks a fixed limit; nothing may run with it."""


def problems(config: dict, sets: dict) -> list[str]:
    found = [f"{part}.{key} = {config[part][key]} is looser than the limit {limit}"
             for part, key, allowed, limit in LIMITS if not allowed(config[part][key], limit)]
    if dt.datetime.fromisoformat(config["registration"]["closes_at"]) > CLOSES_AT_LATEST:
        found.append("registration.closes_at is later than the fixed limit")
    names = [f["name"] for f in config["families"]]
    family = {part: {row["family"] for row in sets[part]} for part in "MRKA"}
    if len(names) != len(set(names)) or set(names) != family["A"]:
        found.append("families are not exactly the families of set A")
    if family["A"] & (family["M"] | family["R"] | family["K"]):
        found.append("set A overlaps another set")
    found += [f"{f['name']}: slug {f['slug']} does not follow from the name" for f in config["families"] if f["slug"] != f["name"].lower().replace("_", "-")]
    return found


def load(path: pathlib.Path = CONFIG, sets: pathlib.Path = SETS) -> dict:
    config = json.loads(path.read_text())
    if found := problems(config, json.loads(sets.read_text())):
        raise ConfigError("; ".join(found))
    return config


def family_name(config: dict, slug: str) -> str:
    return next(f["name"] for f in config["families"] if f["slug"] == slug)
