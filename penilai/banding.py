"""How likely an adapter is to beat its opponent in the node's contest, judged on held-out pairs.

The node compares both on 30 hidden pairs and wants at least 2 more wins. Here 30 pairs are drawn from the held-out set many times,
without replacement and with a fixed seed; the share of draws that reach the margin is the probability in the record.
"""
from __future__ import annotations

import math
import random
from collections.abc import Sequence


def wins(scores: Sequence[tuple[float, float]]) -> list[bool]:
    """One (better answer, worse answer) score per pair. A tie is not a win; a score that is not a number is an error."""
    if not all(math.isfinite(s) for pair in scores for s in pair):
        raise ValueError("a score is not finite")
    return [better > worse for better, worse in scores]


def probability(candidate: Sequence[bool], opponent: Sequence[bool], *, draws: int, sample: int, margin: int, seed: int) -> float:
    if len(candidate) != len(opponent):
        raise ValueError(f"{len(candidate)} pairs against {len(opponent)}: both must be scored on the same pairs")
    if len(candidate) < sample:
        raise ValueError(f"{len(candidate)} pairs are fewer than one draw of {sample}")
    lead = [int(c) - int(o) for c, o in zip(candidate, opponent, strict=True)]
    rng = random.Random(seed)
    return sum(sum(rng.sample(lead, sample)) >= margin for _ in range(draws)) / draws


def judge(candidate: Sequence[bool], base: Sequence[bool], config: dict, active: Sequence[bool] | None = None) -> dict:
    """The `gate` part of an adapter record, and whether the adapter may be registered.

    `base` is the foundation. `active` is the adapter that holds the family now; when there is one, it is the opponent.
    """
    rule, pairs = config["gate"], len(candidate)
    if pairs < config["data"]["test_pairs"]:
        raise ValueError(f"{pairs} held-out pairs, at least {config['data']['test_pairs']} are needed")
    if len(base) != pairs:
        raise ValueError(f"the foundation was scored on {len(base)} pairs, the adapter on {pairs}")
    chance = probability(candidate, base if active is None else active, draws=rule["draws"], sample=rule["sample"], margin=rule["margin_pairs"], seed=rule["seed"])
    gate = {"probability": chance, "base_accuracy": sum(base) / pairs, "accuracy": sum(candidate) / pairs, "pairs": pairs}
    if active is not None:
        gate["active_accuracy"] = sum(active) / pairs
    if gate["base_accuracy"] >= rule["skip_if_base_at_least"]:
        verdict = "skip: the foundation is already good enough"
    elif chance < rule["probability_min"]:
        verdict = "fail: too unlikely to win"
    else:
        verdict = "pass"
    return {"gate": gate, "verdict": verdict, "register": verdict == "pass"}
