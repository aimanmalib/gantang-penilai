"""Cloud usage answers worked out by hand."""
import pytest

from penilai import pasangan, tetapan

GEN = pasangan.load("cloud-resource-usage", tetapan.load())

BY_HAND = [
    # 300 + 450 = 750 of 1,000 GB
    ({"parts": [300, 450], "quota": 1000}, {"within_limit": True, "usage": "750 GB", "usage_percent": "75%"}),
    ({"parts": [300, 450], "quota": 700}, {"within_limit": False, "usage": "750 GB", "usage_percent": "107.1%"}),
    # (4 x 100 - 50) x 0.20 = 70
    ({"machines": 4, "hours": 100, "free": 50, "price": "0.20", "budget": 70, "currency": "USD"}, {"within_limit": True, "cost": "70 USD"}),
    ({"machines": 4, "hours": 100, "free": 50, "price": "0.20", "budget": 69, "currency": "USD"}, {"within_limit": False, "cost": "70 USD"}),
    ({"readings": [50, 60, 70, 80, 41], "limit": 60}, {"within_limit": False, "usage_percent": "60.2%", "peak": "80%"}),
    # 100, 130, 160, 190, 220: full on the fourth day after the start, and not before
    ({"start": "2027-02-26", "used": 100, "daily": 30, "size": 200, "asked": "2027-03-01"}, {"within_limit": True, "full_on": "2027-03-02"}),
    ({"start": "2027-02-26", "used": 100, "daily": 30, "size": 200, "asked": "2027-03-02"}, {"within_limit": False, "full_on": "2027-03-02"}),
    # 4 x 512 + 2 x 1024 = 4096 MiB = 4 GiB
    ({"counts": [4, 2], "each_mib": [512, 1024], "node_gib": 4}, {"within_limit": True, "usage": "4 GiB"}),
    ({"counts": [4, 2], "each_mib": [512, 1024], "node_gib": 3}, {"within_limit": False, "usage": "4096 MiB"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)
