"""Repeats the local test of every registered adapter from what is in this repository. No model, GPU or network.

  uv run python skrip/ulang.py [<slug>...]                    all adapters, or the ones named
  uv run python skrip/ulang.py --collect <session output>...  copies the scores of finished training sessions to rekod/skor/

For each adapter: the 300 held-out pairs are built again from their generator, their digest must be the one the scores were made for,
and the shares and the chance of winning are computed again from the scores. Exit 1 when anything differs from rekod/adapter/.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from penilai import nilai, pasangan, tetapan  # noqa: E402

WORKERS = 4
SCORES = ROOT / "rekod" / "skor"
SHEETS = {"adapter": "scores.json", "foundation": "base.json", "active": "active.json"}  # name in rekod/skor -> file of a session


def records(slugs=()) -> list[tuple[str, dict]]:
    """(slug, record) of every registered adapter in the order of the registrations."""
    found = [(p.stem.rpartition("-v")[0], json.loads(p.read_text())) for p in tetapan.RECORDS.glob("*.json")]
    if unknown := set(slugs) - {s for s, _ in found}:
        raise SystemExit(f"no record of {', '.join(sorted(unknown))}; there are: {', '.join(sorted(s for s, _ in found))}")
    return sorted(((s, r) for s, r in found if r["registration_id"] and (not slugs or s in slugs)), key=lambda f: f[1]["registration_id"])


def scores_file(slug: str, record: dict) -> pathlib.Path:
    return SCORES / f"{slug}-v{record['version']}.json"


def sheets(slug: str, record: dict) -> dict:
    """The score sheets of one adapter, as `penilai.nilai` made them."""
    kept = json.loads(scores_file(slug, record).read_text())
    return {name: {"judge": j["judge"], "pairs_sha256": kept["pairs_sha256"], "scores": j["scores"]} for name, j in kept["judges"].items()}


def held_out(slug: str, config: dict) -> list:
    """The 300 test pairs. A row depends only on its own number, so the training pairs are not built with them; the digest shows that nothing is lost."""
    return pasangan.build(pasangan.load(slug, config), config | {"data": config["data"] | {"pairs_min": 1}})[1]


def differences(slug: str, record: dict, kept: dict, rows: list, config: dict) -> list[str]:
    """What does not agree with the record when the test is done again."""
    found = [] if nilai.digest(rows) == kept["adapter"]["pairs_sha256"] else ["the generator builds other pairs than the ones that were scored"]
    if ("active" in kept) != (record["opponent"] != nilai.FOUNDATION):
        found.append("the scores and the record name different opponents")
    again = nilai.gate(kept["adapter"], kept["foundation"], config, kept.get("active"))
    found += [f"{part} is {again['gate'].get(part)}, the record says {said}" for part, said in record["gate"].items() if again["gate"].get(part) != said]
    if again["verdict"] != record["verdict"]:
        found.append(f"the verdict is {again['verdict']!r}, the record says {record['verdict']!r}")
    return found


def collect(folders: list[pathlib.Path]) -> None:
    for slug, record in records():
        judges, digests = {}, set()
        for name, file in SHEETS.items():
            for path in [f / slug / file for f in folders if (f / slug / file).exists()]:
                sheet = json.loads(path.read_text())
                judges[name] = {"judge": sheet["judge"], "scores": sheet["scores"]}
                digests.add(sheet["pairs_sha256"])
        if len(digests) != 1:
            raise SystemExit(f"{slug}: scores of {len(digests)} different sets of pairs")
        lines = [f'"{n}": {{"judge": {json.dumps(j["judge"])}, "scores": {json.dumps(j["scores"], separators=(",", ":"))}}}' for n, j in judges.items()]
        SCORES.mkdir(exist_ok=True)
        scores_file(slug, record).write_text(f'{{"pairs_sha256": "{digests.pop()}",\n "judges": {{\n  ' + ",\n  ".join(lines) + "}}\n")


def line(slug: str, record: dict) -> tuple[str, bool]:
    """One adapter tested again: its row of the table, and whether it agrees with its record."""
    config, kept = tetapan.load(), sheets(slug, record)
    rows = held_out(slug, config)
    found, other = differences(slug, record, kept, rows, config), kept.get("active", kept["foundation"])
    return (f"{slug + '-v' + str(record['version']):<29}{len(rows):>6}{nilai.accuracy(other):>10.1%}{nilai.accuracy(kept['adapter']):>9.1%}"
            f"{record['gate']['probability']:>8.4f}  {'; '.join(found) or 'the same'}"), not found


def main(argv: list[str]) -> int:
    if argv[:1] == ["--collect"]:
        collect([pathlib.Path(a) for a in argv[1:]])
        return 0
    chosen, wrong = records(argv), 0
    print(f"{'adapter':<29}{'pairs':>6}{'opponent':>10}{'adapter':>9}{'chance':>8}  against the record")
    with concurrent.futures.ProcessPoolExecutor(min(WORKERS, len(chosen), os.cpu_count() or 1)) as pool:
        for text, same in pool.map(line, *zip(*chosen, strict=True)):
            wrong += not same
            print(text, flush=True)
    print("\nThe share of pairs in the right order, and the chance of winning by 2 or more of 30.")
    print(f"{wrong} differ from their records." if wrong else "Every pair was built again and every figure is the same.")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
