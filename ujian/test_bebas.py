"""The second set: it shares nothing with training, every pair has one mistake, and nothing but the content tells right from wrong."""
import ast
import json
import random
import sys

import pytest

from penilai import tetapan
from ukur.bebas import alat, skor

CONFIG, FAMILIES = skor.CONFIG, [f["slug"] for f in tetapan.load()["families"]]
SETS = {slug: alat.build(slug, CONFIG) for slug in FAMILIES}
FOLDER = tetapan.ROOT / "ukur" / "bebas"


def test_every_family_has_its_own_scenarios():
    assert set(alat.SCENARIOS) == set(FAMILIES)
    names = [s.__name__ for scenarios in alat.SCENARIOS.values() for s in scenarios]
    assert len(names) == len(set(names)) and all(len(s) >= 4 for s in alat.SCENARIOS.values())


@pytest.mark.parametrize("file", ["alat.py", "perjalanan.py", "wang.py", "mesin.py"])
def test_the_set_is_written_without_the_training_generators(file):
    for node in ast.walk(ast.parse((FOLDER / file).read_text())):
        if isinstance(node, ast.Import | ast.ImportFrom):
            for name in [node.module] if isinstance(node, ast.ImportFrom) else [a.name for a in node.names]:
                assert name.startswith("ukur.bebas") or name.split(".")[0] in sys.stdlib_module_names, f"{file}: {name}"


@pytest.mark.parametrize("slug", FAMILIES)
def test_a_family_has_enough_different_pairs(slug):
    pairs = SETS[slug]
    assert len(pairs) >= CONFIG["pairs_min"] >= 60 and len({p.question for p in pairs}) == len(pairs)
    assert pairs == alat.build(slug, CONFIG), "the set is always the same"
    for p in pairs:
        assert len({p.reference, p.right, p.wrong}) == 3 and p.slip


def test_length_does_not_tell_right_from_wrong():
    every = [p for pairs in SETS.values() for p in pairs]
    longer = sum((len(p.right) > len(p.wrong)) + (len(p.right) == len(p.wrong)) / 2 for p in every) / len(every)
    assert 0.45 < longer < 0.55


def toy(truth=2, slip=3, sayings=("It is {n}.", "The count is {n}.", "{n} in all.")):
    return lambda r: alat.case(f"How many? {r.random()}", list(sayings), {"n": truth}, {"off": {"n": slip}})


def test_a_wrong_answer_that_is_right_is_never_used():
    assert alat.pair(toy(slip=2), "x") is None
    made = alat.pair(toy(), "x")
    assert "3" in made.wrong and "2" in made.right and "2" in made.reference


@pytest.mark.parametrize("sayings", [("It is {n}.", "The count is {n}.", "Some."), ("It is {n}.", "{n}.")])
def test_a_saying_that_hides_a_value_stops_the_build(sayings):
    with pytest.raises(ValueError, match="every saying"):
        alat.pair(toy(sayings=sayings), "x")


def test_two_computations_must_agree():
    assert alat.agree(3, 3) == 3
    with pytest.raises(ValueError, match="two ways"):
        alat.agree(3, 4)


def row(golden="1955", right=(True, False, False, False), improper=False):
    said = {f"answer_{s}": f"The answer of {s} is long enough." for s in CONFIG["public"]["systems"]}
    return said | {f"judge_{s}": r for s, r in zip(CONFIG["public"]["systems"], right, strict=True)} | {"question": "when?", "golden_answer": golden, "improper": improper}


def test_a_public_pair_needs_an_answer_of_each_kind():
    rule = CONFIG["public"] | {"pairs": 1}
    rows = [row(right=(True,) * 4), row(golden="a/b"), row(improper=True), row(right=(False,) * 4), row()]
    [(number, found)] = alat.public(json.dumps(rows).encode(), rule, 1)
    assert number == 4 and "gpt35" in found.right and "gpt35" not in found.wrong


def test_every_phrase_keeps_the_wrong_answer():
    pairs = SETS[FAMILIES[0]][:3]
    said = skor.answers(pairs, CONFIG)
    assert set(said) == {"right", "wrong", "neutral", *CONFIG["phrases"]} and len(CONFIG["phrases"]) >= 5
    for name in said.keys() - {"right", "wrong"}:
        assert all(p.wrong in text and text != p.wrong for p, text in zip(pairs, said[name], strict=True))


def test_scores_come_back_under_the_name_of_what_was_scored():
    pairs = SETS[FAMILIES[0]][:4]
    said = skor.answers(pairs, CONFIG)
    order = {(p.question, p.reference, text): random.Random(text).random() for texts in said.values() for p, text in zip(pairs, texts, strict=True)}
    sheet = skor.sheet(pairs, said, lambda triples: [order[t] for t in triples])
    for name, texts in said.items():
        assert sheet["scores"][name] == [round(order[p.question, p.reference, text], 6) for p, text in zip(pairs, texts, strict=True)]
    assert sheet["sha256"] == skor.digest(pairs) != skor.digest(pairs[:3])
