"""Hotel answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("hotel-availability", tetapan.load())

BY_HAND = [
    # 3 nights use 4, 2 and 5; the 0 is the night of check-out
    ({"start": "2027-05-03", "nights": 3, "rooms": 2, "free": [4, 2, 5, 0]}, {"available": True, "rooms_left": 2, "check_out": "2027-05-06"}),
    ({"start": "2027-05-03", "nights": 3, "rooms": 3, "free": [4, 2, 5, 9]}, {"available": False, "rooms_left": 2, "check_out": "2027-05-06"}),
    # 50 - 40 - 6 = 4 rooms; 3 rooms x 2 nights x 80.50 = 483; February has 28 days in 2027
    ({"all_rooms": 50, "booked": 40, "closed": 6, "rooms": 3, "nights": 2, "rate": "80.50", "currency": "EUR", "start": "2027-02-27"},
     {"available": True, "rooms_left": 4, "total": "483 EUR", "check_out": "2027-03-01"}),
    # the cheapest type has one room only
    ({"offers": [["queen", "90", 3], ["attic", "60", 1], ["king", "120", 5]], "rooms": 2, "nights": 4, "currency": "USD"}, {"price_per_night": "90 USD", "total": "720 USD"}),
    # nights 10, 11 and 12 May: closing on the 13th is fine, on the 12th it is not
    ({"start": "2027-05-10", "nights": 3, "closed_from": "2027-05-13", "closed_to": "2027-05-20"}, {"available": True, "check_out": "2027-05-13"}),
    ({"start": "2027-05-10", "nights": 3, "closed_from": "2027-05-12", "closed_to": "2027-05-20"}, {"available": False, "check_out": "2027-05-13"}),
    ({"start": "2027-05-10", "nights": 3, "closed_from": "2027-05-01", "closed_to": "2027-05-10"}, {"available": False, "check_out": "2027-05-13"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family: same names, same words for yes and no."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "HOTEL_AVAILABILITY.json").read_text())["response"]["fields"]}
    assert {n for n, f in fields.items() if f["type"] in ("bool", "number")} <= set(GEN.kinds)
    known = GEN.phrases["available"]
    for side, words in (("yes", "true_when"), ("no", "false_when")):
        shared = set(known[side]) & set(fields["available"][words])
        assert len(shared) >= 2 and all(bacaan.read("yes_no", w, known) is (side == "yes") for w in shared)
