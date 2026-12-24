"""How a generator writes its texts: the forms a value may take, and the three answers of one row.

The reference, the right answer and the wrong answer draw their sentences and forms from the same lists, so wording alone never tells right from wrong.
Either answer may copy the wording of the reference (shares in config/latihan.json `data.writing`): "closest to the reference" must not solve the data.

Wording lives in penjana/templat/<module>.yaml, one entry of `shapes` for each kind of question:
  sentences   patterns with {slots}: answer fields, and the words of the question
  phrases     {yes/no field: {yes: [...], no: [...]}}, clauses that fit the sentences; the top-level `phrases` are the plain words of a record
  label       the slot that opens an answer written as a record
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import functools
import json
import pathlib
import random
from collections.abc import Callable
from decimal import Decimal

import yaml

from penilai import tetapan
from penilai.pasangan import Row, Text, write

RECORDS = ("{}", "{};", "{{{{{}}}}}")  # plain, closed with a semicolon, in braces


@dataclasses.dataclass(frozen=True)
class Case:
    facts: dict             # what the second path sees
    right: dict             # field -> value
    wrong: dict             # error -> value of the field it makes wrong; an error that changes nothing is left out
    forms: dict             # field -> form(rng, value); a yes/no field needs none
    words: dict             # the other slots of questions and sentences


class First:
    """Stands in for a random source where one fixed form is wanted."""

    @staticmethod
    def choice(options):
        return options[0]


def wording(module_file: str) -> dict:
    path = pathlib.Path(module_file)
    return yaml.safe_load((path.parent / "templat" / f"{path.stem}.yaml").read_text())


# --- forms: each returns one of several ways to write the same value ---

def _number(value, places: int = 0) -> str:
    return f"{Decimal(value):.{places}f}"


def count(rng, value: int) -> str:
    return rng.choice([str(value), f"{value:,}"])


def day(rng, value: dt.date) -> str:
    return rng.choice([f"{value.day} {value:%B} {value.year}", value.isoformat()[:10], f"{value:%B} {value.day}, {value.year}"])


def moment(rng, value: dt.datetime) -> str:
    return rng.choice([f"{value.day} {value:%B} {value.year} at {value:%H:%M}", f"{value:%Y-%m-%dT%H:%M}", f"{value:%Y-%m-%d %H:%M}"])


@functools.cache
def _currencies() -> dict[str, tuple[str, str]]:
    units = json.loads((tetapan.ROOT / "config" / "unit.json").read_text())["units"]
    return {u["words"][0]: (u["before"][0], u["words"][1]) for u in units if "before" in u}


def currencies() -> list[str]:
    return sorted(_currencies())


def cash(cents: int) -> str:
    """An amount without its currency: 120 or 120.50."""
    return _number(Decimal(cents) / 100, 2 if cents % 100 else 0)


def money(rng, value: tuple[int, str]) -> str:
    cents, code = value
    sign, name = _currencies()[code]
    grouped = f"{Decimal(cash(cents)):,}"
    return rng.choice([f"{cash(cents)} {code}", f"{sign}{grouped}", f"{grouped} {code}", f"{grouped} {name}"])


def percent(rng, tenths: int) -> str:
    number = _number(Decimal(tenths) / 10, 1 if tenths % 10 else 0)
    return rng.choice([f"{number}%", f"{number} percent", f"{number} %"])


def _scaled(value: int, step: int) -> str:
    return f"{(Decimal(value) / step).normalize():f}"


def storage(rng, gigabytes: int) -> str:
    small, large = [f"{gigabytes} GB", f"{gigabytes:,} GB"], [f"{_scaled(gigabytes, 1000)} TB"]
    return rng.choice(large if gigabytes >= 100_000 else small + large)


def memory(rng, mebibytes: int) -> str:
    small, large = [f"{mebibytes} MiB", f"{mebibytes:,} MiB"], [f"{_scaled(mebibytes, 1024)} GiB"]
    return rng.choice(large if mebibytes >= 100_000 else small + large)


def duration(rng, minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    if not hours:
        return rng.choice([f"{minutes} minutes", f"{minutes} min"])
    tail = (f" {rest} min", f" {rest} minutes") if rest else ("", "")
    return rng.choice([f"{minutes} minutes", f"{hours} h{tail[0]}", f"{hours} hour{'s' if hours > 1 else ''}{tail[1]}"])


def plural(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def listed(items) -> str:
    items = [str(i) for i in items]
    return ", ".join(items[:-1]) + f" and {items[-1]}"


# --- parts of a case that many generators need ---

def random_day(rng) -> dt.date:
    return dt.date(2026, 1, 1) + dt.timedelta(rng.randrange(1000))


def near_day(rng, value: dt.date) -> dt.date:
    return value + dt.timedelta(rng.choice([-2, -1, 1, 2]))


def other_currency(rng, code: str) -> str:
    return rng.choice([c for c in currencies() if c != code])


def tenths_of(part: int, whole: int) -> int:
    """part / whole in tenths of a percent, half rounded up."""
    return (2000 * part + whole) // (2 * whole)


# --- the three answers ---

def _pattern(rng, shape: dict, field: str, fields: list[str], record_share: float) -> tuple[str, bool]:
    if rng.random() >= record_share:
        return rng.choice([s for s in shape["sentences"] if f"{{{field}}}" in s]), False
    others = [f for f in fields if f != field]
    chosen = [field, *rng.sample(others, rng.randint(0, len(others)))]
    rng.shuffle(chosen)
    return rng.choice(RECORDS).format("; ".join(f"{name}: {{{name}}}" for name in (shape["label"], *chosen))), True


def maker(kinds: dict, errors: dict, spec: dict, cases: dict[str, Callable]) -> Callable[[random.Random, dict], Row]:
    """The `make` of a generator: `cases` holds one function for each shape, called with the random source."""
    writing = tetapan.load()["data"]["writing"]

    def make(rng: random.Random, template: dict) -> Row:
        shape = spec["shapes"][template["shape"]]
        case = cases[template["shape"]](rng)
        error = rng.choice(sorted(name for name, value in case.wrong.items() if value != case.right[errors[name]]))
        field = errors[error]

        def say(name, value, style, record) -> str:
            own = random.Random(f"{style}:{name}")  # the same style writes a right and a wrong value in the same form
            if kinds[name] != "yes_no":
                return case.forms[name](own, value)
            return own.choice((spec if record else shape)["phrases"][name]["yes" if value else "no"])

        def text(look: tuple, change: dict) -> Text:
            style, pattern, record = look
            return write(pattern, case.words | {n: say(n, v, style, record) for n, v in (case.right | change).items()}, kinds)

        def look() -> tuple:
            return rng.random(), *_pattern(rng, shape, field, list(case.right), writing["record_share"])

        reference, right, wrong = look(), look(), look()
        if rng.random() < writing["right_copies_reference"]:
            right = reference
        if rng.random() < writing["wrong_copies_reference"]:
            wrong = reference
        answer = {n: v if kinds[n] == "yes_no" else case.forms[n](First, v) for n, v in case.right.items()}
        return Row(template["id"], case.facts, answer, error, template["prompt"].format_map(case.words),
                   text(reference, {}), text(right, {}), text(wrong, {field: case.wrong[error]}))

    return make
