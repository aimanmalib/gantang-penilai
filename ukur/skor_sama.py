"""Asks a scoring endpoint for the same texts, and compares what two endpoints answered.

  python3 skor_sama.py ask <out.json> <name>=<url> [<name>=<url> ...]      all endpoints are asked at the same time
  python3 skor_sama.py same <a.json> <b.json> [...]                         exit 1 unless every score has the same bits
  python3 skor_sama.py live <https://host>                                  exit 1 unless the server scores two short texts, twice the same
  python3 skor_sama.py burst <texts> <endpoint> [<endpoint> ...]            one batch of 512-token texts to each endpoint at the same moment;
                                                                            exit 1 unless every one is answered in full within the node's 30 minutes
"""
from __future__ import annotations

import concurrent.futures
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

LENGTHS = (24, 150, 512, 512)
NODE_SECONDS = 1800


def text(length: int, step: int) -> list[int]:
    return [1] + [(i * step) % 9000 + 300 for i in range(length - 2)] + [2]


def fetch(url: str, body: dict | None = None, timeout: float = NODE_SECONDS) -> dict:
    request = urllib.request.Request(url, body and json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "gantang/0.1"})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return json.load(reply)


def ask(url: str, lengths=LENGTHS, timeout: float = NODE_SECONDS) -> dict:
    batch = [{"tokens": text(n, 37 + i)} for i, n in enumerate(lengths)]
    start = time.monotonic()
    got = fetch(url, {"batch": batch, "adapter_hash": "ask"}, timeout)
    return {"bits": [r["score"] for r in got["results"]], "adapter_hash": got["adapter_hash"], "seconds": round(time.monotonic() - start, 1)}


def burst(texts: int, urls: list[str], ask_one=ask) -> list[dict]:
    """One batch for each endpoint, all sent at the same moment. A refusal is a result, not a crash."""
    def one(url: str) -> dict:
        start = time.monotonic()
        try:
            answer = ask_one(url, (512,) * texts)
            got = {"status": 200, "scored": sum(isinstance(b, int) for b in answer["bits"]), "bits": answer["bits"]}
        except urllib.error.HTTPError as e:
            got = {"status": e.code}
        except (OSError, ValueError, KeyError) as e:
            got = {"status": type(e).__name__}
        return {"url": url, **got, "seconds": round(time.monotonic() - start, 1)}

    with concurrent.futures.ThreadPoolExecutor(len(urls)) as pool:
        return list(pool.map(one, urls))


def unanswered(texts: int, results: list[dict]) -> list[str]:
    return [f"{r['url']}: {r['status']} after {r['seconds']} s" for r in results
            if r["status"] != 200 or r["scored"] != texts or r["seconds"] >= NODE_SECONDS]


def faults(health: dict, foundation: str, ask_one) -> list[str]:
    """What is wrong with a running server. `ask_one` scores two short texts at a path."""
    wrong = [] if health["foundation_hash"] == foundation else [f"foundation {health['foundation_hash']} is not the pinned one"]
    wrong += [f"{name} was refused: {why}" for name, why in health["refused"].items()]
    if not health["adapters"]:
        return [*wrong, "no adapter is loaded"]
    chosen = health["adapters"][0]
    first, again = ask_one(chosen["score"]), ask_one(chosen["score"])
    if len(first["bits"]) != 2 or first["bits"] != again["bits"]:
        wrong.append(f"{chosen['score']} answered {first['bits']}, then {again['bits']}")
    return wrong


def live(host: str) -> list[str]:
    pinned = json.loads((pathlib.Path(__file__).resolve().parent.parent / "config" / "latihan.json").read_text())["kit"]["foundation_sha256"]
    try:
        return faults(fetch(f"{host}/skor/healthz", timeout=25), pinned, lambda path: ask(host + path, (12, 24), 120))
    except (OSError, ValueError, KeyError) as e:
        return [f"{host}: {type(e).__name__} {e}"]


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
    elif what == "live":
        sys.exit("\n".join(live(rest[0])) or print("scores twice the same"))
    elif what == "burst":
        results = burst(int(rest[0]), rest[1:])
        print(json.dumps(results))
        sys.exit("\n".join(unanswered(int(rest[0]), results)) or None)
