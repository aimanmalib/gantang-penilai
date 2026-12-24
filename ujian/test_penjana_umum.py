"""Shared-start answers worked out by hand, two for each shape."""
import pytest

from penilai import pasangan, tetapan

GEN = pasangan.load("umum", tetapan.load())

BY_HAND = [
    # 3 x 12.50 + 5 - 2.50 = 40
    ({"pieces": 3, "each": "12.50", "shipping": "5", "discount": "2.50", "charged": "40", "currency": "USD"}, {"ok": True, "amount": "40 USD"}),
    ({"pieces": 3, "each": "12.50", "shipping": "5", "discount": "2.50", "charged": "45", "currency": "USD"}, {"ok": False, "amount": "40 USD"}),
    ({"sent": "2027-12-28", "days": 5, "needed": "2028-01-02"}, {"ok": True, "due": "2028-01-02"}),
    ({"sent": "2027-12-28", "days": 5, "needed": "2028-01-01"}, {"ok": False, "due": "2028-01-02"}),
    ({"base": "10", "rate": "1.20", "weight": 5, "limit": 5, "currency": "EUR"}, {"ok": True, "amount": "16 EUR"}),
    ({"base": "10", "rate": "1.20", "weight": 5, "limit": 4, "currency": "EUR"}, {"ok": False, "amount": "16 EUR"}),
    ({"lands": "2027-05-01T23:30", "leaves": "2027-05-02T01:00", "needed": 90}, {"ok": True, "time": "1 h 30 min"}),
    ({"lands": "2027-05-01T23:30", "leaves": "2027-05-02T01:00", "needed": 95}, {"ok": False, "time": "90 minutes"}),
    # 2 of 3 done = 66.7 %
    ({"tasks": ["a", "b", "c"], "done": ["c", "a"], "target": 60}, {"ok": True, "percent": "66.7%", "count": 1}),
    ({"tasks": ["a", "b", "c"], "done": ["c", "a"], "target": 70}, {"ok": False, "percent": "66.7%", "count": 1}),
    ({"found": [22, 80, 443], "allowed": [22, 80, 443]}, {"ok": True, "count": 0}),
    ({"found": [22, 80, 443], "allowed": [443]}, {"ok": False, "count": 2}),
    ({"paid": [100, 50, 25], "limit": 175, "currency": "GBP"}, {"ok": True, "amount": "175 GBP"}),
    ({"paid": [100, 50, 25], "limit": 174, "currency": "GBP"}, {"ok": False, "amount": "175 GBP"}),
    ({"posts": 120, "days": 10, "limit": 12}, {"ok": True, "count": 12}),
    ({"posts": 120, "days": 10, "limit": 11}, {"ok": False, "count": 12}),
    # 2 shared of 5 different words = 40 %
    ({"left": ["a", "b", "c"], "right": ["b", "a", "d", "e"], "target": 30}, {"ok": True, "percent": "40%", "count": 2}),
    ({"left": ["a", "b", "c"], "right": ["b", "a", "d", "e"], "target": 50}, {"ok": False, "percent": "40%", "count": 2}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)
