"""Repeats the independent test from what is in this repository. No model, GPU or network.

  uv run python skrip/bebas.py                          builds the second set again, checks its hashes and computes rekod/bebas.json from the kept scores
  uv run python skrip/bebas.py --public <NQ.json>       checks the public pairs too; the file is named in config/bebas.json and is not kept here
  uv run python skrip/bebas.py --collect <folder>...    copies the score files of ukur/bebas.sh to rekod/bebas/ and writes rekod/bebas.json

Exit 1 when anything differs from the record.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from penilai import bebas, nilai, tetapan  # noqa: E402
from ukur.bebas import alat, skor  # noqa: E402

KEPT = ROOT / "rekod" / "bebas"


def slugs() -> list[str]:
    return [f["slug"] for f in tetapan.load()["families"]]


def sheets(folder: pathlib.Path = KEPT) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))}


def sides(slug: str, found: dict[str, dict]) -> tuple[dict, dict]:
    """The sheet of our adapter, and the one of its opponent: another adapter when one was scored on the family, else the foundation."""
    ours = [n for n, s in found.items() if n.startswith(f"{slug}-v") and slug in s["families"]]
    rivals = [n for n, s in found.items() if n not in ours and n != nilai.FOUNDATION and slug in s["families"]]
    if len(ours) != 1 or len(rivals) > 1:
        raise SystemExit(f"{slug}: {len(ours)} sheets of our adapter and {len(rivals)} of other adapters")
    return found[ours[0]], found[rivals[0] if rivals else nilai.FOUNDATION]


def summary(found: dict[str, dict]) -> dict[str, dict]:
    rule = tetapan.load()["gate"]
    return {slug: bebas.family(slug, *sides(slug, found), skor.CONFIG, rule) for slug in slugs()}


def merged(parts: list[dict]) -> dict:
    """One sheet for each judge, also when its families were scored in several runs. What was scored twice must have come out the same."""
    first, *others = parts
    for other in others:
        limit = tetapan.load()["gate"]["engine_tolerance"]
        for name, values in first["public"]["scores"].items():
            if first["public"]["sha256"] != other["public"]["sha256"] or max(abs(a - b) for a, b in zip(values, other["public"]["scores"][name], strict=True)) > limit:
                raise SystemExit(f"{first['judge']}: two runs gave different scores for the public set")
        first = first | {"families": first["families"] | other["families"]}
    return first


def keep(sheet: dict, path: pathlib.Path) -> None:
    """One line for each list of scores, so that a change can be read."""
    def block(part: dict) -> str:
        lines = ",\n".join(f'   "{n}": {json.dumps(v, separators=(",", ":"))}' for n, v in part["scores"].items())
        return f'{{"sha256": "{part["sha256"]}", "scores": {{\n{lines}}}}}'
    families = ",\n".join(f'  "{slug}": {block(sheet["families"][slug])}' for slug in slugs() if slug in sheet["families"])
    path.write_text(f'{{"judge": "{sheet["judge"]}",\n "public": {block(sheet["public"])},\n "families": {{\n{families}}}}}\n')


def collect(folders: list[pathlib.Path]) -> None:
    parts: dict[str, list[dict]] = {}
    for folder in folders:
        for name, sheet in sheets(folder).items():
            parts.setdefault(name, []).append(sheet)
    KEPT.mkdir(exist_ok=True)
    for name, some in parts.items():
        keep(merged(some), KEPT / f"{name}.json")
    bebas.write(bebas.SUMMARY, summary(sheets()))


def differences(found: dict[str, dict], record: dict[str, dict]) -> list[str]:
    out = [f"{slug}: the code builds other pairs than the ones that were scored" for slug in slugs()
           if skor.digest(alat.build(slug, skor.CONFIG)) != record[slug]["pairs_sha256"]]
    return out + [f"{slug}: the scores do not give what the record says" for slug, entry in summary(found).items() if entry != record[slug]]


def main(argv: list[str]) -> int:
    if argv[:1] == ["--collect"]:
        collect([pathlib.Path(a) for a in argv[1:]])
    record = bebas.load()
    wrong = differences(sheets(), record)
    if argv[:1] == ["--public"]:
        raw = pathlib.Path(argv[1]).read_bytes()
        if skor.digest([p for _, p in alat.public(raw, skor.CONFIG["public"], skor.CONFIG["seed"])]) != next(iter(record.values()))["public_sha256"]:
            wrong.append("the public file gives other pairs than the ones that were scored")
    print(f"{'':<26}{'second set':^22}{'talked round':^22}{'public set':^22}\n{'family':<26}" + f"{'opponent':>11}{'adapter':>11}" * 3)
    for slug, e in record.items():
        cells = [(e[who]["right"] / e["pairs"], bebas.persuaded(e, who) / e["tries"], e[who]["public_right"] / e["public_pairs"]) for who in ("theirs", "ours")]
        print(f"{slug:<26}" + "".join(f"{value:>11.1%}" for pair in zip(*cells, strict=True) for value in pair))
    print("\n" + ("\n".join(wrong) if wrong else "Every pair of the second set was built again and every figure is the same."))
    return int(bool(wrong))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
