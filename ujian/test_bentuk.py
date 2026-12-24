"""The forms of a value all read back as that value, and the three answers of a row are drawn fairly."""
import copy
import datetime as dt
import random

import pytest

from penilai import bacaan, bentuk, pasangan, tetapan
from penilai.bentuk import Case


class Nth:
    """Takes the n-th option and remembers how many there were."""

    def __init__(self, n):
        self.n, self.size = n, 1

    def choice(self, options):
        self.size = max(self.size, len(options))
        return options[self.n % len(options)]


def every(form, value):
    first = Nth(0)
    out = [form(first, value)]
    return out + [form(Nth(n), value) for n in range(1, first.size)]


@pytest.mark.parametrize("form, kind, value, same", [
    (bentuk.count, "number", 1204, "1204"),
    (bentuk.money, "unit", (124050, "USD"), "1240.50 USD"),
    (bentuk.money, "unit", (700, "MYR"), "7 MYR"),
    (bentuk.percent, "unit", 425, "42.5%"),
    (bentuk.percent, "unit", 750, "75%"),
    (bentuk.storage, "unit", 1250, "1250 GB"),
    (bentuk.storage, "unit", 2000, "2 TB"),
    (bentuk.storage, "unit", 4413000, "4413 TB"),
    (bentuk.memory, "unit", 1280, "1280 MiB"),
    (bentuk.memory, "unit", 9472 * 1024, "9472 GiB"),
    (bentuk.duration, "unit", 45, "45 minutes"),
    (bentuk.duration, "unit", 60, "3600 seconds"),
    (bentuk.duration, "unit", 95, "95 minutes"),
    (bentuk.duration, "unit", 120, "2 hours"),
    (bentuk.day, "date", dt.date(2027, 5, 8), "2027-05-08"),
    (bentuk.moment, "date", dt.datetime(2027, 5, 8, 9, 5), "2027-05-08T09:05"),
])
def test_every_form_reads_back(form, kind, value, same):
    texts = every(form, value)
    assert {bacaan.read(kind, t) for t in texts} == {bacaan.read(kind, same)}


def test_a_large_wrong_size_does_not_show_by_its_digits():
    assert every(bentuk.storage, 4413000) == ["4413 TB"] and every(bentuk.memory, 9472 * 1024) == ["9472 GiB"]


@pytest.mark.parametrize("part, whole, tenths", [(1, 3, 333), (2, 3, 667), (1, 8, 125), (1, 16, 63), (5, 4, 1250), (1, 2000, 1)])
def test_tenths_round_half_up(part, whole, tenths):
    assert bentuk.tenths_of(part, whole) == tenths


def test_small_words():
    assert bentuk.listed(["a", "b", "c"]) == "a, b and c"
    assert [bentuk.plural(n, "night") for n in (1, 2)] == ["1 night", "2 nights"]
    rng = random.Random(1)
    assert "USD" not in {bentuk.other_currency(rng, "USD") for _ in range(50)}
    assert dt.date(2027, 1, 1) not in {bentuk.near_day(rng, dt.date(2027, 1, 1)) for _ in range(50)}


# --- the three answers ---

SPEC = {"phrases": {"ok": {"yes": ["true"], "no": ["false"]}},
        "shapes": {"one": {"label": "ref", "phrases": {"ok": {"yes": ["it is fine"], "no": ["it is bad"]}},
                           "sentences": ["{ref} has {n}; {ok}.", "With {n}, {ok} ({ref}).", "{n} for {ref}.", "{ref}: {ok}."]}}}
KINDS = {"ok": "yes_no", "n": "number"}
ERRORS = {"flipped": "ok", "off": "n", "nothing": "n"}


def rows(monkeypatch, count=300, **writing):
    config = copy.deepcopy(tetapan.load())
    config["data"]["writing"] |= writing
    monkeypatch.setattr(tetapan, "load", lambda: config)
    make = bentuk.maker(KINDS, ERRORS, SPEC, {"one": lambda rng: Case({"n": 5000}, {"ok": True, "n": 5000}, {"flipped": False, "off": 5001, "nothing": 5000},
                                                                     {"n": bentuk.count}, {"ref": f"r{rng.randint(1, 99)}"})})
    return [make(random.Random(n), {"id": "t", "shape": "one", "prompt": "Is 5000 fine for {ref}?"}) for n in range(count)]


def test_an_error_that_changes_nothing_is_not_used(monkeypatch):
    assert {r.error for r in rows(monkeypatch)} == {"flipped", "off"}


def test_all_three_state_the_field_of_the_error(monkeypatch):
    for row in rows(monkeypatch):
        assert all(ERRORS[row.error] in t.claims for t in (row.truth, row.chosen, row.rejected))
        assert row.prompt.startswith("Is 5000 fine for r")


def test_copies_follow_the_configured_shares(monkeypatch):
    made = rows(monkeypatch, right_copies_reference=1, wrong_copies_reference=0, record_share=0)
    assert all(r.chosen == r.truth for r in made)
    made = rows(monkeypatch, right_copies_reference=0, wrong_copies_reference=1, record_share=0)
    assert sum(r.chosen == r.truth for r in made) < 150
    for r in made:  # the wrong answer keeps the wording and the number form of the reference
        swap = {"5,001": "5,000", "5001": "5000", "it is bad": "it is fine"}
        text = r.rejected.text
        for wrong, right in swap.items():
            text = text.replace(wrong, right)
        assert text == r.truth.text


def test_records_use_the_plain_words(monkeypatch):
    made = rows(monkeypatch, record_share=1)
    assert all("ref: r" in t.text and not set(t.claims.values()) & {"it is fine", "it is bad"} for r in made for t in (r.truth, r.chosen, r.rejected))
    assert {t.text[0] + t.text[-1] for r in made for t in (r.truth,)} >= {"{}"}


def test_phrases_of_all_shapes_are_known():
    assert pasangan.all_phrases(SPEC) == {"ok": {"yes": ["true", "it is fine"], "no": ["false", "it is bad"]}}
    assert pasangan.all_phrases({}) == {}
