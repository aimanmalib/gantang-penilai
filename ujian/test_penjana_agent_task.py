"""Agent task answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("agent-task", tetapan.load())
OFFERS = {"offers": [["Alder", 90, "4.6"], ["Birch", 40, "3.9"], ["Clover", 75, "4.2"]], "minimum": "4.2", "currency": "USD"}

BY_HAND = [
    # 3 x 120 + 4 x 80 = 680
    ({"people": 3, "fare": 120, "nights": 4, "rate": 80, "budget": 680, "currency": "EUR"}, {"goal_met": True, "amount": "680 EUR"}),
    ({"people": 3, "fare": 120, "nights": 4, "rate": 80, "budget": 679, "currency": "EUR"}, {"goal_met": False, "amount": "680 EUR"}),
    # fetch failed once and then worked; parse never did
    ({"tools": ["search", "fetch"], "log": [["search", "ok"], ["fetch", "failed"], ["fetch", "ok"]]}, {"status": True, "count": 1}),
    ({"tools": ["search", "parse"], "log": [["search", "ok"], ["parse", "failed"], ["parse", "failed"]]}, {"status": False, "count": 2}),
    # 60 / 20 = 3 days after 27 February
    ({"start": "2027-02-27", "stock": 60, "daily": 20, "arrives": "2027-03-02"}, {"goal_met": True, "due": "2027-03-02"}),
    ({"start": "2027-02-27", "stock": 60, "daily": 20, "arrives": "2027-03-03"}, {"goal_met": False, "due": "2027-03-02"}),
    # 250 x 1.27 = 317.50, less 4
    ({"sum": 250, "exchange": "1.27", "fee": 4, "needed": 313, "currency": "GBP"}, {"goal_met": True, "amount": "313.50 GBP"}),
    ({"sum": 250, "exchange": "1.27", "fee": 4, "needed": 314, "currency": "GBP"}, {"goal_met": False, "amount": "313.50 GBP"}),
    # both free from 10:15 to 11:30
    ({"one": ["09:00", "11:30"], "two": ["10:15", "12:00"], "length": 75}, {"goal_met": True, "overlap": "1 h 15 min"}),
    ({"one": ["09:00", "11:30"], "two": ["10:15", "12:00"], "length": 80}, {"goal_met": False, "overlap": "75 minutes"}),
    # the cheapest shop is rated too low
    (OFFERS | {"budget": 75}, {"goal_met": True, "amount": "75 USD", "count": 2}),
    (OFFERS | {"budget": 74}, {"goal_met": False, "amount": "75 USD", "count": 2}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_status_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "AGENT_TASK.json").read_text())["response"]["fields"]}
    known = GEN.phrases["status"]
    assert "status" in GEN.kinds and {"completed", "failed"} <= set(fields["status"]["allowed"])
    assert bacaan.read("yes_no", "completed", known) is True and bacaan.read("yes_no", "failed", known) is False
