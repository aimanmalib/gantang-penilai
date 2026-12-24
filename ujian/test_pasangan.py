"""Every data check, one bad row or set each. A bad row is caught by its own check and by no other, so removing a check turns its test red."""
import copy
import json
import pathlib
import sys
from dataclasses import replace

import pytest

from penilai import pasangan, tetapan
from penilai.pasangan import Row, Text, row_findings, write

CONFIG = tetapan.load()
SMALL = copy.deepcopy(CONFIG)
SMALL["data"].update(pairs_min=120, test_pairs=30)
GEN = pasangan.load("stor", CONFIG, "contoh")
WORDS = {"total": "1,200 GB", "end": "11 March 2027", "copies": "12", "fits": "it fits"}
FULL = "For {copies} copies the total is {total}, so {fits}; the job ends on {end}."


def text(pattern=FULL, **change):
    return write(pattern, WORDS | change, GEN.kinds)


GOOD = Row("s01", {"each_gb": 100, "copies": 12, "disk_gb": 1500, "start": "2027-03-01", "days": 10},
           {"total": "1200 GB", "end": "2027-03-11", "copies": 12, "fits": True}, "wrong_unit",
           "A backup is 100 GB and we keep 12 copies on a disk of 1500 GB. The job starts 1 March 2027 and runs 10 days. Does it work?",
           text(), text("{total} in all, last day {end}."), text(total="1,200 TB"))

BAD_ROWS = {
    # The fact changes, the question follows, the first path does not.
    "two_paths": replace(GOOD, facts=GOOD.facts | {"days": 11}, prompt=GOOD.prompt.replace("10 days", "11 days")),
    "claims_in_text": replace(GOOD, chosen=Text("One point two terabytes in all.", {"total": "1.2 TB"})),
    "truth_right": replace(GOOD, truth=text(end="12 March 2027")),
    "chosen_right": replace(GOOD, chosen=text(copies="13")),
    "one_named_error": replace(GOOD, rejected=text(total="1,200 TB", copies="13")),
    "same_field": replace(GOOD, chosen=text("It works: {fits}.")),
    "nothing_unclaimed": replace(GOOD, rejected=text(FULL + " About 37 rooms.", total="1,200 TB")),
    "facts_in_question": replace(GOOD, prompt=GOOD.prompt.replace("10 days", "some days")),
    "reference_visible": replace(GOOD, truth=text("Backup sizes add up. " * 40 + FULL)),
}


def test_the_good_row_passes():
    assert row_findings(GOOD, GEN, CONFIG) == []


def test_every_check_has_a_bad_row():
    assert set(BAD_ROWS) == {check.__name__ for check in pasangan.ROW_CHECKS}


@pytest.mark.parametrize("name", BAD_ROWS)
def test_bad_row_is_caught_by_its_own_check_only(name):
    assert row_findings(BAD_ROWS[name], GEN, CONFIG) == [name]


@pytest.mark.parametrize("name, change", {
    "right answer in the wrong slot": {"rejected": GOOD.truth},
    "error with another name": {"error": "day_off", "chosen": text()},
    "unknown error": {"error": "typo"},
}.items())
def test_the_error_must_be_the_named_one(name, change):
    assert row_findings(replace(GOOD, **change), GEN, CONFIG) == ["one_named_error"]


@pytest.mark.parametrize("extra", [" It does not fit.", " Take 100 TB.", " It starts 1 April 2027.", " Then 31 February 2027."])
def test_unclaimed_statements(extra):
    assert row_findings(replace(GOOD, chosen=text(FULL + extra)), GEN, CONFIG) == ["nothing_unclaimed"]


def test_facts_from_the_question_may_be_repeated():
    row = replace(GOOD, chosen=text(FULL + " Each copy is 100 GB and the start is 2027-03-01."))
    assert row_findings(row, GEN, CONFIG) == []


def test_facts_behind_the_cut_do_not_count():
    """The node cuts the question; a fact after the cut is not shown to the judge."""
    late = "Please read this note about our backups first. " * 8 + GOOD.prompt
    assert row_findings(replace(GOOD, prompt=late), GEN, CONFIG) == ["facts_in_question"]


def test_the_shared_start_gets_more_pairs():
    assert pasangan.pairs_wanted("umum", CONFIG) == CONFIG["data"]["shared_start_pairs"] > pasangan.pairs_wanted("stor", CONFIG) == CONFIG["data"]["pairs_min"]
    small = copy.deepcopy(SMALL)
    small["data"].update(pairs_min=20, test_pairs=5, shared_start_pairs=40)
    assert [pasangan.build(replace(GEN, name=n), small)[2]["train"] for n in ("umum", "stor")] == [40, 20]


def test_one_changed_value_breaks_the_agreement():
    """A fact, or a value of the first path, or only its unit: the two paths disagree and the row is dropped."""
    for change in ({"total": "1200 TB"}, {"end": "2027-03-12"}, {"copies": 13}, {"fits": False}):
        assert "two_paths" in row_findings(replace(GOOD, answer=GOOD.answer | change), GEN, CONFIG)
    missing = {k: v for k, v in GOOD.answer.items() if k != "end"}
    assert "two_paths" in row_findings(replace(GOOD, answer=missing), GEN, CONFIG)
    assert "two_paths" in row_findings(GOOD, replace(GEN, second=lambda facts: GOOD.answer | {"other": 1}), CONFIG)


@pytest.mark.parametrize("text_, words, count", [
    ("12 of 12.", "12", 2), ("12.5 and 112 and 1,212", "12", 0), ("2027-01-12", "12", 0), ("12-13", "12", 0), ("total 12, then", "12", 1),
    ("$12", "$12", 1), ("it fits", "fit", 0),
])
def test_claimed_words_stand_on_their_own(text_, words, count):
    assert len(pasangan._spots(words, text_)) == count


# --- sets ---

@pytest.fixture(scope="module")
def built():
    return pasangan.build(GEN, SMALL)


def test_build_reaches_the_size_and_repeats(built):
    train, test, report = built
    assert (len(train), len(test), report["findings"]) == (120, 30, [])
    assert set(report["errors"]) == set(GEN.errors)
    assert pasangan.build(GEN, SMALL)[:2] == (train, test)
    assert pasangan.build(GEN, SMALL, seed=7)[0] != train


def reworded(rows, share):
    keep = round(len(rows) * share)
    return [r if n < keep else replace(r, chosen=r.truth) for n, r in enumerate(rows)]


BAD_SETS = {
    "pairs_min": lambda a, b: (a[:-1], b),
    "test_pairs": lambda a, b: (a, b[:-1]),
    "templates_min": lambda a, b: ([replace(r, template="s01") if r.template == "s02" else r for r in a], b),
    "test_templates_min": lambda a, b: (a, [replace(r, template="s13") if r.template == "s14" else r for r in b]),
    "shared_template": lambda a, b: (a, [replace(b[0], template="s01"), *b[1:]]),
    "shared_question": lambda a, b: (a, [replace(b[0], prompt=a[0].prompt.upper()), *b[1:]]),
    "repeated_pair": lambda a, b: ([a[12], *a[1:]], b),
    "reworded_share_min": lambda a, b: (reworded(a, 0.3), b),
}


@pytest.mark.parametrize("name", BAD_SETS)
def test_bad_set(built, name):
    assert pasangan.set_findings(*BAD_SETS[name](*built[:2]), SMALL) == [name]


def test_a_reused_question_is_dropped():
    stuck = replace(GEN, make=lambda rng, template: replace(GOOD, template=template["id"]))
    train, test, report = pasangan.build(stuck, SMALL)
    assert len(train) == len(test) == 1 and "pairs_min" in report["findings"] and report["dropped"] == {"repeated_question": report["tried"] - 2}


# --- generator files ---

@pytest.mark.parametrize("line", ["import penjana.stor", "from contoh import stor", "from .. import stor", "import importlib", "from penilai import pasangan",
                                  "__import__('x')"])
def test_second_path_may_not_reach_the_first(tmp_path, line):
    first, second = tmp_path / "first.py", tmp_path / "second.py"
    first.write_text("import random\nfrom penilai.pasangan import Row\n")
    second.write_text("import datetime\n")
    assert pasangan.path_findings(first, second) == []
    second.write_text(f"def answer(facts):\n    {line}\n")
    assert len(pasangan.path_findings(first, second)) >= 1


@pytest.mark.parametrize("line", ["from penjana.kedua import stor", "from penjana.kedua.stor import answer", "from penjana import kedua", "from .kedua import stor",
                                  "import importlib"])
def test_first_path_may_not_reach_the_second(tmp_path, line):
    first, second = tmp_path / "first.py", tmp_path / "second.py"
    first.write_text(line + "\n")
    second.write_text("")
    assert len(pasangan.path_findings(first, second)) == 1


def test_templates():
    t = GEN.templates
    assert pasangan.template_findings(t, CONFIG) == []
    assert pasangan.template_findings(t | {"train": t["train"][:11] + [t["train"][0]]}, CONFIG) == ["train: fewer than 12 different questions"]
    assert pasangan.template_findings(t | {"test": t["test"][:2]}, CONFIG) == ["test: fewer than 3 different questions"]
    same_words = {"id": "new", "prompt": t["train"][0]["prompt"].upper()}
    assert pasangan.template_findings(t | {"test": t["test"] + [same_words]}, CONFIG) == ["train and test share a template prompt"]
    assert pasangan.template_findings(t | {"test": t["test"] + [{"id": "s01", "prompt": "Other?"}]}, CONFIG) == ["train and test share a template id"]


@pytest.mark.parametrize("name, value", [("KINDS", {"total": "colour"}), ("KINDS", {"open": "yes_no"}), ("ERRORS", {"oops": "nowhere"})])
def test_load_refuses_a_bad_declaration(monkeypatch, name, value):
    monkeypatch.setattr(sys.modules["contoh.stor"], name, getattr(sys.modules["contoh.stor"], name) | value)
    with pytest.raises(pasangan.DataError):
        pasangan.load("stor", CONFIG, "contoh")


# --- command line and the kit ---

def test_command_writes_files_only_for_a_good_set(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tetapan, "load", lambda: SMALL)
    out = tmp_path / "stor"
    assert pasangan.main(["build", "stor", "--package", "contoh", "--out", str(out)]) == 0
    rows = [json.loads(line) for line in (out / "train.jsonl").read_text().splitlines()]
    assert len(rows) == 120 and set(rows[0]) == {"prompt", "truth", "chosen", "rejected", "template", "error"}
    few = copy.deepcopy(SMALL)
    few["data"]["templates_min"] = 13
    monkeypatch.setattr(pasangan, "load", lambda *a: GEN)
    monkeypatch.setattr(tetapan, "load", lambda: few)
    assert pasangan.main(["build", "stor", "--package", "contoh", "--out", str(tmp_path / "bad")]) == 1
    assert not (tmp_path / "bad").exists()


@pytest.mark.parametrize("output, code, good", [
    ("dataset gate: PASS (3 pairs)", 0, True),
    ("dataset gate: PASS (3 pairs)\n  ! a word-overlap rule is right on 97%", 0, False),
    ("dataset gate: FAIL (3 pairs)\n  x too long", 1, False),
    ("dataset gate: PASS (3 pairs)", 2, False),
    ("", 0, False),
])
def test_kit_check(tmp_path, output, code, good, capsys):
    kit = tmp_path / "kit" / "float_runtime"
    kit.mkdir(parents=True)
    (kit / "train_adapter.py").write_text("import sys\nassert sys.argv[1:4:2] == ['--intent', '--data'] and sys.argv[2] == 'HOTEL_AVAILABILITY'\n"
                                          f"print({output!r})\nsys.exit({code})\n")
    data = pathlib.Path(tmp_path / "train.jsonl")
    data.write_text("")
    assert pasangan.main(["kit", "hotel-availability", str(data), "--kit", str(kit.parent)]) == (0 if good else 1)
