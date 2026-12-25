"""Bot check answers worked out by hand."""
import json

import pytest

from penilai import bacaan, pasangan, tetapan

GEN = pasangan.load("social-bot-detection", tetapan.load())
RULES = {"age": 12, "young": 30, "pace": 50, "busy": 50, "followers": 9, "alone": 20, "links": 71, "linked": 70}

BY_HAND = [
    # (0.80 + 0.45 + 0.70) / 3 = 0.65, and the line itself is enough
    ({"scores": ["0.80", "0.45", "0.70"], "limit": "0.65"}, {"verdict": True, "bot_score": "0.65"}),
    ({"scores": ["0.80", "0.45", "0.70"], "limit": "0.66"}, {"verdict": False, "bot_score": "0.65"}),
    # 90 of 200; the limit itself is tolerated
    ({"posts": 200, "copied": 90, "limit": 44}, {"verdict": True, "share": "45%"}),
    ({"posts": 200, "copied": 90, "limit": 45}, {"verdict": False, "share": "45%"}),
    # 50 posts are not more than 50, the other three rules fire
    (RULES | {"needed": 3}, {"verdict": True, "signals": 3}),
    (RULES | {"needed": 4}, {"verdict": False, "signals": 3}),
    # silent from 22 to 3 across midnight: 22, 23, 0, 1, 2, 3
    ({"hours": [4, 7, 10, 13, 16, 19, 21], "limit": 6}, {"verdict": False, "rest": "6 hours"}),
    ({"hours": [4, 7, 10, 13, 16, 19, 21], "limit": 7}, {"verdict": True, "rest": "6 hours"}),
    # gaps 10, 10, 12, 10
    ({"times": [0, 10, 20, 32, 42], "gap": 10, "needed": 3}, {"verdict": True, "repeats": 3}),
    ({"times": [0, 10, 20, 32, 42], "gap": 10, "needed": 4}, {"verdict": False, "repeats": 3}),
    # 28 February to 2 March 2027
    ({"created": "2027-02-28", "seen": "2027-03-02", "limit": 3}, {"verdict": True, "age": "2 days"}),
    ({"created": "2027-02-28", "seen": "2027-03-02", "limit": 2}, {"verdict": False, "age": "2 days"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_answers_use_the_fields_of_the_intent():
    """The fixture is the answer format the node publishes for the family."""
    fields = {f["name"]: f for f in json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "SOCIAL_BOT_DETECTION.json").read_text())["response"]["fields"]}
    assert {"verdict", "bot_score", "signals"} <= set(fields) & set(GEN.kinds)
    known = GEN.phrases["verdict"]
    assert {"bot", "likely_bot", "human", "likely_human"} <= set(fields["verdict"]["allowed"])
    assert all(bacaan.read("yes_no", w, known) is True for w in ("bot", "likely_bot")) and all(bacaan.read("yes_no", w, known) is False for w in ("human", "likely_human"))
