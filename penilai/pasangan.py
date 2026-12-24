"""Training pairs computed by code, and the checks every pair and every data set must pass.

  python -m penilai.pasangan build <slug> --out data-besar/<slug>          writes train.jsonl, test.jsonl and report.json
  python -m penilai.pasangan kit <slug> <train.jsonl> --kit <checkout>     the kit's own data check (needs numpy in --python)

A generator is three files:
  penjana/<module>.py            KINDS {field: kind}, ERRORS {name: field it makes wrong}, make(rng, template) -> Row   (first path)
  penjana/kedua/<module>.py      answer(facts) -> {field: value}, standard library only                                (second path)
  penjana/templat/<module>.yaml  train, test: lists of templates with `id` and `prompt`; phrases: {yes/no field: {yes: [...], no: [...]}},
                                 at the top and in each of the `shapes` (see penilai/bentuk.py)

Each answer text carries its claims: the field and the exact words that state it. The checks read those words back, so a text cannot say
one thing while the record says another, and a number, quantity, date or yes/no phrase that is neither claimed nor in the question drops the row.
"""
from __future__ import annotations

import argparse
import ast
import dataclasses
import importlib
import json
import pathlib
import random
import re
import string
import subprocess
import sys
from collections import Counter
from collections.abc import Callable

import yaml

from penilai import bacaan, tetapan


class DataError(RuntimeError):
    """The generator or its output breaks a rule; nothing is written."""


@dataclasses.dataclass(frozen=True)
class Text:
    text: str
    claims: dict[str, str]  # field -> the words that state it


@dataclasses.dataclass(frozen=True)
class Row:
    template: str
    facts: dict             # what the question gives; the second path sees only this
    answer: dict            # field -> value, from the first path
    error: str              # name of the single error in `rejected`
    prompt: str
    truth: Text
    chosen: Text
    rejected: Text


@dataclasses.dataclass(frozen=True)
class Generator:
    name: str
    kinds: dict[str, str]
    errors: dict[str, str]
    make: Callable[[random.Random, dict], Row]
    second: Callable[[dict], dict]
    phrases: dict
    templates: dict[str, list[dict]]


def write(pattern: str, words: dict[str, str], fields) -> Text:
    """Fill `{name}` slots; every slot that is an answer field becomes a claim."""
    names = {name for _, name, _, _ in string.Formatter().parse(pattern) if name}
    return Text(pattern.format_map(words), {n: str(words[n]) for n in sorted(names) if n in fields})


# --- one row ---

def _stated(text: Text, gen: Generator) -> dict:
    """field -> value for every claim that can be read."""
    out = {}
    for field, words in text.claims.items():
        try:
            out[field] = bacaan.read(gen.kinds[field], words, gen.phrases.get(field))
        except (bacaan.Unreadable, KeyError):
            pass
    return out


def _answer(gen: Generator, values: dict) -> dict:
    return {f: bacaan.read(gen.kinds[f], v, gen.phrases.get(f)) for f, v in values.items()}


def _wrong(text: Text, row: Row, gen: Generator) -> set[str]:
    right = _answer(gen, row.answer)
    return {f for f, value in _stated(text, gen).items() if value != right.get(f)}


def _spots(words: str, text: str) -> list[int]:
    """Where `words` stand on their own: not inside a longer word, number or date."""
    out, at = [], text.find(words)
    while at >= 0:
        before, after = text[at - 1:at], text[at + len(words):at + len(words) + 2]
        inside = before.isalnum() or before in tuple("_.,-") or after[:1].isalnum() or after[:1] == "_" or (after[:1] in tuple(".,-") and after[1:].isdigit())
        if not inside:
            out.append(at)
        at = text.find(words, at + 1)
    return out


def _without(text: str, words: str) -> str:
    for at in reversed(_spots(words, text)):
        text = text[:at] + " ; " + text[at + len(words):]
    return text


def _texts(row: Row) -> tuple[Text, Text, Text]:
    return row.truth, row.chosen, row.rejected


def two_paths(row: Row, gen: Generator, config: dict) -> bool:
    second = gen.second(json.loads(json.dumps(row.facts)))
    return bool(row.answer) and set(row.answer) == set(second) <= set(gen.kinds) and _answer(gen, row.answer) == _answer(gen, second)


def claims_in_text(row: Row, gen: Generator, config: dict) -> bool:
    return all(t.claims and len(_stated(t, gen)) == len(t.claims) and all(_spots(w, t.text) for w in t.claims.values()) for t in _texts(row))


def truth_right(row: Row, gen: Generator, config: dict) -> bool:
    return not _wrong(row.truth, row, gen)


def chosen_right(row: Row, gen: Generator, config: dict) -> bool:
    return not _wrong(row.chosen, row, gen)


def one_named_error(row: Row, gen: Generator, config: dict) -> bool:
    return row.error in gen.errors and _wrong(row.rejected, row, gen) == {gen.errors[row.error]}


def same_field(row: Row, gen: Generator, config: dict) -> bool:
    """The reference and the right answer both state the value the wrong answer gets wrong."""
    field = gen.errors.get(row.error)
    return field is None or (field in row.truth.claims and field in row.chosen.claims)


def nothing_unclaimed(row: Row, gen: Generator, config: dict) -> bool:
    for text in _texts(row):
        claimed = _stated(text, gen)
        for field, phrases in gen.phrases.items():
            if bacaan.find_phrases(text.text, phrases) - {claimed.get(field)}:
                return False
        rest = text.text
        for words in sorted(text.claims.values(), key=len, reverse=True):
            rest = _without(rest, words)
        if bacaan.find_dates(rest) - bacaan.find_dates(row.prompt) or bacaan.find_quantities(rest) - bacaan.find_quantities(row.prompt):
            return False
        if bacaan.find_numbers(bacaan.DATE.sub(" ; ", rest)) - bacaan.find_numbers(row.prompt):
            return False
    return True


def facts_in_question(row: Row, gen: Generator, config: dict) -> bool:
    """The part of the question the node shows holds every number, date and word the second path computes from."""
    seen = row.prompt[:config["data"]["question_chars"]]
    numbers, dates, prompt = bacaan.find_numbers(seen), bacaan.find_dates(seen), seen.lower()

    def shown(value) -> bool:
        if isinstance(value, dict):
            return all(shown(v) for v in value.values())
        if isinstance(value, list):
            return all(shown(v) for v in value)
        if value is None or isinstance(value, bool):
            return True
        if isinstance(value, str) and bacaan.DATE.fullmatch(value):
            return bacaan.read("date", value) in dates
        if isinstance(value, int) or re.fullmatch(bacaan.SIGN + bacaan.NUMBER, str(value)):
            return abs(bacaan.read("number", value)) in numbers
        return str(value).lower() in prompt

    return shown(json.loads(json.dumps(row.facts)))


def reference_visible(row: Row, gen: Generator, config: dict) -> bool:
    """The node cuts the reference; the values must stand before the cut."""
    seen = row.truth.text[:config["data"]["reference_chars"]]
    return all(_spots(w, seen) or not _spots(w, row.truth.text) for w in row.truth.claims.values())


ROW_CHECKS = (two_paths, claims_in_text, truth_right, chosen_right, one_named_error, same_field, nothing_unclaimed, facts_in_question, reference_visible)


def row_findings(row: Row, gen: Generator, config: dict) -> list[str]:
    """Names of the checks the row fails; empty means the row may be used."""
    found = []
    for check in ROW_CHECKS:
        try:
            good = check(row, gen, config)
        except bacaan.Unreadable:
            good = False
        if not good:
            found.append(check.__name__)
    return found


# --- a whole set ---

def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def set_findings(train: list[Row], test: list[Row], config: dict) -> list[str]:
    rule = config["data"]
    used = [{r.template for r in rows} for rows in (train, test)]
    rows = train + test
    pairs = {(_plain(r.prompt), _plain(r.chosen.text), _plain(r.rejected.text)) for r in rows}
    reworded = [sum(_plain(r.chosen.text) != _plain(r.truth.text) for r in part) / max(1, len(part)) for part in (train, test)]
    checks = {
        "pairs_min": len(train) >= rule["pairs_min"],
        "test_pairs": len(test) >= rule["test_pairs"],
        "templates_min": len(used[0]) >= rule["templates_min"],
        "test_templates_min": len(used[1]) >= rule["test_templates_min"],
        "shared_template": not used[0] & used[1],
        "shared_question": not {_plain(r.prompt) for r in train} & {_plain(r.prompt) for r in test},
        "repeated_pair": len(pairs) == len(rows),
        "reworded_share_min": min(reworded) >= rule["reworded_share_min"],
    }
    return [name for name, good in checks.items() if not good]


# --- the generator itself ---

def _imports(path: pathlib.Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            found |= {"." * node.level + (node.module or "")} | {f"{'.' * node.level}{node.module or ''}.{a.name}" for a in node.names}
        elif isinstance(node, ast.Name) and node.id == "__import__":
            found.add("importlib")
    return found


def path_findings(first: pathlib.Path, second: pathlib.Path) -> list[str]:
    """Neither path may reach the other: the second uses the standard library only, the first does not name the second."""
    outside = {i.split(".")[0] for i in _imports(second)} - (set(sys.stdlib_module_names) - {"importlib", "runpy"})
    found = [f"{second.name}: the second path imports {name or 'a neighbour'}" for name in sorted(outside)]
    if any("kedua" in i.split(".") or i.startswith("importlib") for i in _imports(first)):
        found.append(f"{first.name}: the first path imports the second")
    return found


def template_findings(templates: dict[str, list[dict]], config: dict) -> list[str]:
    rule, found = config["data"], []
    for key, least in (("train", rule["templates_min"]), ("test", rule["test_templates_min"])):
        if len({_plain(t["prompt"]) for t in templates[key]}) < least:
            found.append(f"{key}: fewer than {least} different questions")
    for part in ("id", "prompt"):
        if {_plain(t[part]) for t in templates["train"]} & {_plain(t[part]) for t in templates["test"]}:
            found.append(f"train and test share a template {part}")
    return found


def all_phrases(spec: dict) -> dict:
    """The yes/no words of the whole generator: the checks must know every phrase of every shape."""
    out: dict = {}
    for part in (spec, *(spec.get("shapes") or {}).values()):
        for field, sides in (part.get("phrases") or {}).items():
            known = out.setdefault(field, {"yes": [], "no": []})
            for side in known:
                known[side] += [p for p in sides[side] if p not in known[side]]
    return out


def pairs_wanted(slug: str, config: dict) -> int:
    """Training pairs to build: the shared start sees many more steps than a family, so it gets more pairs."""
    return config["data"]["shared_start_pairs" if slug == tetapan.SHARED else "pairs_min"]


def load(slug: str, config: dict, package: str = "penjana") -> Generator:
    module = slug.replace("-", "_")
    first = importlib.import_module(f"{package}.{module}")
    second = importlib.import_module(f"{package}.kedua.{module}")
    here = pathlib.Path(first.__file__).parent
    spec = yaml.safe_load((here / "templat" / f"{module}.yaml").read_text())
    templates = {key: spec[key] for key in ("train", "test")}
    phrases = all_phrases(spec)
    found = path_findings(pathlib.Path(first.__file__), pathlib.Path(second.__file__)) + template_findings(templates, config)
    found += [f"{f}: kind {k} is not allowed" for f, k in first.KINDS.items() if k not in config["data"]["value_kinds"]]
    found += [f"{f}: yes/no field without phrases" for f, k in first.KINDS.items() if k == "yes_no" and f not in phrases]
    found += [f"error {name} names the unknown field {f}" for name, f in first.ERRORS.items() if f not in first.KINDS]
    if found:
        raise DataError("; ".join(found))
    return Generator(slug, first.KINDS, first.ERRORS, first.make, second.answer, phrases, templates)


def build(gen: Generator, config: dict, seed: int | None = None) -> tuple[list[Row], list[Row], dict]:
    """Train rows, test rows and a report. The same seed gives the same rows."""
    rule = config["data"]
    seed = rule["seed"] if seed is None else seed
    out, dropped, tried = {}, Counter(), 0
    for split, wanted in (("train", pairs_wanted(gen.name, config)), ("test", rule["test_pairs"])):
        rows, seen, templates = [], set(), gen.templates[split]
        for n in range(wanted * rule["attempts_factor"]):
            if len(rows) == wanted:
                break
            row = gen.make(random.Random(f"{seed}:{gen.name}:{split}:{n}"), templates[n % len(templates)])
            tried += 1
            found = row_findings(row, gen, config)
            if not found and _plain(row.prompt) in seen:
                found = ["repeated_question"]
            dropped.update(found[:1])
            if not found:
                seen.add(_plain(row.prompt))
                rows.append(row)
        out[split] = rows
    train, test = out["train"], out["test"]
    report = {"slug": gen.name, "seed": seed, "tried": tried, "dropped": dict(dropped), "train": len(train), "test": len(test),
              "errors": dict(Counter(r.error for r in train + test)), "findings": set_findings(train, test, config)}
    return train, test, report


def as_json(row: Row) -> str:
    return json.dumps({"prompt": row.prompt, "truth": row.truth.text, "chosen": row.chosen.text, "rejected": row.rejected.text,
                       "template": row.template, "error": row.error}, ensure_ascii=False)


def kit_findings(intent: str, data: pathlib.Path, kit: pathlib.Path, python: str) -> tuple[list[str], str]:
    """The kit's data check, run outside this environment. Its warnings count as failures here."""
    run = subprocess.run([python, "-m", "float_runtime.train_adapter", "--intent", intent, "--data", str(data.resolve()), "--check-data"],
                         cwd=kit, capture_output=True, text=True, timeout=600)
    lines = run.stdout.splitlines()
    found = [line.strip()[2:] for line in lines if line.startswith(("  x ", "  ! "))]
    if run.returncode or not any(line.startswith("dataset gate: PASS") for line in lines):
        found.append(f"exit code {run.returncode}: {run.stderr.strip()[-300:]}")
    return found, run.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and check training pairs.")
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("slug")
    b.add_argument("--out", type=pathlib.Path, required=True)
    b.add_argument("--seed", type=int)
    b.add_argument("--package", default="penjana")
    k = sub.add_parser("kit")
    k.add_argument("slug")
    k.add_argument("data", type=pathlib.Path)
    k.add_argument("--kit", type=pathlib.Path, required=True)
    k.add_argument("--python", default=sys.executable)
    args = parser.parse_args(argv)
    config = tetapan.load()
    if args.command == "kit":
        found, output = kit_findings(args.slug.upper().replace("-", "_"), args.data, args.kit, args.python)
        print(output + "\n".join(f"REFUSED {f}" for f in found))
        return 1 if found else 0
    train, test, report = build(load(args.slug, config, args.package), config, args.seed)
    print(json.dumps(report, indent=1))
    if report["findings"]:
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("test", test)):
        (args.out / f"{name}.jsonl").write_text("".join(as_json(r) + "\n" for r in rows))
    (args.out / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
