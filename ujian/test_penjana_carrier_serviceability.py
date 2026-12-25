"""Carrier answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("carrier-serviceability", tetapan.load())
RANGES = [["Express", 20000, 24999], ["Economy", 24000, 39999], ["Freight", 60000, 70999]]
NETWORK = [["Northline", ["Ashford", "Oldport"]], ["Parcelo", ["Ashford"]], ["Redwheel", ["Westbury"]]]

BY_HAND = [
    # the last code of a range belongs to it
    ({"ranges": RANGES, "code": 24999}, {"serviceable": True, "services": 2}),
    ({"ranges": RANGES, "code": 40000}, {"serviceable": False, "services": 0}),
    # 51377 is an exception and 60100 starts with another prefix
    ({"heads": ["50", "51"], "excluded": [51377], "codes": [50100, 51377, 60100]}, {"serviceable": False, "areas": 1}),
    ({"heads": ["50", "51"], "excluded": [51377], "codes": [50100, 51378]}, {"serviceable": True, "areas": 2}),
    # 100 + 2 x (30 + 20) = 200, and the limit itself is accepted
    ({"length": 100, "width": 30, "height": 20, "limit": 200}, {"serviceable": True, "girth": "200 cm"}),
    ({"length": 100, "width": 30, "height": 20, "limit": 199}, {"serviceable": False, "girth": "200 cm"}),
    # 1 January 2027 is a Friday
    ({"days": ["Monday", "Thursday"], "date": "2027-01-01"}, {"serviceable": False, "next_day": "2027-01-04"}),
    ({"days": ["Monday", "Friday"], "date": "2027-01-01"}, {"serviceable": True, "next_day": "2027-01-01"}),
    # 12 + 30 + 8 = 50
    ({"legs": [12, 30, 8], "limit": 50}, {"serviceable": True, "distance": "50 km"}),
    ({"legs": [12, 30, 8], "limit": 49}, {"serviceable": False, "distance": "50 km"}),
    ({"network": NETWORK, "carrier": "Parcelo", "town": "Ashford"}, {"serviceable": True, "services": 2}),
    ({"network": NETWORK, "carrier": "Redwheel", "town": "Ashford"}, {"serviceable": False, "services": 2}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "CARRIER_SERVICEABILITY.json").read_text())["response"]["fields"]}
    assert {"serviceable", "services"} <= set(fields) & set(GEN.kinds)
    known, field = GEN.phrases["serviceable"], fields["serviceable"]
    assert {"yes", "served", "true"} <= set(field["true_when"]) and {"no", "not served", "false"} <= set(field["false_when"])
    assert all(bacaan.read("yes_no", w, known) is True for w in ("yes", "served", "true"))
    assert all(bacaan.read("yes_no", w, known) is False for w in ("no", "not served", "false"))
