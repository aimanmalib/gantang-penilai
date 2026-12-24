"""The estimate of winning the node's contest."""
import math
from math import comb

import pytest

from penilai import banding, tetapan

RULE = dict(draws=2000, sample=30, margin=2, seed=20261224)


def exact(plus, minus, zero, sample, margin):
    """Closed form: `plus` pairs only the candidate wins, `minus` only the opponent, `zero` no difference (multivariate hypergeometric)."""
    total = comb(plus + minus + zero, sample)
    return sum(comb(plus, a) * comb(minus, b) * comb(zero, sample - a - b)
               for a in range(min(plus, sample) + 1) for b in range(min(minus, sample - a) + 1) if a - b >= margin) / total


def vectors(plus, minus, zero):
    return [True] * plus + [False] * minus + [True] * zero, [False] * plus + [True] * minus + [True] * zero


def test_closed_form_on_a_case_counted_by_hand():
    # 3 of 6 pairs are drawn, 4 favour the candidate: P(at least 2 of them) = (6 * 2 + 4) / 20. With replacement it would be 20/27.
    assert exact(4, 0, 2, 3, 2) == 0.8
    assert banding.probability(*vectors(4, 0, 2), draws=40000, sample=3, margin=2, seed=1) == pytest.approx(0.8, abs=0.01)


@pytest.mark.parametrize("plus, minus, zero", [(40, 10, 250), (60, 20, 220), (30, 30, 240), (75, 15, 210)])
def test_agrees_with_the_closed_form(plus, minus, zero):
    want = exact(plus, minus, zero, 30, 2)
    got = banding.probability(*vectors(plus, minus, zero), **RULE)
    assert abs(got - want) < 4 * math.sqrt(want * (1 - want) / RULE["draws"])


def test_equal_adapters_never_win_and_a_clear_lead_does():
    same = [n % 5 != 0 for n in range(300)]
    assert banding.probability(same, same, **RULE) == 0
    assert banding.probability(*vectors(60, 0, 240), **RULE) >= 0.7  # 6 more wins in 30
    assert banding.probability(*vectors(0, 60, 240), **RULE) == 0


def test_same_seed_same_answer():
    v = vectors(40, 10, 250)
    assert banding.probability(*v, **RULE) == banding.probability(*v, **RULE)
    assert len({banding.probability(*v, **RULE | {"seed": s}) for s in range(5)}) > 1


def test_a_tie_is_not_a_win_and_nan_is_an_error():
    assert banding.wins([(1.0, 0.5), (1.0, 1.0), (0.0, 2.0)]) == [True, False, False]
    with pytest.raises(ValueError):
        banding.wins([(float("nan"), 0.0)])


def test_vectors_must_match():
    with pytest.raises(ValueError):
        banding.probability([True] * 300, [True] * 299, **RULE)
    with pytest.raises(ValueError):
        banding.probability([True] * 29, [True] * 29, **RULE)


def test_verdicts():
    config = tetapan.load()
    good, base = vectors(60, 0, 240)
    out = banding.judge(good, base, config)
    assert out["register"] and out["gate"] == {"probability": out["gate"]["probability"], "base_accuracy": 0.8, "accuracy": 1.0, "pairs": 300}
    assert not banding.judge(base, base, config)["register"]
    strong_base = [True] * 285 + [False] * 15
    assert banding.judge([True] * 300, strong_base, config)["verdict"].startswith("skip")
    # The active adapter, not the foundation, is the opponent.
    held = banding.judge(good, base, config, active=good)
    assert not held["register"] and held["gate"]["probability"] == 0 and held["gate"]["base_accuracy"] == 0.8
    with pytest.raises(ValueError):
        banding.judge(good[:299], base[:299], config)
    with pytest.raises(ValueError):
        banding.judge(good, base[:299], config, active=good)
