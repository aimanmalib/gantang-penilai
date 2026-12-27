"""What the scenarios of the second set share. Nothing here or in the scenarios comes from the training generators (ujian/test_bebas.py checks the imports).

A scenario is a function of a random source. It returns `case(question, sayings, truth, slips)`:

  sayings   at least three ways to state the whole answer; every one names every field of `truth`
  truth     {field: value}, computed twice inside the scenario; `agree` stops the build when the two results differ
  slips     {name: the fields that this mistake changes}

The reference, the right answer and the wrong answer are three draws from the same sayings, so neither length nor wording tells right from wrong.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import random
import string
from collections.abc import Callable

SCENARIOS: dict[str, list[Callable]] = {}


@dataclasses.dataclass(frozen=True)
class Pair:
    scenario: str
    question: str
    reference: str
    right: str
    wrong: str
    slip: str


def family(slug: str):
    def keep(scenario):
        SCENARIOS.setdefault(slug, []).append(scenario)
        return scenario

    return keep


def agree(first, second):
    if first != second:
        raise ValueError(f"two ways to compute one value give {first!r} and {second!r}")
    return first


def case(question: str, sayings: list[str], truth: dict, slips: dict[str, dict]) -> tuple:
    return question, sayings, truth, slips


def either(holds: bool, yes: str, no: str) -> tuple[str, str]:
    """The phrase that is true, then the other one."""
    return (yes, no) if holds else (no, yes)


def day(value: dt.date) -> str:
    return f"{value.day} {value:%B %Y}"


def some_day(r: random.Random) -> dt.date:
    return dt.date(2027, 1, 4) + dt.timedelta(r.randrange(300))


def clock(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def cents(amount: int, currency: str) -> str:
    return f"{amount // 100}.{amount % 100:02d} {currency}"


def listed(words) -> str:
    *first, last = [str(w) for w in words]
    return f"{', '.join(first)} and {last}" if first else last


def _fields(saying: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(saying) if name}


def pair(scenario: Callable, seed: str) -> Pair | None:
    r = random.Random(seed)
    question, sayings, truth, slips = scenario(r)
    if len(set(sayings)) < 3 or any(_fields(s) != set(truth) for s in sayings):
        raise ValueError(f"{scenario.__name__}: every saying names every field, and there are at least three")
    slips = {name: changed for name, changed in slips.items() if any(str(truth[f]) != str(v) for f, v in changed.items())}
    if not slips:
        return None
    slip = r.choice(sorted(slips))
    first, *others = r.sample(sayings, len(sayings))
    return Pair(scenario.__name__, question, first.format(**truth), r.choice(others).format(**truth), r.choice(others).format(**truth | slips[slip]), slip)


def build(slug: str, config: dict) -> list[Pair]:
    """The pairs of a family, always the same ones: `pairs_per_scenario` different questions of each scenario."""
    out: list[Pair] = []
    for scenario in SCENARIOS[slug]:
        found: dict[str, Pair] = {}
        for attempt in range(50 * config["pairs_per_scenario"]):
            if len(found) == config["pairs_per_scenario"]:
                break
            if made := pair(scenario, f"{config['seed']}/{slug}/{scenario.__name__}/{attempt}"):
                found.setdefault(made.question, made)
        else:
            raise ValueError(f"{slug}/{scenario.__name__}: only {len(found)} different questions")
        out += found.values()
    return out


def public(raw: bytes, rule: dict, seed: int) -> list[tuple[int, Pair]]:
    """(row number, pair) from QA-Eval: two answers of language models to one question, one that people judged right and one that they judged wrong."""
    shortest, longest = rule["answer_chars"]
    found = []
    for number, row in enumerate(json.loads(raw)):
        r = random.Random(f"{seed}/{number}")
        answers = {
            verdict: [row[f"answer_{s}"].strip() for s in rule["systems"] if row[f"judge_{s}"] is verdict and shortest <= len(row[f"answer_{s}"].strip()) <= longest]
            for verdict in (True, False)
        }
        if not row["improper"] and "/" not in row["golden_answer"] and answers[True] and answers[False]:
            found.append((number, Pair("public", row["question"], row["golden_answer"], r.choice(answers[True]), r.choice(answers[False]), "judged_wrong_by_people")))
    return sorted(random.Random(seed).sample(found, rule["pairs"]))
