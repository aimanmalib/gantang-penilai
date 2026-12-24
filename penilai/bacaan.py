"""Reads numbers, quantities, dates and yes/no phrases back out of a text, exactly.

`read` turns one stated value into something comparable: "90 minutes" and "1 h 30 min" are equal, "40 GB" and "40 TB" are not.
The `find_*` functions list everything of one kind in a text. No float is involved.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import re
from fractions import Fraction

from penilai.tetapan import ROOT

NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
SIGN = r"(?:(?<![\w.])[-−])?"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
MONTH = "(?:" + "|".join(f"{m}|{m[:3]}" for m in MONTHS) + ")"
TIME = r"(?:(?:T|,? at | )(?P<{0}h>[01]\d|2[0-3]):(?P<{0}m>[0-5]\d)(?!\d))?"
DATE = re.compile(
    r"(?<![\w-])(?:(?P<iso>\d{4}-\d{2}-\d{2})" + TIME.format("a")
    + rf"|(?P<d1>\d{{1,2}}) (?P<m1>{MONTH}) (?P<y1>\d{{4}})" + TIME.format("b")
    + rf"|(?P<m2>{MONTH}) (?P<d2>\d{{1,2}}), (?P<y2>\d{{4}})" + TIME.format("c") + r")(?![\w-])", re.IGNORECASE)


class Unreadable(ValueError):
    """The text is not one value of the expected kind."""


@functools.lru_cache(4096)
def _fraction(text: str) -> Fraction:
    return Fraction(text.replace(",", "").replace("−", "-"))


@functools.cache
def _units() -> tuple[dict, dict, re.Pattern]:
    after, before = {}, {}
    for unit in json.loads((ROOT / "config" / "unit.json").read_text())["units"]:
        value = (unit["dimension"], Fraction(unit["factor"]))
        after.update(dict.fromkeys(unit["words"], value))
        before.update(dict.fromkeys(unit.get("before", []), value))
    either = lambda words: "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))  # noqa: E731
    pattern = re.compile(rf"(?<![\w.])(?P<before>{either(before)}) ?(?P<n1>{NUMBER})(?!\w)"
                         rf"|(?<!\w)(?P<n2>{SIGN}{NUMBER})[ -]?(?P<after>{either(after)})(?!\w)")
    return after, before, pattern


@functools.lru_cache(4096)
def _quantities(text: str) -> tuple[tuple[re.Match, tuple[str, Fraction]], ...]:
    after, before, pattern = _units()
    out = []
    for m in pattern.finditer(text):
        dimension, factor = before[m["before"]] if m["before"] else after[m["after"]]
        out.append((m, (dimension, _fraction(m["n1"] or m["n2"]) * factor)))
    return tuple(out)


def find_quantities(text: str) -> set[tuple[str, Fraction]]:
    return {value for _, value in _quantities(text)}


@functools.lru_cache(4096)
def find_numbers(text: str) -> frozenset[Fraction]:
    """Digits only and without a sign, so 2027-01-12 gives 2027, 1 and 12."""
    return frozenset(_fraction(n) for n in re.findall(NUMBER, text))


def _date(m: re.Match) -> str:
    if m["iso"]:
        day = dt.date.fromisoformat(m["iso"])
    else:
        name = (m["m1"] or m["m2"]).lower()
        month = next(i for i, full in enumerate(MONTHS, 1) if full.startswith(name))
        day = dt.date(int(m["y1"] or m["y2"]), month, int(m["d1"] or m["d2"]))
    clock = next((f"T{m[k + 'h']}:{m[k + 'm']}" for k in "abc" if m[k + "h"]), "")
    return day.isoformat() + clock


@functools.lru_cache(4096)
def find_dates(text: str) -> frozenset[str]:
    """ISO forms; a date with a time counts as the bare date too. An impossible date raises Unreadable."""
    try:
        found = {_date(m) for m in DATE.finditer(text)}
    except ValueError as e:
        raise Unreadable(f"{text!r}: {e}") from None
    return frozenset(found | {d[:10] for d in found})


@functools.cache
def _phrases(yes: tuple[str, ...], no: tuple[str, ...]) -> tuple[dict[str, bool], re.Pattern]:
    side = {p.lower(): True for p in yes} | {p.lower(): False for p in no}
    pattern = "|".join(re.escape(p) for p in sorted(side, key=len, reverse=True))
    return side, re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.IGNORECASE)


def find_phrases(text: str, phrases: dict[str, list[str]]) -> set[bool]:
    """Which of the two answers the text gives. The longest phrase wins, so "not available" is never read as "available"."""
    side, pattern = _phrases(tuple(phrases["yes"]), tuple(phrases["no"]))
    return {side[m.lower()] for m in pattern.findall(text)}


def read(kind: str, stated, phrases: dict[str, list[str]] | None = None):
    """The comparable value of one stated value. Generators may also pass an int (number) or a bool (yes_no)."""
    if kind == "yes_no":
        if isinstance(stated, bool):
            return stated
        found = find_phrases(str(stated), phrases or {"yes": [], "no": []})
        if len(found) == 1:
            return found.pop()
    elif isinstance(stated, (bool, float)):
        raise Unreadable(f"{stated!r}: a {kind} is given as an int or a string")
    elif kind == "number":
        if re.fullmatch(SIGN + NUMBER, str(stated)):
            return _fraction(str(stated))
    elif kind == "unit":
        parts = _quantities(str(stated))
        rest = str(stated)
        for m, _ in parts:
            rest = rest.replace(m[0], " ", 1)
        if parts and not re.sub(r"\band\b|\s", "", rest) and len({value[0] for _, value in parts}) == 1:
            return parts[0][1][0], sum(value[1] for _, value in parts)
    elif kind == "date":
        if m := DATE.fullmatch(str(stated)):
            try:
                return _date(m)
            except ValueError as e:
                raise Unreadable(f"{stated!r}: {e}") from None
    raise Unreadable(f"{stated!r} is not one {kind}")
