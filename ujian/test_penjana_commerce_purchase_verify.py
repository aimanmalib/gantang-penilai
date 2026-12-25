"""Purchase answers worked out by hand."""
import json
import random

import pytest

from penilai import bacaan, pasangan, tetapan
from penjana import commerce_purchase_verify

GEN = pasangan.load("commerce-purchase-verify", tetapan.load())
ORDER = {"lines": [["cups", 3, 12], ["lamps", 1, 40]], "shipping": 6, "discount": 10, "currency": "EUR"}
LEDGER = {"ledger": [["A-10001", "paid", 40], ["B-10002", "pending", 75]], "currency": "USD"}
HISTORY = {"history": [["A-10001", "Elm Outdoor"], ["B-10002", "Iris Optics"], ["C-10003", "Elm Outdoor"]]}

BY_HAND = [
    # 36 + 40 + 6 - 10 = 72
    (ORDER | {"charged": 72}, {"verified": True, "amount": "72 EUR"}),
    (ORDER | {"charged": 82}, {"verified": False, "amount": "72 EUR"}),
    (LEDGER | {"order": "A-10001"}, {"verified": True, "amount": "40 USD"}),
    (LEDGER | {"order": "B-10002"}, {"verified": False, "amount": "75 USD"}),
    # the number has to belong to the shop that is asked about
    (HISTORY | {"order": "C-10003", "shop": "Elm Outdoor"}, {"verified": True, "orders": 2}),
    (HISTORY | {"order": "B-10002", "shop": "Elm Outdoor"}, {"verified": False, "orders": 2}),
    (HISTORY | {"order": "C-10004", "shop": "Elm Outdoor"}, {"verified": False, "orders": 2}),
    # 100 + 50 + 25 = 175
    ({"payments": [100, 50, 25], "price": 175, "currency": "GBP"}, {"verified": True, "amount": "175 GBP"}),
    ({"payments": [100, 50, 25], "price": 176, "currency": "GBP"}, {"verified": False, "amount": "175 GBP"}),
    # 14 days after 20 February 2027; the last day is still in time
    ({"bought": "2027-02-20", "days": 14, "returned": "2027-03-06"}, {"verified": True, "last_day": "2027-03-06"}),
    ({"bought": "2027-02-20", "days": 14, "returned": "2027-03-07"}, {"verified": False, "last_day": "2027-03-06"}),
    ({"parcels": [12, 8, 5], "wanted": 25}, {"verified": True, "items": 25}),
    ({"parcels": [12, 8, 5], "wanted": 26}, {"verified": False, "items": 25}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "COMMERCE_PURCHASE_VERIFY.json").read_text())["response"]["fields"]}
    assert {"verified", "amount"} <= set(fields) & set(GEN.kinds)
    known, field = GEN.phrases["verified"], fields["verified"]
    assert {"yes", "confirmed", "true"} <= set(field["true_when"]) and {"no", "unconfirmed", "false"} <= set(field["false_when"])
    assert all(bacaan.read("yes_no", w, known) is True for w in ("yes", "confirmed", "true"))
    assert all(bacaan.read("yes_no", w, known) is False for w in ("no", "unconfirmed", "false"))


def test_an_order_that_is_not_found_is_often_a_near_miss():
    """Half of the false claims name a number of another shop, the others a number that differs from a real one in one digit."""
    elsewhere = near = 0
    for n in range(600):
        facts = commerce_purchase_verify.history(random.Random(n)).facts
        shops = dict(facts["history"])
        if shops.get(facts["order"]) == facts["shop"]:
            continue
        if facts["order"] in shops:
            elsewhere += 1
        else:
            near += any(sum(a != b for a, b in zip(facts["order"], name, strict=True)) == 1 for name in shops)
    assert elsewhere >= 100 and near >= 100
