"""Similarity answers worked out by hand. The intent publishes no answer format."""
import json
import random

import pytest

from penilai import pasangan, tetapan
from penjana import semantic_similarity

GEN = pasangan.load("semantic-similarity", tetapan.load())
DEAL = ["Omar", "Oakmont", 40, "lamps"]

BY_HAND = [
    # (3, 4, 0) and (4, 3, 0): 24 / 25
    ({"a": [3, 4, 0], "b": [4, 3, 0], "line": "0.95"}, {"match": True, "similarity": "0.96"}),
    ({"a": [3, 4, 0], "b": [4, 3, 0], "line": "0.97"}, {"match": False, "similarity": "0.96"}),
    # two of five words, and two of three
    ({"left": ["river", "bread", "pilot"], "right": ["bread", "river", "ticket", "island"], "line": "0.35"}, {"match": True, "similarity": "0.40", "count": 2}),
    ({"left": ["river", "bread", "pilot"], "right": ["bread", "river"], "line": "0.70"}, {"match": False, "similarity": "0.67", "count": 2}),
    ({"first": DEAL, "second": DEAL}, {"match": True, "differences": 0}),
    ({"first": DEAL, "second": ["Oakmont", "Omar", 40, "lamps"]}, {"match": False, "differences": 2}),
    ({"first": ["Hana", 12, "tents", "Porto", "Monday"], "second": ["Hana", 12, "tents", "Porto", "Friday"]}, {"match": False, "differences": 1}),
    ({"time_one": "90 minutes", "time_two": "1 h 30 min"}, {"match": True, "gap": "0 minutes"}),
    ({"time_one": "2 hours 5 minutes", "time_two": "1 h 35 min"}, {"match": False, "gap": "30 minutes"}),
    # 0.60 + 0.70 + 0.80 + 0.90 = 3.00
    ({"scores": ["0.60", "0.70", "0.80", "0.90"], "line": "0.70"}, {"match": True, "similarity": "0.75", "count": 3}),
    ({"scores": ["0.60", "0.70", "0.80", "0.90"], "line": "0.76"}, {"match": False, "similarity": "0.75", "count": 2}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_the_family_has_no_published_fields():
    """If the node ever publishes a format, this fixture is read again and the fields follow it."""
    assert json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "SEMANTIC_SIMILARITY.json").read_text())["response"] is None


def test_the_same_words_with_the_sides_exchanged_are_met():
    """Who sold to whom must be read, so some rows hold the same words and another meaning."""
    cases = [semantic_similarity.trade(random.Random(n)).facts for n in range(300)]
    swapped = [c for c in cases if c["first"] != c["second"] and sorted(map(str, c["first"])) == sorted(map(str, c["second"]))]
    assert len(swapped) >= 30


@pytest.mark.parametrize("shape", ["details", "trade", "spans"])
def test_statements_are_never_word_for_word_the_same(shape):
    for n in range(300):
        words = getattr(semantic_similarity, shape)(random.Random(n)).words
        assert words["one"] != words["two"]


@pytest.mark.parametrize("shape", ["vectors", "words", "details", "trade", "spans", "scores"])
def test_both_verdicts_are_common(shape):
    right = [getattr(semantic_similarity, shape)(random.Random(n)).right["match"] for n in range(400)]
    assert 0.35 <= sum(right) / len(right) <= 0.65
