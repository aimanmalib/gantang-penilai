"""Hours of training forecast from rekod/ukuran.json, and the place and step size that follow from them.

  python3 ukur/ramal.py      prints the table; exit 1 when config/latihan.json says something else

Rule: a job goes to the lab server when it takes at most `max_hours_per_adapter` there, otherwise to the GPU. The step size is the
largest option where one family stays within that limit and all GPU work stays within `gpu_hours_total_max`; if none does, the smallest.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LAB, GPU = "lab-cpu", "kaggle-gpu"


def seconds_per_pair(measured: dict, training: dict, tokens: int) -> dict[str, float]:
    lab = next(r["s_per_pair"] for r in measured["lab_cpu"]["train"] if r["tokens"] == tokens)
    use = next(b for b in training["gpu_batches"] if tokens <= b["tokens_max"])
    gpu = next(r["s_per_pair"] for r in measured["kaggle_gpu"]["train"]
               if (r["tokens"], r["micro"], r["checkpointing"], r["precision"]) == (tokens, use["micro"], use["checkpointing"], training["gpu_precision"]))
    return {LAB: lab, GPU: gpu}


def plan(training: dict, families: int, rate: dict[str, float], pairs: int) -> dict:
    """Hours of both jobs at both places for one step size, where they go, and whether that fits."""
    hours = {job: {place: steps * pairs * s / 3600 for place, s in rate.items()}
             for job, steps in (("shared_start", training["shared_start_steps"]), ("family", training["family_steps"]))}
    limit = training["max_hours_per_adapter"]
    place = {job: LAB if h[LAB] <= limit else GPU for job, h in hours.items()}
    gpu_total = sum(hours[job][GPU] * n for job, n in (("shared_start", 1), ("family", families)) if place[job] == GPU)
    fits = hours["family"][place["family"]] <= limit and gpu_total <= training["gpu_hours_total_max"]
    return {"pairs_per_step": pairs, "hours": hours, "place": place, "gpu_total": gpu_total, "fits": fits}


def choose(training: dict, families: int, rate: dict[str, float]) -> dict:
    plans = [plan(training, families, rate, p) for p in sorted(training["pairs_per_step_options"], reverse=True)]
    return next((p for p in plans if p["fits"]), plans[-1])


def main() -> int:
    config = json.loads((ROOT / "config" / "latihan.json").read_text())
    measured = json.loads((ROOT / "rekod" / "ukuran.json").read_text())
    training, families = config["training"], len(config["families"])
    print("| Tokens | Pairs per step | Shared start, lab / GPU | One family, lab / GPU | All families, GPU | GPU total | Fits |\n|---|---|---|---|---|---|---|")
    for tokens in (r["tokens"] for r in measured["lab_cpu"]["train"]):
        rate = seconds_per_pair(measured, training, tokens)
        for pairs in training["pairs_per_step_options"]:
            p = plan(training, families, rate, pairs)
            s, f = p["hours"]["shared_start"], p["hours"]["family"]
            print(f"| {tokens} | {pairs} | {s[LAB]:.1f} h / {s[GPU]:.2f} h | {f[LAB]:.1f} h / {f[GPU]:.2f} h | {families * f[GPU]:.2f} h "
                  f"| {p['gpu_total']:.2f} h | {'yes' if p['fits'] else 'no'} |")
    best = choose(training, families, seconds_per_pair(measured, training, training["planning_tokens"]))
    print(f"\nAt {training['planning_tokens']} tokens: {best['pairs_per_step']} pairs per step, shared start on {best['place']['shared_start']}, "
          f"families on {best['place']['family']}, {best['gpu_total']:.2f} GPU hours in total.")
    batch = 30 * measured["score_seconds_per_text"] / 60
    print(f"Scoring 30 texts of {measured['score_text']['tokens']} tokens on {measured['score_text']['cpus']} CPUs: {batch:.1f} minutes.")
    same = (best["pairs_per_step"], best["place"]) == (training["pairs_per_step"], training["place"])
    print("config/latihan.json agrees" if same else "config/latihan.json DIFFERS")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
