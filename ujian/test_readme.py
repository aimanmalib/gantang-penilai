"""The figures of the README, in both languages, are the figures of the records."""
import json
import re

import pytest
import yaml
from palsu import record

from skrip import gambar, readme, tanya, ulang

pytestmark = pytest.mark.usefixtures("records_of_the_repository")
FOUND = ulang.records()
SAID = {"won": "active", "lost": "rejected", "technical": "rejected", "ended": "deregistered"}


def judged(outcome, status=None):
    decision = {"status": status or SAID[outcome], "outcome": outcome, "reason": "", "read_at": "2026-12-30T01:02:03+00:00"}
    return record(registration_id=2100, decision=decision)


@pytest.mark.parametrize("name", readme.FILES)
def test_the_file_says_what_the_records_say(name):
    text = (readme.ROOT / name).read_text()
    assert readme.filled(text, FOUND, readme.FILES[name]) == text, "run: uv run python skrip/readme.py"


@pytest.mark.parametrize("name", readme.FILES)
def test_every_adapter_has_its_row(name):
    text = (readme.ROOT / name).read_text()
    for _, r in FOUND:
        [row] = [line for line in text.splitlines() if f"[{r['registration_id']}]" in line]
        assert f"`{r['family']}`" in row and f"{r['gate']['accuracy']:.1%}" in row and f"{readme.opponent_share(r):.1%}" in row


@pytest.mark.parametrize("outcome, word", [("won", "active"), ("lost", "lost"), ("technical", "refused, technical"), ("ended", "withdrawn")])
def test_a_decision_is_called_what_it_is(outcome, word):
    found = [("hotel-availability", judged(outcome))]
    assert readme.table(found, "en").splitlines()[2].endswith(f"| {word} |") and f"1 {word}." in readme.headline(found, "en")


def test_an_adapter_that_was_replaced_is_not_called_active():
    assert readme.state(judged("won", "superseded")) == "superseded"


@pytest.mark.parametrize("language, won, idle", [("en", "1 won and were replaced later", "None is active now."),
                                                 ("ms", "1 menang, kemudian digantikan", "Tiada yang aktif sekarang.")])
def test_the_first_line_says_when_no_adapter_is_active(language, won, idle):
    replaced, lost, active = (("hotel-availability", judged(*said)) for said in (("won", "superseded"), ("lost",), ("won",)))
    line = readme.headline([replaced, lost], language)
    assert won in line and idle in line
    assert idle not in readme.headline([replaced, active], language) and idle not in readme.headline([lost], language)


def test_no_decision_is_pending():
    assert readme.state(record(registration_id=2100)) == readme.state(record(registration_id=2100, decision={"status": "pending", "outcome": None})) == "pending"


def test_the_time_of_the_last_change_is_shown_in_both_languages():
    found = [("hotel-availability", judged("won"))]
    assert "30 December 2026, 01:02 UTC" in readme.table(found, "en") and "30 Disember 2026, 01:02 UTC" in readme.table(found, "ms")


def active(**families):
    found = [("hotel-availability", record(registration_id=2100)), ("fraud-detection", record("fraud-detection", registration_id=2101, opponent="registration-7.safetensors"))]
    entries = {"hotel-availability": {"opponent": "foundation"}, "fraud-detection": {"opponent": "registration-7.safetensors"}}
    return [readme.rivals(found, language, {"read_at": "2026-12-30T01:02:03+00:00", "families": families}, entries) for language in ("en", "ms")]


def test_an_active_adapter_that_was_not_measured_is_named():
    en, ms = active(HOTEL_AVAILABILITY=8, FRAUD_DETECTION=7)
    assert "foundation on 1 of 2 families" in en and "30 December 2026, 01:02 UTC" in en and "active on 2: `HOTEL_AVAILABILITY` (8), `FRAUD_DETECTION` (7)." in en
    assert en.endswith("has not measured against `HOTEL_AVAILABILITY` (8).") and ms.endswith("belum mengukur `HOTEL_AVAILABILITY` (8).")


def test_all_active_adapters_measured_and_our_own_is_no_rival():
    en, _ = active(HOTEL_AVAILABILITY=2100, FRAUD_DETECTION=7)
    assert "active on 1: `FRAUD_DETECTION` (7). The second test measures against each of them." in en and "2100" not in en
    assert active(HOTEL_AVAILABILITY=2100, FRAUD_DETECTION=None)[0].endswith("no adapter of anyone else was active on these families.")


def test_the_shorter_list_of_measured_and_unmeasured_adapters_is_named():
    slugs = ("hotel-availability", "fraud-detection", "agent-task")
    found = [(slug, record(slug, registration_id=2100 + i)) for i, slug in enumerate(slugs)]
    reading = {"read_at": "2026-12-30T01:02:03+00:00", "families": {r["family"]: i + 6 for i, (_, r) in enumerate(found)}}
    entries = {slug: {"opponent": "foundation"} for slug in slugs}
    assert readme.rivals(found, "en", reading, entries).endswith("(8). The second test has not measured any of them.")
    entries["fraud-detection"]["opponent"] = "registration-7.safetensors"
    assert readme.rivals(found, "en", reading, entries).endswith("the second test has measured only `FRAUD_DETECTION` (7).")
    assert readme.rivals(found, "ms", reading, entries).endswith("ujian kedua hanya mengukur `FRAUD_DETECTION` (7).")


def test_both_languages_have_every_word():
    for name, words in readme.WORDS.items():
        if name not in ("note", "mistakes", "phrases"):
            assert set(words) == {"en", "ms"}, name
    assert set(readme.WORDS["states"]["en"]) == set(readme.WORDS["states"]["ms"])


def test_every_file_that_is_linked_exists():
    for name in ("README.md", "README.ms.md", "THIRD_PARTY.md", "CONTRIBUTING.md", "SECURITY.md"):
        text = (readme.ROOT / name).read_text()
        for target in re.findall(r"""(?:\]\(|(?:href|src)=")([^)"#]+)""", text):
            assert "://" in target or (readme.ROOT / target).exists(), f"{name}: {target}"


def test_the_ci_workflow_does_what_the_readme_says():
    flow = yaml.load((readme.ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
    assert "push" in flow["on"] and "workflow_dispatch" in flow["on"]
    assert {job["if"] for job in flow["jobs"].values()} == {"${{ !github.event.repository.private }}"}
    commands = [step.get("run") for job in flow["jobs"].values() for step in job["steps"]]
    assert "bash scripts/gate.sh" in commands and "bash scripts/gate-go.sh" in commands
    for name, public in (("README.md", "while this repository is public"), ("README.ms.md", "selagi repo ini awam")):
        said = [line for line in (readme.ROOT / name).read_text().splitlines() if "(.github/workflows/ci.yml)" in line]
        assert len(said) == 1 and public in said[0], name


def test_the_commands_of_the_pictures_stand_in_the_readme():
    text = (readme.ROOT / "README.md").read_text()
    for name, command in gambar.COMMANDS.items():
        assert command in text, name
        assert name in gambar.WITHOUT_TEXT or (gambar.IMAGES / f"{name}.txt").read_text().startswith(f"$ {command}\n"), name


def test_the_picture_of_the_repeated_test_shows_the_records_of_today():
    shown = (gambar.IMAGES / "repeat-the-test.txt").read_text()
    for slug, r in FOUND:
        assert re.search(rf"{slug}-v{r['version']} .*{readme.opponent_share(r):.1%} .*{r['gate']['accuracy']:.1%}  {r['gate']['probability']:.4f}  the same", shown), slug


def test_the_chart_has_a_row_for_every_adapter():
    assert gambar.chart().count('r="6.5"') == len(FOUND) + 1  # and one in the legend


# --- skrip/tanya.py ---

class Tok:
    def encode(self, text):
        self.ids = [len(text)]
        return self


def test_question_and_reference_are_cut_as_the_node_cuts_them():
    text = tanya.text("1" * 500, "2" * 800, "3" * 900, ulang.tetapan.load())
    assert (text.count("1"), text.count("2"), text.count("3")) == (400, 700, 900)


def test_the_right_answer_goes_first():
    pair = {"question": "?", "reference": "7", "right": "7", "wrong": "999"}
    first, second = tanya.request(pair, Tok(), ulang.tetapan.load())["batch"]
    assert second["tokens"][0] - first["tokens"][0] == 2


def test_a_tie_is_not_a_preference_for_the_right_answer():
    assert "WRONG" in tanya.said("x", [1.0, 1.0]) and "WRONG" not in tanya.said("x", [1.1, 1.0])


def test_the_example_request_is_a_batch_of_two():
    batch = json.loads((readme.ROOT / "docs/examples/hotel-availability.json").read_text())["batch"]
    assert len(batch) == 2 and all(item["tokens"][0] == 1 and item["tokens"][-1] == 2 for item in batch)


def test_a_refused_text_ends_with_the_words_of_the_server(monkeypatch):
    monkeypatch.setattr(tanya.skor_sama, "fetch", lambda *_: {"results": [{"error": "bad item: no tokens"}]})
    with pytest.raises(SystemExit, match="no tokens"):
        tanya.score("x", {})
