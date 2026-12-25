"""Task completion answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("task-completion", tetapan.load())
STEPS = {"steps": ["draft", "review", "test", "publish"], "optional": ["review"]}

BY_HAND = [
    (STEPS | {"done": ["draft", "test", "publish"]}, {"status": True, "open_steps": 0}),
    # an optional step done does not make up for a required one
    (STEPS | {"done": ["draft", "review", "test"]}, {"status": False, "open_steps": 1}),
    # 171 / 380 = 45 %
    ({"total": 380, "done_items": 171, "target": 45}, {"on_target": True, "progress": "45%"}),
    ({"total": 380, "done_items": 170, "target": 45}, {"on_target": False, "progress": "44.7%"}),
    # 26 February + 3 + 4 days in a year without a leap day
    ({"start": "2027-02-26", "days": [3, 4], "deadline": "2027-03-05"}, {"on_target": True, "finished_on": "2027-03-05"}),
    ({"start": "2027-02-26", "days": [3, 4], "deadline": "2027-03-04"}, {"on_target": False, "finished_on": "2027-03-05"}),
    ({"operation": "add up", "numbers": [20, 31, 45, 16], "given": 112}, {"status": True, "result": 112}),
    ({"operation": "find the average of", "numbers": [20, 31, 45, 16], "given": 112}, {"status": False, "result": 28}),
    ({"operation": "find the largest of", "numbers": [20, 31, 45, 16], "given": 45}, {"status": True, "result": 45}),
    ({"operation": "find the smallest of", "numbers": [20, 31, 45, 16], "given": 20}, {"status": False, "result": 16}),
    ({"parts": [45, 60, 30], "budget": 135}, {"on_target": True, "time_spent": "2 h 15 min"}),
    ({"parts": [45, 60, 30], "budget": 130}, {"on_target": False, "time_spent": "135 minutes"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_status_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "TASK_COMPLETION.json").read_text())["response"]["fields"]}
    assert {"status", "result"} <= set(fields) & set(GEN.kinds)
    known = GEN.phrases["status"]
    assert {"completed", "failed"} <= set(fields["status"]["allowed"])
    assert bacaan.read("yes_no", "completed", known) is True and bacaan.read("yes_no", "failed", known) is False
