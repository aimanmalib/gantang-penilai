"""What the node says, sorted into won, lost and technical. The rows are real answers of the node, with addresses taken out."""
import json
import pathlib

import pytest
from palsu import World

from penilai import nilai, pantau
from penilai.lejar import Journal

ROWS = json.loads((pathlib.Path(__file__).parent / "fikstur" / "nod" / "keputusan.json").read_text())


@pytest.mark.parametrize("row", ROWS, ids=lambda r: str(r["registration_id"]))
def test_every_kind_of_real_answer(row):
    assert pantau.reading(row)["outcome"] == row["expected"]


def test_the_rows_cover_every_outcome():
    assert {r["expected"] for r in ROWS} == {"won", "lost", "technical", "ended", None}


def quality(tmp_path, *outcomes):
    journal = Journal(tmp_path / "j.jsonl")
    for number, outcome in enumerate(outcomes):
        journal.add("status", name=f"a{number}-v1", id=number, status="rejected", stage="rejected", outcome=outcome)
    return journal


@pytest.mark.parametrize("outcomes, stop", [
    (["lost"] * 3, True), (["lost"] * 2, False), (["lost", "won", "lost", "lost", "lost"], False), (["lost", "lost", "lost", "won"], True),
    (["lost", "technical", "lost", "technical", "technical"], False), (["technical", "lost", "lost", None, "lost"], True)])
def test_only_three_losses_from_the_start_stop_the_training(tmp_path, outcomes, stop):
    assert quality(tmp_path, *outcomes).lost_from_the_start(3) is stop


def test_one_registration_counts_once(tmp_path):
    journal = quality(tmp_path, "lost", "lost")
    journal.add("status", name="a1-v1", id=1, status="rejected", stage="rejected", outcome="lost", reason="told in other words")
    assert not journal.lost_from_the_start(3)


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PERANAN_HENTI", str(tmp_path / "henti"))
    world = World(tmp_path)
    world.register(world.add())
    return world


def test_a_line_only_when_something_changed(world):
    def poll():
        return pantau.poll(world.journal, world.node, lambda *_: None)

    world.node.say(2100, "HOTEL_AVAILABILITY")
    assert [poll(), poll()] == [1, 0]
    world.node.down = True
    assert poll() == 0
    world.node.down = False
    world.node.say(2100, "HOTEL_AVAILABILITY", "active", "canonical", "won", "promoted")
    assert poll() == 1 and world.journal.last_status(2100)["outcome"] == "won"
    world.node.say(2100, "HOTEL_AVAILABILITY", "superseded", "replaced", "won", "promoted")  # an active adapter is still watched
    assert poll() == 1
    world.node.say(2100, "HOTEL_AVAILABILITY", "rejected", "rejected", "lost", "lost the competition")
    assert [poll(), poll()] == [1, 0]
    del world.node.rows[2100]
    assert poll() == 0  # a refusal is final and not asked about again


def test_another_family_under_our_number_is_not_believed(world):
    world.node.say(2100, "FRAUD_DETECTION", "active", "canonical", "won")
    assert pantau.poll(world.journal, world.node, lambda *_: None) == 0


def test_who_is_active_on_each_family(world):
    world.node.champions["FRAUD_DETECTION"] = {"registration_id": "1905"}
    assert pantau.champions(world.node, ["HOTEL_AVAILABILITY", "FRAUD_DETECTION"])["families"] == {"HOTEL_AVAILABILITY": None, "FRAUD_DETECTION": 1905}


def test_records_for_the_repository(world, tmp_path):
    world.add("credit-score-verify", verdict="fail: too unlikely to win")
    world.node.say(2100, "HOTEL_AVAILABILITY", "active", "canonical", "won", "promoted")
    pantau.poll(world.journal, world.node, lambda *_: None)
    target = tmp_path / "rekod"
    assert pantau.publish_records(world.journal, world.desk.records, target) == ["credit-score-verify-v1", "hotel-availability-v1"]
    hotel, credit = (json.loads((target / f"{n}-v1.json").read_text()) for n in ("hotel-availability", "credit-score-verify"))
    assert hotel["registration_id"] == 2100 and hotel["decision"]["outcome"] == "won" and hotel["transaction"] == "0xt7"
    assert credit["registration_id"] is None and credit["decision"] is None
    assert hotel["note"] == credit["note"] == nilai.PAIRS_NOTE  # also when an older export says something else
    assert pantau.publish_records(world.journal, world.desk.records, target) == []
