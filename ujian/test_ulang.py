"""Repeating the local test: the scores that are kept, the pairs that are built again, and the record have to agree."""
import copy
import json

import pytest

from penilai import nilai, tetapan
from skrip import ulang

pytestmark = pytest.mark.usefixtures("records_of_the_repository")
CONFIG = tetapan.load()
FOUND = ulang.records()


@pytest.fixture(scope="module")
def one():
    slug, record = next(f for f in FOUND if f[1]["opponent"] != nilai.FOUNDATION)
    return slug, record, ulang.sheets(slug, record), ulang.held_out(slug, CONFIG)


@pytest.mark.parametrize("slug, record", FOUND, ids=[s for s, _ in FOUND])
def test_every_registered_adapter_repeats_its_record(slug, record):
    assert ulang.differences(slug, record, ulang.sheets(slug, record), ulang.held_out(slug, CONFIG), CONFIG) == []


def test_other_pairs_are_noticed(one):
    slug, record, kept, rows = one
    assert "other pairs" in ulang.differences(slug, record, kept, rows[1:] + rows[:1], CONFIG)[0]


@pytest.mark.parametrize("part", ["accuracy", "base_accuracy", "active_accuracy", "probability"])
def test_a_figure_that_was_changed_in_the_record_is_noticed(one, part):
    slug, record, kept, rows = one
    changed = record | {"gate": record["gate"] | {part: 0.5}}
    assert [f.split()[0] for f in ulang.differences(slug, changed, kept, rows, CONFIG)] == [part]


def test_a_changed_score_is_noticed(one):
    slug, record, kept, rows = one
    changed = copy.deepcopy(kept)
    at = nilai.won(kept["adapter"]).index(True)
    changed["adapter"]["scores"][at].reverse()
    assert any(f.startswith("accuracy") for f in ulang.differences(slug, record, changed, rows, CONFIG))


def test_the_opponent_cannot_be_left_out(one):
    slug, record, kept, rows = one
    without = {k: v for k, v in kept.items() if k != "active"}
    assert "the scores and the record name different opponents" in ulang.differences(slug, record, without, rows, CONFIG)


def test_another_verdict_is_noticed(one):
    slug, record, kept, rows = one
    assert "verdict" in ulang.differences(slug, record | {"verdict": "fail"}, kept, rows, CONFIG)[0]


def test_an_unknown_name_is_refused():
    with pytest.raises(SystemExit, match="no record of nothing"):
        ulang.records(["nothing"])


def test_collecting_scores_of_different_pairs_is_refused(tmp_path):
    slug, record = FOUND[0]
    for file, digest in (("scores.json", "a"), ("base.json", "b")):
        nilai.write_json(tmp_path / slug / file, {"judge": "x", "pairs_sha256": digest, "scores": [[1, 0]]})
    with pytest.raises(SystemExit, match="2 different sets"):
        ulang.collect([tmp_path])


def test_collected_scores_are_what_the_session_wrote(tmp_path, monkeypatch):
    slug, record = FOUND[0]
    monkeypatch.setattr(ulang, "records", lambda: [(slug, record)])
    monkeypatch.setattr(ulang, "SCORES", tmp_path / "skor")
    for file, judge in (("scores.json", "ours"), ("base.json", "foundation")):
        nilai.write_json(tmp_path / slug / file, {"judge": judge, "pairs_sha256": "a", "scores": [[1.5, 0.25]]})
    ulang.collect([tmp_path])
    assert json.loads(ulang.scores_file(slug, record).read_text())["judges"]["adapter"] == {"judge": "ours", "scores": [[1.5, 0.25]]}
    assert ulang.sheets(slug, record)["foundation"] == {"judge": "foundation", "pairs_sha256": "a", "scores": [[1.5, 0.25]]}
