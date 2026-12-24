"""Asks a scoring endpoint for the same texts, and compares what two endpoints answered.

  python3 skor_sama.py ask <out.json> <name>=<url> [<name>=<url> ...]      all endpoints are asked at the same time
  python3 skor_sama.py same <a.json> <b.json> [...]                         exit 1 unless every score has the same bits
"""
from __future__ import annotations

import concurrent.futures
import json
import pathlib
import sys
import time
import urllib.request

LENGTHS = (24, 150, 512, 512)


def text(length: int, step: int) -> list[int]:
    return [1] + [(i * step) % 9000 + 300 for i in range(length - 2)] + [2]


def ask(url: str) -> dict:
    batch = [{"tokens": text(n, 37 + i)} for i, n in enumerate(LENGTHS)]
    start = time.monotonic()
    request = urllib.request.Request(url, json.dumps({"batch": batch, "adapter_hash": "ask"}).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=1500) as reply:
        got = json.load(reply)
    return {"bits": [r["score"] for r in got["results"]], "adapter_hash": got["adapter_hash"], "seconds": round(time.monotonic() - start, 1)}


def differences(answers: list[dict]) -> list[str]:
    first, *others = answers
    wrong = [] if first and others else ["nothing to compare"]
    for n, other in enumerate(others, 2):
        if other.keys() != first.keys():
            wrong.append(f"file {n} names other adapters")
            continue
        wrong += [f"file {n}: {name} differs in {field}" for name in first for field in ("bits", "adapter_hash") if other[name][field] != first[name][field]]
    if len({tuple(a["bits"]) for a in first.values()}) != len(first):
        wrong.append("two adapters gave the same scores, so this says nothing about keeping them apart")
    return wrong


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    if what == "ask":
        urls = dict(pair.split("=", 1) for pair in rest[1:])
        with concurrent.futures.ThreadPoolExecutor(len(urls)) as pool:
            answers = dict(zip(urls, pool.map(ask, urls.values()), strict=True))
        pathlib.Path(rest[0]).write_text(json.dumps(answers, indent=1))
        print(json.dumps(answers))
    elif what == "same":
        wrong = differences([json.loads(pathlib.Path(p).read_text()) for p in rest])
        sys.exit("\n".join(wrong) or print("same bits"))
