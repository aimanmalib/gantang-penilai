"""Flight answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("flight-availability", tetapan.load())

BY_HAND = [
    ({"seats": 180, "sold": 170, "held": 6, "party": 4}, {"available": True, "seats_left": 4}),
    ({"seats": 180, "sold": 170, "held": 6, "party": 5}, {"available": False, "seats_left": 4}),
    # basic has two seats, three are needed: 3 x 210.50 = 631.50
    ({"offers": [["basic", "99", 2], ["flex", "210.50", 3], ["plus", "400", 9]], "party": 3, "currency": "GBP"}, {"price": "210.50 GBP", "total": "631.50 GBP"}),
    # 1 January 2027 is a Friday
    ({"date": "2027-01-01", "days": ["Monday", "Friday"]}, {"available": True, "next_date": "2027-01-01"}),
    ({"date": "2027-01-02", "days": ["Monday", "Friday"]}, {"available": False, "next_date": "2027-01-04"}),
    ({"leaves": "2027-03-01T01:30", "hours": 3, "asked": "2027-02-28T22:29"}, {"available": True, "closes": "2027-02-28T22:30"}),
    ({"leaves": "2027-03-01T01:30", "hours": 3, "asked": "2027-02-28T22:31"}, {"available": False, "closes": "2027-02-28T22:30"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family: same names, same words for yes and no."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "FLIGHT_AVAILABILITY.json").read_text())["response"]["fields"]}
    assert {n for n, f in fields.items() if f["type"] in ("bool", "number")} <= set(GEN.kinds)
    known = GEN.phrases["available"]
    for side, words in (("yes", "true_when"), ("no", "false_when")):
        shared = set(known[side]) & set(fields["available"][words])
        assert len(shared) >= 2 and all(bacaan.read("yes_no", w, known) is (side == "yes") for w in shared)
