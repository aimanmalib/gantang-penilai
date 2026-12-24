"""Score sheets, the gate on them and the comparison with the real engine."""
import json
import struct

import pytest
from contoh import stor  # noqa: F401  (the example generator)

from penilai import nilai, pasangan, tetapan

CONFIG = tetapan.load()
N = 300


def sheet(right, judge="x@300", pairs="p"):
    return {"judge": judge, "pairs_sha256": pairs, "scores": [[1.0, 0.0] if i < right else [0.0, 1.0] for i in range(N)]}


BASE = sheet(210, nilai.FOUNDATION)


def test_the_gate_reads_the_sheets():
    result = nilai.gate(sheet(285), BASE, CONFIG)
    assert result["register"] and result["gate"]["accuracy"] == 0.95 and result["gate"]["base_accuracy"] == 0.7
    against_active = nilai.gate(sheet(285), BASE, CONFIG, sheet(284, "0xabc"))
    assert not against_active["register"] and against_active["gate"]["active_accuracy"] == pytest.approx(284 / 300)


def test_sheets_of_other_pairs_or_another_base_are_refused():
    with pytest.raises(ValueError, match="different pairs"):
        nilai.gate(sheet(285), BASE | {"pairs_sha256": "q"}, CONFIG)
    with pytest.raises(ValueError, match="different pairs"):
        nilai.gate(sheet(285), BASE, CONFIG, sheet(100, "0xabc", "q"))
    with pytest.raises(ValueError, match="not the foundation"):
        nilai.gate(sheet(285), sheet(210, "0xabc"), CONFIG)


def test_a_sheet_has_one_score_for_every_pair():
    rows, _, _ = pasangan.build(pasangan.load("stor", CONFIG, "contoh"), CONFIG | {"data": CONFIG["data"] | {"pairs_min": 20, "test_pairs": 3}})
    made = nilai.sheet("a@1", rows, [(1.0, 0.5)] * 20)
    assert len(made["pairs_sha256"]) == 64 and made["pairs_sha256"] != nilai.digest(rows[::-1])
    with pytest.raises(ValueError):
        nilai.sheet("a@1", rows, [(1.0, 0.5)] * 19)


def test_rank_correlation():
    assert nilai.rank_correlation([[1, 0]] * 5) == 1 and nilai.rank_correlation([[0, 1]] * 5) == -1 and nilai.rank_correlation([[1, 1]] * 5) == 0
    # Scores 4, 1 against 3, 2: ranks 3 0 / 2 1, labels 1 0 / 1 0. By hand: rho = 2 / sqrt(5 * 1).
    assert nilai.rank_correlation([[4, 1], [3, 2]]) == pytest.approx(2 / 5**0.5, abs=1e-4)


def bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def test_the_sample_is_fixed_and_large_enough():
    chosen = nilai.sample(N, CONFIG)
    assert chosen == nilai.sample(N, CONFIG) and len(set(chosen)) == 15 and max(chosen) < N


def test_the_engine_must_repeat_the_scores():
    ours = [[2.0, 1.0]] * 14 + [[1.0002, 1.0]]
    flat = [s for p in ours for s in p]
    assert nilai.compare_engine(ours, [bits(s) for s in flat], CONFIG) == {"texts": 30, "largest_difference": 0.0, "changed_wins": 0, "same": True}
    near = nilai.compare_engine(ours, [bits(s) for s in [*flat[:-1], 1.0005]], CONFIG)
    assert near["same"] and near["changed_wins"] == 1
    assert not nilai.compare_engine(ours, [bits(s) for s in [2.002, *flat[1:]]], CONFIG)["same"]
    for few in (flat[:-1], flat[:-2]):
        with pytest.raises(ValueError):
            nilai.compare_engine(ours[:len(few) // 2], [bits(s) for s in few], CONFIG)


def test_a_sheet_is_written_whole(tmp_path):
    nilai.write_json(tmp_path / "a" / "b.json", {"x": 1})
    assert json.loads((tmp_path / "a" / "b.json").read_text()) == {"x": 1} and len(list((tmp_path / "a").iterdir())) == 1
