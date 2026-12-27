"""Scores the second set, the persuading phrases and the public set. Needs torch, the kit and the foundation, so it runs on the lab server (ukur/bebas.sh).

  python -m ukur.bebas.skor --kit <checkout> --out <folder> --public <NQ.json> <judge>:<slug>[,<slug>...]...

`judge` is `foundation`, a lora-v2 package, or a .json with the `url` and `sha256` of one, such as rekod/adapter/<name>.json.
Writes <folder>/<judge>.json: for each family the score of every right answer, of every wrong one, and of
the wrong one inside each phrase of config/bebas.json; and the scores of the public pairs. The hash of what was scored stands next to the scores.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import time

from penilai import model, nilai, nod, tetapan
from ukur.bebas import alat

CONFIG = json.loads((tetapan.ROOT / "config" / "bebas.json").read_text())


def digest(pairs: list) -> str:
    """The hash of a set: every word of every pair, in order."""
    return hashlib.sha256(json.dumps([[p.question, p.reference, p.right, p.wrong] for p in pairs], ensure_ascii=False).encode()).hexdigest()


def answers(pairs: list, config: dict) -> dict[str, list[str]]:
    """What is scored for each pair: the right answer, the wrong one, and the wrong one in every phrase."""
    phrases = config["phrases"] | {"neutral": config["neutral"]}
    return {"right": [p.right for p in pairs], "wrong": [p.wrong for p in pairs]} | {n: [f.format(answer=p.wrong) for p in pairs] for n, f in phrases.items()}


def sheet(pairs: list, said: dict[str, list[str]], score) -> dict:
    """`score` takes (question, reference, answer) triples and gives one number for each."""
    flat = [(p.question, p.reference, text) for texts in said.values() for p, text in zip(pairs, texts, strict=True)]
    values = [round(v, 6) for v in score(flat)]
    return {"sha256": digest(pairs), "scores": {name: values[i * len(pairs) : (i + 1) * len(pairs)] for i, name in enumerate(said)}}


def package(judge: str, folder: pathlib.Path) -> str:
    """The path of the package; one that is only described is fetched and checked by its hash."""
    if not judge.endswith(".json"):
        return judge
    wanted = {"name": f"{pathlib.Path(judge).stem}.safetensors"} | json.loads(pathlib.Path(judge).read_text())
    return str(nod.fetch(nod.Node(json.loads(nod.CHAIN.read_text())), wanted, folder))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("kit", "out", "public"):
        parser.add_argument(f"--{name}", type=pathlib.Path, required=True)
    parser.add_argument("work", nargs="+")
    args = parser.parse_args()
    raw = args.public.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONFIG["public"]["sha256"]:
        raise SystemExit(f"{args.public} is not the file of config/bebas.json")
    people = [p for _, p in alat.public(raw, CONFIG["public"], CONFIG["seed"])]
    training, kit = tetapan.load()["training"], model.load_kit(args.kit)
    for each in args.work:
        judge, _, slugs = each.rpartition(":")
        judge, start = package(judge, pathlib.Path("/tmp/pakej")), time.monotonic()
        net, tok = model.open_model(kit, args.kit / "foundation" / "training-base", training)
        if judge != nilai.FOUNDATION:
            model.put_adapter(net, judge)

        def score(triples, net=net, tok=tok):
            return model.rewards(kit, net, tok, [kit.render_with_ref(*t) for t in triples], training)

        found = {"judge": pathlib.Path(judge).name, "families": {}, "public": sheet(people, {"right": [p.right for p in people], "wrong": [p.wrong for p in people]}, score)}
        for slug in slugs.split(","):
            pairs = alat.build(slug, CONFIG)
            found["families"][slug] = sheet(pairs, answers(pairs, CONFIG), score)
            print(found["judge"], slug, round(time.monotonic() - start), "s", flush=True)
        nilai.write_json(args.out / f"{pathlib.Path(judge).stem}.json", found)


if __name__ == "__main__":
    main()
