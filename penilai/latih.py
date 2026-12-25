"""Trains the shared start and the families on it. Runs as it is inside a GPU kernel (kaggle/kernel.py), or on any machine with the kit.

  python -m penilai.latih pack <out.pyz>                                 one file with the code, the generators and the configuration
  python <out.pyz> run <slug>... [--shared-steps N] [--family-steps N] [--fresh]   in the kernel: env KIT, BASE, KELUAR, HAD_SAAT and, to go on with an earlier run, MASUK
  python -m penilai.latih part <slug> ...                                one training, started by `run`

`run` trains the shared start on one GPU while another one scores the foundation on every family; then it trains the families, one on each GPU.
A family on which the foundation is already good enough is skipped. Every part leaves a folder:

  <slug>/step-000300/   the last checkpoint: `adapter` (what the export reads), `state.pt`, `progress.json`
  <slug>/run.json       what was trained on what; `finished` is false when time ran out, and the checkpoint can still be exported or continued
  <slug>/base.json, <slug>/scores.json   the foundation's and the adapter's scores on the held-out pairs
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import pathlib
import queue
import random
import shutil
import subprocess
import sys
import time
import zipfile
from concurrent import futures

from penilai import model, nilai, pasangan, tetapan

PACKED = ("penilai/*.py", "penjana/**/*.py", "penjana/**/*.yaml", "config/latihan.json", "config/unit.json", "teras/set-intent.json")
STARTER = '''"""Unpacks this archive and runs penilai.latih from there: the code reads its own files, which an archive does not allow."""
import os, sys, tempfile, zipfile
if __name__ == "__main__":
    folder = tempfile.mkdtemp()
    zipfile.ZipFile(sys.argv[0]).extractall(folder)
    os.chdir(folder)
    os.execv(sys.executable, [sys.executable, "-m", "penilai.latih", *sys.argv[1:]])
'''


class RunError(RuntimeError):
    """The run cannot start or go on; nothing was overwritten."""


# --- one training, without torch: which pairs in which step, when to save, when to stop ---

@dataclasses.dataclass(frozen=True)
class Plan:
    steps: int
    per_step: int
    seed: int
    save_every: int
    identity: dict  # what the result depends on; a checkpoint of another identity is refused


def rate(step: int, steps: int, warmup_share: float) -> float:
    """Share of the learning rate: up during the warm-up, then down to zero in a straight line, as in the kit."""
    warm = int(steps * warmup_share)
    return (step + 1) / (warm + 1) if step < warm else max(0.0, (steps - step) / max(1, steps - warm))


def batch(count: int, step: int, plan: Plan) -> list[int]:
    """Rows of one step. Every pass over the data has its own order, which follows from the seed alone."""
    out = []
    for position in range(step * plan.per_step, (step + 1) * plan.per_step):
        turn, at = divmod(position, count)
        if not out or at == 0:
            order = list(range(count))
            random.Random(f"{plan.seed}:{turn}").shuffle(order)
        out.append(order[at])
    return out


def checkpoint(folder: pathlib.Path) -> pathlib.Path | None:
    """The newest complete checkpoint. An interrupted save keeps its `.part` name and is never read."""
    return max((p for p in folder.glob("step-*") if not p.name.endswith(".part")), default=None)


def save(learner, folder: pathlib.Path, progress: dict) -> None:
    final = folder / f"step-{progress['step']:06d}"
    if final.exists():
        return
    draft = final.with_name(final.name + ".part")
    shutil.rmtree(draft, ignore_errors=True)
    draft.mkdir(parents=True)
    learner.save(draft)
    (draft / "progress.json").write_text(json.dumps(progress, indent=1) + "\n")
    draft.rename(final)
    for old in folder.glob("step-*"):
        if old != final:
            shutil.rmtree(old)


def train(learner, pairs: list, plan: Plan, folder: pathlib.Path, until: float, clock=time.time) -> dict:
    """Runs the plan from the last checkpoint to the end or to `until`. Every step depends only on its number and the weights before it."""
    progress = {"step": 0, "seconds": 0.0, "losses": [], "identity": plan.identity}
    last = checkpoint(folder)
    if last is not None:
        progress = json.loads((last / "progress.json").read_text())
        if progress["identity"] != plan.identity:
            changed = sorted(k for k in plan.identity.keys() | progress["identity"].keys() if plan.identity.get(k) != progress["identity"].get(k))
            raise RunError(f"{last}: belongs to another run ({', '.join(changed)} differ)")
        learner.load(last)
    began, before, recent = clock(), progress["seconds"], []
    for step in range(progress["step"], plan.steps):
        if clock() >= until:
            break
        loss = learner.step(step, [pairs[i] for i in batch(len(pairs), step, plan)])
        if not math.isfinite(loss):
            raise RunError(f"step {step}: the loss is {loss}")
        recent.append(loss)
        progress |= {"step": step + 1, "seconds": round(before + clock() - began, 1)}
        if (step + 1) % plan.save_every == 0 or step + 1 == plan.steps:
            progress["losses"] = [*progress["losses"], round(sum(recent) / len(recent), 4)]
            recent = []
            save(learner, folder, progress)
            print(folder.name, f"step {step + 1}/{plan.steps} loss {progress['losses'][-1]} after {progress['seconds']:.0f} s", flush=True)
    if progress["step"]:
        save(learner, folder, progress)
    return progress | {"steps": plan.steps, "finished": progress["step"] == plan.steps}


def micro_batch(longest: int, training: dict, gpu: bool) -> tuple[int, bool]:
    """Pairs in one forward pass, and whether to trade time for memory. On a CPU one pair at a time, with checkpointing."""
    if not gpu:
        return 1, True
    fits = next((b for b in training["gpu_batches"] if longest <= b["tokens_max"]), None)
    if fits is None:
        raise RunError(f"a text of {longest} tokens is longer than every entry of training.gpu_batches")
    return fits["micro"], bool(fits["checkpointing"])


def file_sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def part(slug: str, out: pathlib.Path, kit_folder: pathlib.Path, base: pathlib.Path, start: pathlib.Path | None, steps: int, until: float) -> dict:
    """Builds the pairs, trains, scores the held-out pairs (families only) and writes run.json."""
    config, kit, folder = tetapan.load(), model.load_kit(kit_folder), out / slug
    training = config["training"]
    rows, held_out, report = pasangan.build(pasangan.load(slug, config), config)
    if report["findings"]:
        raise RunError(f"{slug}: the pairs break a rule: {report['findings']}")
    pairs, device = model.as_pairs(kit, rows), model.device_name()
    tok = kit.load_foundation_tokenizer(base)
    longest = max(map(len, model.tokens(tok, [t for p in pairs for t in model.texts(kit, p)], training["max_tokens"])))
    micro, checkpointing = micro_batch(longest, training, device != "cpu")
    per_step = training["pairs_per_step"] if device != "cpu" else training["cpu_fallback_pairs_per_step"]
    settings = {k: training[k] for k in ("lora_rank", "lora_alpha", "learning_rate", "weight_decay", "dropout", "warmup_share", "clip_norm", "max_tokens")}
    identity = settings | {"slug": slug, "steps": steps, "pairs_per_step": per_step, "pairs": len(pairs), "pairs_sha256": nilai.digest(rows), "seed": training["seed"],
                           "kit": config["kit"]["commit"], "foundation": config["kit"]["foundation_sha256"],
                           "start": file_sha256(start / "adapter" / "adapter_model.safetensors") if start else nilai.FOUNDATION}
    net, tok = model.open_model(kit, base, training, checkpointing)
    if start:
        model.put_adapter(net, start / "adapter")
    learner = model.Learner(kit, net, tok, training, micro, lambda step: rate(step, steps, training["warmup_share"]))
    plan = Plan(steps, per_step, training["seed"], training["checkpoint_steps"], identity)
    result = train(learner, pairs, plan, folder, min(until, time.time() + training["max_hours_per_adapter"] * 3600)) | {"device": device, "longest_text_tokens": longest}
    nilai.write_json(folder / "run.json", result)
    if slug != tetapan.SHARED and result["step"]:
        found = nilai.sheet(f"{slug}@{result['step']}", held_out, model.score(kit, net, tok, model.as_pairs(kit, held_out), training))
        nilai.write_json(folder / "scores.json", found)
    return result


# --- all trainings of one session ---

def take_over(earlier: pathlib.Path | None, out: pathlib.Path, fresh: bool = False) -> list[str]:
    """Copies the parts of an earlier run, so that this one goes on with them and its output is complete again. `fresh`: only the shared start."""
    if earlier is None:
        return []
    found = sorted(p.parent for p in earlier.glob("*/run.json"))
    found += sorted(p for p in earlier.iterdir() if p.is_dir() and p not in found and checkpoint(p))
    if fresh:
        found = [p for p in found if p.name == tetapan.SHARED]
    if not found:
        raise RunError(f"{earlier}: no earlier run to go on with")
    for folder in found:
        shutil.copytree(folder, out / folder.name, dirs_exist_ok=True)
    return [f.name for f in found]


def good_enough(folder: pathlib.Path, config: dict) -> bool:
    sheet = json.loads((folder / "base.json").read_text())
    return nilai.accuracy(sheet) >= config["gate"]["skip_if_base_at_least"]


def session(slugs: list[str], out: pathlib.Path, gpus: list[int], until: float, start_job, config: dict, clock=time.time) -> dict:
    """Runs every part and returns its state. `start_job(gpu, words)` runs one process and returns its exit code; a failed family stops nobody else."""
    free: queue.Queue = queue.Queue()
    for gpu in gpus:
        free.put(gpu)

    def job(*words) -> int:
        gpu = free.get()
        try:
            return start_job(gpu, [str(w) for w in words])
        finally:
            free.put(gpu)

    def state(slug: str, code: int) -> str:
        path = out / slug / "run.json"
        if code or not path.exists():
            return f"failed: exit code {code}"
        return "finished" if json.loads(path.read_text())["finished"] else "out of time"

    def family(slug: str) -> str:
        if clock() >= until:
            return "not started: out of time"
        return state(slug, job("part", slug, "--start", checkpoint(out / tetapan.SHARED), "--until", until))

    states = {}
    with futures.ThreadPoolExecutor(len(gpus)) as pool:
        shared = pool.submit(job, "part", tetapan.SHARED, "--until", until)
        missing = [s for s in slugs if not (out / s / "base.json").exists()]
        base = pool.submit(job, "base", *missing) if missing else None
        states[tetapan.SHARED] = state(tetapan.SHARED, shared.result())
        if base is not None and base.result():
            print("the foundation could not be scored; no family is skipped", flush=True)
        if states[tetapan.SHARED] != "finished":
            return states | {s: "waits for the shared start" for s in slugs}
        skipped = [s for s in slugs if (out / s / "base.json").exists() and good_enough(out / s, config)]
        states |= {s: "skipped: the foundation is already good enough" for s in skipped}
        left = [s for s in slugs if s not in skipped]
        states |= zip(left, pool.map(family, left), strict=True)
    return states


def count_gpus() -> list[int]:
    try:
        listed = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return list(range(sum(line.startswith("GPU ") for line in listed.splitlines())))


def run(args: argparse.Namespace) -> int:
    config, out = tetapan.load(), pathlib.Path(os.environ["KELUAR"])
    until = time.time() + float(os.environ["HAD_SAAT"]) - config["training"]["reserve_seconds"]
    for slug in args.slugs:
        tetapan.family_name(config, slug)
        pasangan.load(slug, config)
    print("taken over:", take_over(pathlib.Path(os.environ["MASUK"]) if os.environ.get("MASUK") else None, out, args.fresh), flush=True)
    steps = {True: args.shared_steps or config["training"]["shared_start_steps"], False: args.family_steps or config["training"]["family_steps"]}
    places = ["--kit", os.environ["KIT"], "--base", os.environ["BASE"], "--out", str(out)]

    def start_job(gpu, words) -> int:
        what, *rest = words
        if what == "base":
            command = ["penilai.nilai", "score", nilai.FOUNDATION, *rest, *places, "--as", "base"]
        else:
            command = ["penilai.latih", "part", *rest, *places, "--steps", str(steps[rest[0] == tetapan.SHARED])]
        env = dict(os.environ) if gpu is None else dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu))
        return subprocess.run([sys.executable, "-m", *command], cwd=tetapan.ROOT, env=env).returncode

    states = session(args.slugs, out, count_gpus() or [None], until, start_job, config)
    nilai.write_json(out / "session.json", {"parts": states})
    print(json.dumps(states, indent=1), flush=True)
    # A kernel that ends with an error cannot be read by the next one, so an unfinished session still ends well when it left something to go on with.
    return 0 if checkpoint(out / tetapan.SHARED) else 1


def pack(target: pathlib.Path) -> int:
    """The same files always give the same archive."""
    files = sorted({p for pattern in PACKED for p in tetapan.ROOT.glob(pattern)})
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in [("__main__.py", STARTER.encode()), *((str(p.relative_to(tetapan.ROOT)), p.read_bytes()) for p in files)]:
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    print(f"{target}: {len(files)} files, {target.stat().st_size} bytes")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pack").add_argument("target", type=pathlib.Path)
    every = sub.add_parser("run")
    every.add_argument("slugs", nargs="+")
    every.add_argument("--shared-steps", type=int, help="shorter, to try the whole chain")
    every.add_argument("--family-steps", type=int)
    every.add_argument("--fresh", action="store_true", help="train the families from the shared start again, for example on repaired data")
    one = sub.add_parser("part")
    one.add_argument("slug")
    for name in ("kit", "base", "out"):
        one.add_argument(f"--{name}", type=pathlib.Path, required=True)
    one.add_argument("--start", type=pathlib.Path, help="checkpoint to start from; the foundation when missing")
    one.add_argument("--steps", type=int, required=True)
    one.add_argument("--until", type=float, required=True, help="seconds since 1970: no step starts after this")
    args = parser.parse_args(argv)
    if args.command == "pack":
        return pack(args.target)
    if args.command == "run":
        return run(args)
    result = part(args.slug, args.out, args.kit, args.base, args.start, args.steps, args.until)
    print(json.dumps({k: v for k, v in result.items() if k != "identity"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
