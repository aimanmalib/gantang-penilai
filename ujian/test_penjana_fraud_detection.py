"""Fraud answers worked out by hand."""
import json
import random

import pytest

from penilai import bacaan, pasangan, tetapan
from penjana import fraud_detection

GEN = pasangan.load("fraud-detection", tetapan.load())
WEIGHTS = [["new device", "0.25"], ["night payment", "0.10"], ["gift cards", "0.30"]]

BY_HAND = [
    # 0.25 + 0.30 = 0.55, and the threshold itself is enough
    ({"weights": WEIGHTS, "seen": ["new device", "gift cards"], "threshold": "0.55"}, {"verdict": True, "risk_score": "0.55", "signals": 2}),
    ({"weights": WEIGHTS, "seen": ["new device", "gift cards"], "threshold": "0.56"}, {"verdict": False, "risk_score": "0.55", "signals": 2}),
    # minutes 40, 43, 47 and 49 lie within ten minutes; the limit itself is allowed
    ({"minutes": [0, 40, 43, 47, 49, 90], "span": 10, "limit": 3}, {"verdict": True, "payments": 4}),
    ({"minutes": [0, 40, 43, 47, 49, 90], "span": 10, "limit": 4}, {"verdict": False, "payments": 4}),
    # 10 + 20 + 30 + 42 = 102, on average 25.50; three times that is 76.50
    ({"past": [10, 20, 30, 42], "new": 77, "factor": 3, "currency": "EUR"}, {"verdict": True, "average": "25.50 EUR"}),
    ({"past": [10, 20, 30, 42], "new": 76, "factor": 3, "currency": "EUR"}, {"verdict": False, "average": "25.50 EUR"}),
    # 1,200 km in an hour and a half
    ({"distance": 1200, "minutes": 90, "limit": 750}, {"verdict": True, "speed": 800}),
    ({"distance": 1200, "minutes": 90, "limit": 800}, {"verdict": False, "speed": 800}),
    # 25 / 1,600 = 1.5625 %
    ({"orders": 1600, "disputed": 25, "limit": "1.50"}, {"verdict": True, "rate": "1.6%"}),
    ({"orders": 1600, "disputed": 25, "limit": "1.80"}, {"verdict": False, "rate": "1.6%"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "FRAUD_DETECTION.json").read_text())["response"]["fields"]}
    assert {"verdict", "risk_score", "signals"} <= set(fields) & set(GEN.kinds)
    allowed, known = set(fields["verdict"]["allowed"]), GEN.phrases["verdict"]
    assert {w for w in allowed if w in known["yes"]} == {"FRAUD", "SUSPICIOUS", "HIGH"} and {w for w in allowed if w in known["no"]} == {"LEGITIMATE", "LOW"}
    assert bacaan.read("yes_no", "FRAUD", known) is True and bacaan.read("yes_no", "LEGITIMATE", known) is False


def test_the_score_stays_in_the_range_of_the_intent():
    low, high = next(f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "FRAUD_DETECTION.json").read_text())["response"]["fields"]
                     if f["name"] == "risk_score")["range"]
    for n in range(500):
        case = fraud_detection.score(random.Random(n))
        values = [case.right["risk_score"], case.wrong["skipped_signal"], case.wrong["extra_signal"]]
        assert all(low * 100 <= v <= high * 100 for v in values)
