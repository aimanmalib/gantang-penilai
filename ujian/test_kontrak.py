"""The repository keeps the promises of docs/ADAPTER-CONTRACT.md and config/latihan.json."""
import copy
import json
import pathlib

import pytest

from penilai import pasangan, tetapan

ROOT = tetapan.ROOT
SETS = json.loads(tetapan.SETS.read_text())
CONFIG = json.loads(tetapan.CONFIG.read_text())
GENERATORS = sorted(p.stem for p in (ROOT / "penjana").glob("*.py") if p.stem != "__init__")


def test_the_configuration_is_within_the_limits():
    assert tetapan.load() == CONFIG
    assert tetapan.family_name(CONFIG, "hotel-availability") == "HOTEL_AVAILABILITY"


LOOSER = [("data", "pairs_min", 2999), ("data", "test_pairs", 299), ("data", "templates_min", 11), ("data", "test_templates_min", 2),
          ("data", "reworded_share_min", 0.49), ("data", "reference_chars", 701),
          ("data", "question_chars", 401), ("data", "shared_start_pairs", 2999),
          ("gate", "draws", 1999), ("gate", "sample", 29), ("gate", "margin_pairs", 1), ("gate", "probability_min", 0.69), ("gate", "skip_if_base_at_least", 0.96),
          ("gate", "engine_texts", 29), ("gate", "engine_tolerance", 0.0011),
          ("registration", "chain_id", 1), ("registration", "batch", 3), ("registration", "gap_hours_min", 2.9),
          ("registration", "pair_wait_minutes", 29), ("registration", "stop_after_first_losses", 4),
          ("registration", "attempts_max", 15), ("registration", "closes_at", "2026-12-29T12:00:01+08:00"),
          ("training", "gpu_hours_total_max", 8.1), ("training", "max_hours_per_adapter", 3.1)]


def test_every_limit_is_tested():
    assert {(part, key) for part, key, *_ in LOOSER} == {(part, key) for part, key, *_ in tetapan.LIMITS} | {("registration", "closes_at")}


@pytest.mark.parametrize("part, key, value", LOOSER)
def test_a_looser_value_is_refused(part, key, value):
    config = copy.deepcopy(CONFIG)
    config[part][key] = value
    assert len(tetapan.problems(config, SETS)) == 1


def test_load_refuses_a_loose_file(tmp_path):
    config = copy.deepcopy(CONFIG)
    config["gate"]["probability_min"] = 0.5
    (tmp_path / "c.json").write_text(json.dumps(config))
    with pytest.raises(tetapan.ConfigError):
        tetapan.load(tmp_path / "c.json")


def test_only_the_families_of_set_a():
    leaf, twice, slug = (copy.deepcopy(CONFIG) for _ in range(3))
    leaf["families"][0].update(name="HOTEL_AVAILABILITY_GENERAL", slug="hotel-availability-general")
    twice["families"].append(twice["families"][0])
    slug["families"][0]["slug"] = "hotel"
    for config in (leaf, twice, slug):
        assert len(tetapan.problems(config, SETS)) == 1
    overlap = copy.deepcopy(SETS)
    overlap["M"].append(overlap["A"][0])
    assert tetapan.problems(CONFIG, overlap) == ["set A overlaps another set"]


def test_generators_are_complete_and_known():
    """Every generator belongs to a family of set A (or is the shared start), has two separate paths and enough templates."""
    known = {f["slug"].replace("-", "_") for f in CONFIG["families"]} | {"umum"}
    assert set(GENERATORS) <= known
    for folder, suffix in (("kedua", ".py"), ("templat", ".yaml")):
        assert {p.stem for p in (ROOT / "penjana" / folder).glob(f"*{suffix}")} - {"__init__"} == set(GENERATORS)
    for module in GENERATORS:
        pasangan.load(module, CONFIG)


def test_the_contract_states_the_configured_values():
    text = " ".join((ROOT / "docs" / "ADAPTER-CONTRACT.md").read_text().split())
    data, gate, reg = CONFIG["data"], CONFIG["gate"], CONFIG["registration"]
    for sentence in (f"At least {data['templates_min']} templates and {data['pairs_min']:,} pairs for a family", f"On {data['test_pairs']} held-out pairs",
                     f"Draw {gate['sample']} pairs {gate['draws']:,} times", f"at least {gate['margin_pairs']} more pairs than the opponent must be {gate['probability_min']}",
                     f"already reaches {gate['skip_if_base_at_least']} is skipped", f"windows at least {reg['gap_hours_min']} hours apart"):
        assert sentence in text


def test_the_gate_script_needs_no_model():
    """The gate runs on a clean checkout: no module on its path imports torch at the top."""
    for path in [*(ROOT / "penilai").glob("*.py"), *(ROOT / "penjana").rglob("*.py")]:
        assert not any(line.startswith(("import torch", "from torch")) for line in pathlib.Path(path).read_text().splitlines()), path
