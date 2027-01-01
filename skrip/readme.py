"""Writes every figure about the adapters into README.md, README.ms.md and docs/EVALUATION.md from rekod/, so that no figure is typed.

  uv run python skrip/readme.py           writes the blocks between <!-- figures:NAME --> and <!-- /figures -->
  uv run python skrip/readme.py --check   exit 1 when a file does not say what the records say

Run it after `python -m penilai.pantau catat`. The words are in config/readme.json; everything outside the blocks is written by hand.
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "skrip")]
import ulang  # noqa: E402

from penilai import bebas, nilai, tetapan  # noqa: E402

WORDS = json.loads((ROOT / "config" / "readme.json").read_text())
FILES = {"README.md": "en", "README.ms.md": "ms", "docs/EVALUATION.md": "en"}
BLOCK = re.compile(r"(<!-- figures:(\w+) -->\n).*?(<!-- /figures -->)", re.S)
NODE = "https://devnode.telegraphprotocol.com/api/wasm/"


def state(record: dict) -> str:
    """The key of the word for what the node said. Only won adapters are ever called active."""
    said = record["decision"] or {}
    return "superseded" if said.get("status") == "superseded" else said.get("outcome") or "pending"


def opponent_share(record: dict) -> float:
    return record["gate"].get("active_accuracy", record["gate"]["base_accuracy"])


def opponent(record: dict, language: str) -> str:
    name = record["opponent"]
    return WORDS["foundation"][language] if name == nilai.FOUNDATION else WORDS["active"][language].format(id=re.search(r"\d+", name)[0])


def moment(when: str, language: str) -> str:
    at = dt.datetime.fromisoformat(when).astimezone(dt.UTC)
    return f"{at.day} {WORDS['months'][language][at.month - 1]} {at:%Y, %H:%M}"


def rivals(found: list, language: str, reading: dict | None = None, entries: dict | None = None) -> str:
    """Whom the adapters met at the gate, who is active at the node now, and which of those the second test has not measured."""
    reading, entries = reading or json.loads((tetapan.RECORDS.parent / "juara.json").read_text()), entries or bebas.load()
    words, own = WORDS["rivals"][language], {r["registration_id"] for _, r in found}
    slugs = {r["family"]: slug for slug, r in found}
    others = {name: number for name, number in reading["families"].items() if number and number not in own}
    unmeasured = [name for name, number in others.items() if entries[slugs[name]]["opponent"] != f"registration-{number}.safetensors"]

    def named(names) -> str:
        return ", ".join(f"`{n}` ({others[n]})" for n in names)
    said = [words["gate"].format(n=sum(r["opponent"] == nilai.FOUNDATION for _, r in found), count=len(found)),
            words["active" if others else "none"].format(when=moment(reading["read_at"], language), n=len(others), named=named(others))]
    if others:
        measured = [name for name in others if name not in unmeasured]
        if not unmeasured:
            said.append(words["measured"])
        elif not measured:
            said.append(words["none_measured"])
        else:  # the shorter list is named
            few = len(measured) < len(unmeasured)
            said.append(words["few_measured" if few else "unmeasured"].format(named=named(measured if few else unmeasured)))
    return " ".join(said)


def contest(found: list, language: str, rounds: dict | None = None) -> str:
    """What the node measured in its hidden rounds, next to what the local test had promised."""
    rounds = rounds or json.loads((tetapan.RECORDS.parent / "pertandingan.json").read_text())["registrations"]
    words, sums, lines = WORDS["contest"][language], Counter(), []
    for _, r in found:
        entry = rounds.get(str(r["registration_id"]))
        if not entry:
            continue
        played, public, cells = entry["round"], entry["public_pairs"], [words["no_round"], "", "", ""]
        sums.update(judged=1, won=entry["outcome"] == "won")
        if played:
            right = f"{played['right']} / {played['pairs']}" + (f" ({words['stopped']})" if played["stopped_early"] else "")
            cells = [opponent(played, language), right, f"{played['opponent_right']} / {played['opponent_pairs']}", str(played["tie_breaks"])]
            if played["opponent"] == nilai.FOUNDATION:
                sums.update(rounds=1, right=played["opponent_right"], pairs=played["opponent_pairs"], local=r["gate"]["base_accuracy"])
        elif public:
            cells[0] = words["public"].format(**public)
        lines.append(f"| `{r['family']}` | " + " | ".join(cells) + f" | {WORDS['states'][language][state(r)]} |")
    said = words["said"].format(judged=sums["judged"], count=len(found), won=sums["won"], expected=f"{sum(r['gate']['probability'] for _, r in found):.1f}")
    if sums["rounds"]:
        said += " " + words["foundation"].format(rounds=sums["rounds"], right=sums["right"], pairs=sums["pairs"], share=f"{sums['right'] / sums['pairs']:.1%}",
                                                 local=f"{sums['local'] / sums['rounds']:.1%}")
    return "\n".join([said, "", words["table"], "|---|---|--:|--:|--:|---|", *lines])


def headline(found: list, language: str) -> str:
    states = Counter(state(r) for _, r in found)
    theirs, ours = [opponent_share(r) for _, r in found], [r["gate"]["accuracy"] for _, r in found]
    words = WORDS["states"][language] | {"superseded": WORDS["headline_superseded"][language]}  # no legend stands next to this line
    named = ", ".join(f"{states[k]} {word}" for k, word in words.items() if states[k])
    idle = "" if states["won"] or not states["superseded"] else " " + WORDS["headline_none_active"][language]
    return WORDS["headline"][language].format(count=len(found), states=named, none_active=idle, low=f"{min(theirs):.1%}", high=f"{max(theirs):.1%}",
                                              own_low=f"{min(ours):.1%}", own_high=f"{max(ours):.1%}")


def table(found: list, language: str) -> str:
    head = WORDS["table"][language]
    lines = [head, "|---|---|---|---|--:|--:|--:|---|"]
    for _, r in found:
        lines.append(f"| `{r['family']}` | [{r['registration_id']}]({NODE}{r['registration_id']}) | {r['version']} | {opponent(r, language)} | {opponent_share(r):.1%} "
                     f"| {r['gate']['accuracy']:.1%} | {r['gate']['probability']:.4f} | {WORDS['states'][language][state(r)]} |")
    if read := [r["decision"]["read_at"] for _, r in found if r["decision"]]:
        lines += ["", WORDS["read"][language].format(when=moment(max(read), language))]
    return "\n".join(lines)


def mistakes(found: list, language: str) -> str:
    """Every held-out pair that an adapter still puts in the wrong order, by its number (skrip/tanya.py --pair) and the slip in the wrong answer."""
    config, lines, sums = tetapan.load(), [WORDS["mistakes"]["table"], "|---|--:|--:|---|"], Counter()
    for slug, record in found:
        kept, rows = ulang.sheets(slug, record), ulang.held_out(slug, config)
        ours, theirs = nilai.won(kept["adapter"]), nilai.won(kept.get("active", kept["foundation"]))
        wrong = [i for i, right in enumerate(ours) if not right]
        sums.update(pairs=len(rows), theirs=theirs.count(False), missed=len(wrong), broken=sum(theirs[i] for i in wrong))
        named = ", ".join(f"{i} `{rows[i].error}`" for i in wrong) or WORDS["mistakes"]["none"]
        lines.append(f"| `{record['family']}` | {theirs.count(False)} | {len(wrong)} | {named} |")
    totals = WORDS["mistakes"]["totals"].format(pairs=f"{sums['pairs']:,}", fixed_and_missed=sums["theirs"], missed=sums["missed"], broken=sums["broken"],
                                                both=sums["missed"] - sums["broken"])
    return "\n".join([totals, "", *lines])


def span(values: list[float], language: str) -> str:
    low, high = f"{min(values):.1%}", f"{max(values):.1%}"
    return low if low == high else WORDS["lead"][language]["span"].format(low=low, high=high)


def second(_, language: str, entries: dict | None = None) -> str:
    """The independent test in words; every adapter that is behind its opponent is named."""
    entries = entries or bebas.load()
    every, sides, sums = entries.values(), ("ours", "theirs"), Counter()
    for e in every:
        sums.update(pairs=e["pairs"], tries=e["tries"])
        for who in sides:
            sums.update({who: e[who]["right"], f"{who}_turned": bebas.persuaded(e, who)})
    lead = {slug: e["ours"]["right"] - e["theirs"]["right"] for slug, e in entries.items()}
    groups = {"ahead": [s for s, n in lead.items() if n > 0], "level": [s for s, n in lead.items() if n == 0], "behind": [s for s, n in lead.items() if n < 0]}
    said = [WORDS["lead"][language][name].format(n=len(some), count=len(entries), named=", ".join(f"`{s}`" for s in some))
            for name, some in groups.items() if some or name == "ahead"]
    ours, theirs = (span([e[who]["public_right"] / e["public_pairs"] for e in every], language) for who in sides)
    likely = sum(e["probability"] > 0.5 for e in every)
    return WORDS["second"][language].format(
        pairs=sums["pairs"], tries=f"{sums['tries']:,}", ours=f"{sums['ours'] / sums['pairs']:.1%}", theirs=f"{sums['theirs'] / sums['pairs']:.1%}", lead=", ".join(said),
        ours_turned=sums["ours_turned"], theirs_turned=sums["theirs_turned"], likely=likely, unlikely=len(entries) - likely,
        public=max(e["public_pairs"] for e in every), public_theirs=theirs, public_ours=ours)


def independent(_, language: str, entries: dict | None = None) -> str:
    families = {f["slug"]: f["name"] for f in tetapan.load()["families"]}
    lines = [WORDS["independent"][language], "|---|---|--:|--:|--:|--:|--:|--:|"]
    for slug, e in (entries or bebas.load()).items():
        share = [f"{e[who]['right'] / e['pairs']:.1%}" for who in ("theirs", "ours")] + [f"{e['probability']:.4f}"]
        share += [f"{bebas.persuaded(e, who)} / {e['tries']}" for who in ("theirs", "ours")]
        share.append(", ".join(f"{e[who]['public_right'] / e['public_pairs']:.0%}" for who in ("theirs", "ours")))
        lines.append(f"| `{families[slug]}` | {opponent(e, language)} | " + " | ".join(share) + " |")
    return "\n".join(lines)


def phrases(_, language: str) -> str:
    """How often each sentence turned a decision, over all families."""
    config, entries = json.loads((ROOT / "config" / "bebas.json").read_text()), bebas.load().values()
    lines = [WORDS["phrases"]["table"], "|---|--:|--:|"]
    for name, form in config["phrases"].items():
        turned = [sum(e[who]["persuaded"][name] for e in entries) for who in ("theirs", "ours")]
        lines.append(f"| \"{form.replace('{answer}', '').strip()}\" | {turned[0]} | {turned[1]} |")
    neutral = [sum(e[who]["neutral"] for e in entries) for who in ("theirs", "ours")]
    return "\n".join([*lines, f"| \"{config['neutral'].replace('{answer}', '').strip()}\" ({WORDS['phrases']['neutral']}) | {neutral[0]} | {neutral[1]} |"])


BLOCKS = {"headline": headline, "table": table, "contest": contest, "rivals": rivals, "mistakes": mistakes, "second": second, "independent": independent, "phrases": phrases}


def filled(text: str, found: list, language: str) -> str:
    return BLOCK.sub(lambda m: f"{m[1]}{BLOCKS[m[2]](found, language)}\n{m[3]}", text)


def main(argv: list[str]) -> int:
    found, stale = ulang.records(), []
    for name, language in FILES.items():
        path = ROOT / name
        now = path.read_text()
        new = filled(now, found, language)
        if new != now:
            stale.append(name)
            if argv != ["--check"]:
                path.write_text(new)
    print("not what the records say:" if argv == ["--check"] and stale else "written:", ", ".join(stale) or "nothing, every figure is right")
    return int(argv == ["--check"] and bool(stale))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
