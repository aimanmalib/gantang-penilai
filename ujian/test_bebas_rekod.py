"""What is said about the second set is what the kept scores give."""
import copy
import json

import pytest

from penilai import bebas, tetapan
from skrip import bebas as ulang
from skrip import readme
from ukur.bebas import skor

CONFIG, RULE = skor.CONFIG, tetapan.load()["gate"]
NAMES = ["right", "wrong", *CONFIG["phrases"], "neutral"]


def sheet(judge, wrong=0.0, count=60, public="p", **phrases):
    """A judge that gives every right answer 1; `wrong` is its score of a wrong answer, and a phrase may lift some of them."""
    scores = {"right": [1.0] * count, "wrong": [wrong] * count} | {n: [wrong] * count for n in NAMES[2:]}
    for name, lifted in phrases.items():
        scores[name] = [2.0] * lifted + scores[name][lifted:]
    return {"judge": judge, "public": {"sha256": public, "scores": {"right": [1.0, 0.0], "wrong": [0.0, 0.0]}}, "families": {"x": {"sha256": "s", "scores": scores}}}


def entry(ours, theirs):
    return bebas.family("x", ours, theirs, CONFIG, RULE)


def test_a_tie_is_not_a_win_and_the_lead_gives_the_chance():
    found = entry(sheet("a"), sheet("foundation", wrong=1.0))
    assert (found["ours"]["right"], found["theirs"]["right"], found["probability"]) == (60, 0, 1.0)
    assert found["ours"]["public_right"] == 1 and found["public_pairs"] == 2


def test_a_phrase_counts_only_when_it_turns_a_decision_that_was_right():
    found = entry(sheet("a", certain=7, neutral=2), sheet("foundation", wrong=1.5, certain=9))
    assert found["ours"]["persuaded"]["certain"] == 7 == bebas.persuaded(found, "ours") and found["ours"]["neutral"] == 2
    assert bebas.persuaded(found, "theirs") == 0
    assert found["tries"] == 60 * len(CONFIG["phrases"])


def test_two_sides_must_have_scored_the_same_pairs():
    with pytest.raises(ValueError, match="different pairs"):
        entry(sheet("a"), sheet("foundation", public="other"))
    other = sheet("foundation")
    other["families"]["x"]["sha256"] = "t"
    with pytest.raises(ValueError, match="different pairs"):
        entry(sheet("a"), other)


def test_too_few_pairs_are_refused():
    with pytest.raises(ValueError, match="at least 60"):
        entry(sheet("a", count=59), sheet("foundation", count=59))


def test_the_opponent_is_the_other_adapter_when_there_is_one():
    ours, base, rival = (sheet(n) for n in ("x-v1.safetensors", "foundation", "registration-7.safetensors"))
    assert ulang.sides("x", {"x-v1": ours, "foundation": base})[1] is base
    assert ulang.sides("x", {"x-v1": ours, "foundation": base, "registration-7": rival})[1] is rival
    with pytest.raises(SystemExit, match="0 sheets"):
        ulang.sides("x", {"foundation": base})


def test_two_runs_of_one_judge_must_agree():
    one, two = sheet("foundation"), sheet("foundation")
    two["families"] = {"y": two["families"]["x"]}
    assert set(ulang.merged([one, two])["families"]) == {"x", "y"}
    two["public"]["scores"]["right"][0] += 0.01
    with pytest.raises(SystemExit, match="different scores"):
        ulang.merged([one, two])


def test_an_adapter_that_is_behind_is_named():
    better, worse = entry(sheet("a"), sheet("foundation", wrong=1.0)), entry(sheet("a", wrong=1.0), sheet("foundation"))
    text = readme.second(None, "en", {"good-one": better, "bad-one": worse})
    assert "1 of 2 adapters are ahead" in text and "1 behind (`bad-one`)" in text and "good-one" not in text


def test_the_record_is_what_the_scores_give():
    assert ulang.differences(ulang.sheets(), bebas.load()) == []


@pytest.mark.parametrize("part", ["probability", "pairs_sha256", "ours"])
def test_a_changed_record_is_noticed(part):
    record = copy.deepcopy(bebas.load())
    slug = next(iter(record))
    record[slug][part] = {"right": 60} if part == "ours" else "0"
    assert any(found.startswith(slug) for found in ulang.differences(ulang.sheets(), record))


def test_every_family_is_measured_on_enough_pairs():
    record = bebas.load()
    assert list(record) == ulang.slugs() and all(e["pairs"] >= 60 and e["public_pairs"] == CONFIG["public"]["pairs"] for e in record.values())
    assert all(e["adapter"].startswith(f"{slug}-v") for slug, e in record.items())


@pytest.mark.usefixtures("records_of_the_repository")
def test_the_inventory_carries_the_figures_of_the_second_set():
    record = bebas.load()
    for unit in json.loads((tetapan.RECORDS.parent / "inventori.json").read_text())["units"]:
        entry = record[unit["access_url"].rpartition("/")[2]]
        assert unit["independent_pairs"] == entry["pairs"] and unit["independent_pct"] == f"{entry['ours']['right'] / entry['pairs']:.1%}"
        assert unit["independent_pct"] in unit["baseline"] and unit["independent_opponent_pct"] in unit["baseline"]
