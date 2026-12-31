"""The inventory: what is claimed about an adapter comes from its record and from the node."""
import json

import pytest
from palsu import CONFIG, record

from penilai import bebas, inventori, tetapan

TEXTS = json.loads(inventori.TEXTS.read_text())
WON = {"status": "active", "outcome": "won", "reason": "promoted at 28 of 30 pairs"}
FIELDS = ("id", "nama", "intent", "keadaan", "why_distinct", "access_url", "versi", "baseline")


def build(*records):
    return inventori.build(list(records), CONFIG, TEXTS, bebas.load())


def test_every_family_has_a_text_of_its_own():
    assert set(TEXTS["different"]) == {f["slug"] for f in CONFIG["families"]} and len(set(TEXTS["different"].values())) == len(CONFIG["families"])


def test_a_unit_has_every_field_the_entries_need():
    [unit] = build(record(registration_id=2100, decision=WON))
    assert all(unit[f] for f in FIELDS)
    assert unit["id"] == "2100" and unit["intent"] == ["HOTEL_AVAILABILITY"] and unit["access_url"].endswith("/skor/hotel-availability")
    assert "80.0%" in unit["baseline"] and "95.0%" in unit["baseline"] and "28 of 30" in unit["baseline"]


@pytest.mark.parametrize("decision, state", [(None, "pending"), (WON, "active"), ({"status": "rejected", "outcome": "lost", "reason": "won 9 of 30"}, "rejected")])
def test_the_state_is_the_word_of_the_node(decision, state):
    assert [u["keadaan"] for u in build(record(registration_id=2100, decision=decision))] == [state]


def test_an_adapter_that_was_replaced_says_so_and_an_active_one_does_not():
    [replaced], [active] = (build(record(registration_id=2100, decision=WON | {"status": status})) for status in ("superseded", "active"))
    assert replaced["keadaan"] == "superseded" and "28 of 30" in replaced["baseline"] and replaced["baseline"].endswith(TEXTS["replaced"])
    assert TEXTS["replaced"] not in active["baseline"]


def test_a_reason_without_a_decision_is_not_quoted():
    waiting = {"status": "pending", "outcome": None, "reason": "awaiting material"}
    assert "awaiting" not in build(record(registration_id=2100, decision=waiting))[0]["baseline"]


def test_an_adapter_that_was_not_registered_is_left_out_and_a_loser_is_kept():
    lost = {"status": "rejected", "outcome": "lost", "reason": "won 9 of 30"}
    units = build(record("fraud-detection", registration_id=2103), record("credit-score-verify"), record(registration_id=2100, decision=lost))
    assert [(u["id"], u["keadaan"]) for u in units] == [("2100", "rejected"), ("2103", "pending")]


def test_the_opponent_is_named_when_it_was_not_the_foundation():
    assert "registration 1021," in build(record(registration_id=2100, opponent="registration-1021.safetensors"))[0]["baseline"]
    assert "registration" not in build(record(registration_id=2100))[0]["baseline"]


def test_the_file(tmp_path):
    (tmp_path / "rekod").mkdir()
    (tmp_path / "rekod" / "hotel-availability-v1.json").write_text(json.dumps(record(registration_id=2100, decision=WON)))
    assert inventori.write(tmp_path / "rekod", tmp_path / "inventori.json") == "1 active"
    assert [u["id"] for u in json.loads((tmp_path / "inventori.json").read_text())["units"]] == ["2100"]


@pytest.mark.usefixtures("records_of_the_repository")
def test_the_kept_file_is_what_the_records_and_the_texts_give(tmp_path):
    inventori.write(tetapan.RECORDS, tmp_path / "inventori.json")
    assert json.loads((tmp_path / "inventori.json").read_text()) == json.loads((tetapan.RECORDS.parent / "inventori.json").read_text())
