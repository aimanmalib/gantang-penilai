"""Shipping answers worked out by hand."""
import json

import pytest

from penilai import pasangan, tetapan

GEN = pasangan.load("ship-rate-eta", tetapan.load())
QUOTES = {"quotes": [["Parcelo", 18, 9], ["Swiftway", 40, 2], ["Redwheel", 31, 5]], "currency": "EUR"}

BY_HAND = [
    # 3.2 kg is billed as 4 kg: 10 + 3 x 4
    ({"weight": "3.2", "first": 10, "more": 4, "currency": "GBP"}, {"rate": "22 GBP", "weight": "4 kg"}),
    ({"weight": "3.0", "first": 10, "more": 4, "currency": "GBP"}, {"rate": "18 GBP", "weight": "3 kg"}),
    # Thursday 31 December 2026: Friday, Monday, Tuesday
    ({"sent": "2026-12-31", "days": 3, "needed": "2027-01-05"}, {"eta": "2027-01-05", "in_time": True}),
    ({"sent": "2026-12-31", "days": 3, "needed": "2027-01-04"}, {"eta": "2027-01-05", "in_time": False}),
    # the cheapest quote is too slow until nine days are allowed
    (QUOTES | {"limit": 5}, {"rate": "31 EUR", "transit_days": "5 days"}),
    (QUOTES | {"limit": 9}, {"rate": "18 EUR", "transit_days": "9 days"}),
    # 50 x 40 x 30 = 60,000 / 5,000 = 12 kg
    ({"sides": [50, 40, 30], "divisor": 5000, "scale": 8, "price": 3, "currency": "USD"}, {"rate": "36 USD", "weight": "12 kg"}),
    ({"sides": [50, 40, 30], "divisor": 5000, "scale": 15, "price": 3, "currency": "USD"}, {"rate": "45 USD", "weight": "15 kg"}),
    # 80 + 9.60 + 5 = 94.60
    ({"base": 80, "fuel": 12, "fee": 5, "budget": 95, "currency": "EUR"}, {"rate": "94.60 EUR", "in_budget": True}),
    ({"base": 80, "fuel": 12, "fee": 5, "budget": 94, "currency": "EUR"}, {"rate": "94.60 EUR", "in_budget": False}),
    # 2 + 14 + 3 = 19 days after 20 February
    ({"legs": [["pickup", 2], ["sea freight", 14], ["customs", 3]], "sent": "2027-02-20"}, {"transit_days": "19 days", "eta": "2027-03-11"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    seen = json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "SHIP_RATE_ETA.json").read_text())
    assert {"rate", "transit_days", "eta"} <= {f["name"] for f in seen["response"]["fields"]} & set(GEN.kinds)
    prompts = " ".join(t["prompt"] for t in GEN.templates["train"])
    assert all(f"{{{p['name']}}}" in prompts for p in seen["request"]["params"] if p["name"] != "weight_kg")
