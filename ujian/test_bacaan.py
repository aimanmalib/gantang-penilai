"""Reading values back out of a text."""
from fractions import Fraction

import pytest

from penilai import bacaan
from penilai.bacaan import Unreadable, read


@pytest.mark.parametrize("kind, a, b", [
    ("number", "1,234.50", "1234.5"), ("number", 12, "12"), ("number", "-3", "−3"),
    ("unit", "1 h 30 min", "90 minutes"), ("unit", "2 hours and 5 minutes", "125 min"), ("unit", "1.5 TB", "1,500 GB"),
    ("unit", "$12.50", "12.5 USD"), ("unit", "RM 40", "40 ringgit"), ("unit", "12%", "12 percent"),
    ("date", "2027-03-01", "1 March 2027"), ("date", "Mar 1, 2027", "2027-03-01"), ("date", "1 March 2027 at 09:05", "2027-03-01T09:05"),
])
def test_same_value(kind, a, b):
    assert read(kind, a) == read(kind, b)


@pytest.mark.parametrize("kind, a, b", [
    ("unit", "40 GB", "40 TB"), ("unit", "40 GB", "40 GiB"), ("unit", "40 USD", "40 EUR"), ("unit", "1 h 30 min", "1 h 3 min"),
    ("number", "3", "-3"), ("date", "2027-03-01", "2027-01-03"), ("date", "2027-03-01", "2027-03-01T00:00"),
])
def test_different_value(kind, a, b):
    assert read(kind, a) != read(kind, b)


@pytest.mark.parametrize("kind, text", [
    ("number", "about 3"), ("number", "3 GB"), ("number", True), ("number", 0.1), ("number", "12,34"), ("unit", "40"), ("unit", "40 GB or 3 h"), ("unit", "40 GB 3 h"),
    ("unit", "40 GBX"), ("date", "31 February 2027"), ("date", "2027-13-01"), ("date", "March 2027"), ("yes_no", "perhaps"), ("yes_no", "yes and no"),
])
def test_unreadable(kind, text):
    with pytest.raises(Unreadable):
        read(kind, text, {"yes": ["yes"], "no": ["no"]})


def test_the_longest_phrase_wins():
    phrases = {"yes": ["available"], "no": ["not available", "unavailable"]}
    assert bacaan.find_phrases("Rooms are Not Available.", phrases) == {False}
    assert bacaan.find_phrases("unavailable", phrases) == {False}
    assert bacaan.find_phrases("Available on Monday, not available on Tuesday", phrases) == {True, False}
    assert bacaan.find_phrases("it fits only in part", {"yes": ["it fits"], "no": ["it fits only in part"]}) == {False}


def test_finders():
    assert bacaan.find_numbers("on 2027-01-12, 1,500 of 3") == {Fraction(n) for n in (2027, 1, 12, 1500, 3)}
    assert bacaan.find_dates("from 12 Jan 2027 14:30") == {"2027-01-12T14:30", "2027-01-12"}
    assert bacaan.find_quantities("$5 and 5 GB, then 7 rooms") == {("usd", Fraction(5)), ("bytes", Fraction(5 * 10**9))}
