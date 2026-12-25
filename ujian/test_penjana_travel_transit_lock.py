"""Travel lock answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("travel-transit-lock", tetapan.load())

ROUTE = {"legs": [["Oslo to Bergen", "2027-05-02T10:00"], ["Bergen to Porto", "2027-05-01T18:30"]]}

BY_HAND = [
    # 30 hours after 22:15 is 04:15 two days later; at the very end the hold is over
    ({"placed": "2027-03-01T22:15", "hours": 30, "asked": "2027-03-03T04:10"}, {"locked": True, "expires_at": "2027-03-03T04:15"}),
    ({"placed": "2027-03-01T22:15", "hours": 30, "asked": "2027-03-03T04:15"}, {"locked": False, "expires_at": "2027-03-03T04:15"}),
    # the second leg ends first
    (ROUTE | {"asked": "2027-05-01T20:00"}, {"locked": False, "expires_at": "2027-05-01T18:30"}),
    (ROUTE | {"asked": "2027-05-01T18:00"}, {"locked": True, "expires_at": "2027-05-01T18:30"}),
    # 3 x 80.50 + 5 = 246.50
    ({"seats": 3, "fare": "80.50", "fee": "5", "paid": "246.50", "currency": "EUR"}, {"locked": True, "price": "246.50 EUR"}),
    ({"seats": 3, "fare": "80.50", "fee": "5", "paid": "241.50", "currency": "EUR"}, {"locked": False, "price": "246.50 EUR"}),
    # the last day still counts, the day after does not
    ({"seats": 2, "agreed": "90", "today": "120", "until": "2027-06-10", "bought": "2027-06-10", "currency": "USD"}, {"locked": True, "price": "180 USD"}),
    ({"seats": 2, "agreed": "90", "today": "120", "until": "2027-06-10", "bought": "2027-06-11", "currency": "USD"}, {"locked": False, "price": "240 USD"}),
    ({"now": "2027-06-10T23:30", "end": "2027-06-11T01:00", "needed": 90}, {"locked": True, "time_left": "1 h 30 min"}),
    ({"now": "2027-06-10T23:30", "end": "2027-06-11T01:00", "needed": 95}, {"locked": False, "time_left": "90 minutes"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "TRAVEL_TRANSIT_LOCK.json").read_text())["response"]["fields"]}
    assert {n for n, f in fields.items() if f["type"] in ("bool", "number", "datetime")} <= set(GEN.kinds)
    known = GEN.phrases["locked"]
    assert {"confirmed", "held"} <= set(known["yes"]) and {"not locked", "released", "expired"} <= set(known["no"])
    for side, words in (("yes", "true_when"), ("no", "false_when")):
        shared = set(known[side]) & set(fields["locked"][words])
        assert len(shared) >= 2 and all(bacaan.read("yes_no", w, known) is (side == "yes") for w in shared)
