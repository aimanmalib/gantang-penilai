"""The hidden rounds in numbers. The rows have the shape of the node's answers of 28 December 2026."""
import json

import pytest
from palsu import record

from penilai import nilai, pantau, pertandingan, tetapan
from skrip import readme

FLOOR = "rejected: at its runnable URL the adapter ordered 10 of 15 public pairs correctly (66.7%), below the 70% floor"


def row(status="rejected", reason=None, **judged):
    base = {"decision": "lost", "candidate_win_rate": 0.75, "candidate_pairs": 24,
            "opponent": "foundation", "incumbent_win_rate": 24 / 27, "incumbent_pairs": 27, "tie_break_rounds": 0}
    return {"intent_id": "HOTEL_AVAILABILITY", "activation_status": status, "rejection_reason": reason, "eval": base | judged if judged else None}


class Rows:
    def __init__(self, **rows):
        self.rows = rows

    def registration(self, number):
        return self.rows[f"r{number}"]


def collect(**rows):
    found = pertandingan.collect(Rows(**rows), [int(name[1:]) for name in rows], lambda r: pantau.reading(r)["outcome"])
    return json.loads(json.dumps(found))["registrations"]


def test_a_round_that_was_stopped():
    [one] = collect(r1=row(early_eliminated=True)).values()
    assert one["round"] == {"opponent": "foundation", "right": 18, "pairs": 24,
                            "opponent_right": 24, "opponent_pairs": 27, "lead_needed": None, "tie_breaks": 0, "stopped_early": True}


def test_the_opponent_is_named_by_its_registration_and_the_margin_is_the_one_of_the_node():
    [one] = collect(r1=row("active", decision="won", opponent="incumbent", incumbent_registration_id="1905", effective_margin_pairs=1, tie_break_rounds=2)).values()
    assert (one["outcome"], one["round"]["opponent"], one["round"]["lead_needed"], one["round"]["tie_breaks"]) == ("won", "registration-1905", 1, 2)
    assert one["round"]["stopped_early"] is False


def test_an_adapter_below_the_floor_had_no_hidden_round():
    assert collect(r1=row(reason=FLOOR))["1"] == {"family": "HOTEL_AVAILABILITY", "outcome": "lost", "round": None, "public_pairs": {"right": 10, "pairs": 15}}


def test_an_undecided_registration_is_left_out():
    assert list(collect(r1=row("pending"), r2=row(reason=FLOOR))) == ["2"]


@pytest.fixture
def three():
    said = {"lost": {"status": "rejected", "outcome": "lost"}, "won": {"status": "active", "outcome": "won"}}
    found = [("a", record(registration_id=1, decision=said["lost"])), ("b", record(registration_id=2, decision=said["won"])),
             ("c", record(registration_id=3, decision=said["lost"])), ("d", record(registration_id=4))]
    rounds = collect(r1=row(early_eliminated=True), r3=row(reason=FLOOR),
                     r2=row("active", decision="won", opponent="incumbent", incumbent_registration_id="1905", candidate_win_rate=1, candidate_pairs=28, tie_break_rounds=2))
    return found, rounds


def test_the_table_shows_every_kind_of_decision(three):
    text = readme.contest(three[0], "en", three[1])
    assert "judged 3 of the 4 adapters, and 1 won" in text and "add up to 3.6 wins" in text
    assert text.splitlines()[4:] == [
        "| `HOTEL_AVAILABILITY` | foundation | 18 / 24 (stopped) | 24 / 27 | 0 | lost |",
        "| `HOTEL_AVAILABILITY` | adapter 1905 | 28 / 28 | 24 / 27 | 2 | active |",
        "| `HOTEL_AVAILABILITY` | no hidden round: 10 of 15 public pairs right |  |  |  | lost |"]


def test_only_rounds_against_the_foundation_are_compared_with_its_local_share(three):
    for language, said in (("en", "In the 1 hidden rounds"), ("ms", "Dalam 1 pusingan")):
        text = readme.contest(three[0], language, three[1])
        assert said in text and "24 " in text and "(88.9%)" in text and "80.0%" in text


@pytest.mark.usefixtures("records_of_the_repository")
def test_the_kept_rounds_agree_with_the_decisions_in_the_records():
    rounds = json.loads((pertandingan.nilai.tetapan.RECORDS.parent / "pertandingan.json").read_text())["registrations"]
    decided = {str(r["registration_id"]): r["decision"]["outcome"] for _, r in readme.ulang.records() if (r["decision"] or {}).get("outcome")}
    assert {number: entry["outcome"] for number, entry in rounds.items()} == decided


@pytest.mark.usefixtures("records_of_the_repository")
def test_what_is_said_about_the_difficulty_of_our_pairs_is_what_was_measured():
    kept = tetapan.RECORDS.parent
    rounds = json.loads((kept / "pertandingan.json").read_text())["registrations"]
    gates = {str(r["registration_id"]): r["gate"] for _, r in readme.ulang.records()}
    played = [(gates[number], entry["round"]) for number, entry in rounds.items() if entry["round"]]
    against = [(gate, one) for gate, one in played if one["opponent"] == nilai.FOUNDATION]

    def local(rows, key):
        return sum(gate[key] for gate, _ in rows) / len(rows)

    def hidden(rows, side=""):
        return sum(one[f"{side}right"] for _, one in rows) / sum(one[f"{side}pairs"] for _, one in rows)

    assert local(played, "accuracy") > hidden(played) and local(against, "base_accuracy") < hidden(against, "opponent_")
    claim = "easier for ours than the hidden", "harder for the foundation"
    texts = [u["baseline"] for u in json.loads((kept / "inventori.json").read_text())["units"]] + [r["note"] for _, r in readme.ulang.records()]
    assert len(texts) == 2 * len(gates) and all(part in text for text in texts for part in claim)
