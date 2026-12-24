"""Credit score answers worked out by hand."""
import pytest

from penilai import pasangan, tetapan

GEN = pasangan.load("credit-score-verify", tetapan.load())

BY_HAND = [
    ({"scores": [698, 712, 640], "minimum": 698}, {"confirmed": True, "score": 698, "points": 0}),
    ({"scores": [698, 712, 640], "minimum": 710}, {"confirmed": False, "score": 698, "points": 12}),
    # 700 + 12 - 30 + 5 = 687
    ({"start": 700, "up": [12, 5], "down": [30], "claimed": 687}, {"confirmed": True, "score": 687, "points": 0}),
    ({"start": 700, "up": [12, 5], "down": [30], "claimed": 717}, {"confirmed": False, "score": 687, "points": 30}),
    # 1,000 of 3,000 = 33.33 %; 1,250 of 20,000 = 6.25 %, rounded up
    ({"balances": [400, 600], "limits": [1000, 2000], "ceiling": 33}, {"confirmed": False, "utilisation": "33.3%"}),
    ({"balances": [1000, 250], "limits": [15000, 5000], "ceiling": 7}, {"confirmed": True, "utilisation": "6.3%"}),
    # January has 31 days
    ({"issued": "2027-01-15", "days": 30, "used": "2027-02-14"}, {"confirmed": True, "valid_until": "2027-02-14"}),
    ({"issued": "2027-01-15", "days": 30, "used": "2027-02-15"}, {"confirmed": False, "valid_until": "2027-02-14"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)
