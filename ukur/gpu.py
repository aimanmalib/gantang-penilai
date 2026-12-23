"""Seconds per training pair and per scored text on a GPU. Payload for kaggle/kernel.py (env KIT, BASE, KELUAR, HAD_SAAT).

A pair is the right and the wrong text, forward and backward. `micro` is the number of pairs in one forward pass. Each case runs
once to warm up and then REPEATS times; the median is reported. The last part repeats one case on every GPU at the same time.
"""
import json
import os
import pathlib
import statistics
import subprocess
import sys
import time

sys.path.insert(0, os.environ["KIT"])
import torch  # noqa: E402
from float_runtime import train_adapter as kit  # noqa: E402

REPEATS = 5
SENTENCE = "The hotel has rooms on 14 March for 320.00 EUR per night, checked at 09:00 UTC, total for three nights is 960.00 EUR. "
START, LIMIT = time.time(), float(os.environ["HAD_SAAT"])
# precision, gradient checkpointing, pairs per forward pass, sentence repeats (2, 5, 14 = about 133, 261, 512 tokens)
TRAIN = [("fp16", 0, m, k) for m in (4, 8, 1) for k in (2, 5, 14)] + [("fp16", 0, 16, 2), ("fp16", 0, 16, 5), ("fp16", 1, 4, 5), ("fp16", 1, 8, 14),
                                                                     ("bf16", 0, 4, 5)]
SCORE = [(16, 2), (16, 5), (16, 14)]


def pair(k):
    return kit._pair("Is the hotel free on 14 March for 3 nights, and what does it cost?", SENTENCE * k + "Yes.", SENTENCE * k + "No, 330.00.", 0.0,
                     SENTENCE * max(1, k // 2))


def timed(step):
    took = []
    for _ in range(REPEATS + 1):
        torch.cuda.synchronize()
        a = time.time()
        step()
        torch.cuda.synchronize()
        took.append(time.time() - a)
    return statistics.median(took[1:])


class Bench:
    def __init__(self):
        self.model, tok = kit.build_model(os.environ["BASE"], kit.Hyperparams(grad_checkpointing=False))
        self.model.cuda().train()
        self.collate = kit.PairCollator(tok, 512)
        self.params = [p for p in self.model.parameters() if p.requires_grad]
        self.optim = torch.optim.AdamW(self.params, lr=1e-4)

    def batch(self, micro, k):
        return {name: x.cuda() for name, x in self.collate([pair(k)] * micro).items()}

    def train(self, precision, checkpointing, micro, k):
        if checkpointing:
            self.model.gradient_checkpointing_enable()
            self.model.enable_input_require_grads()
        else:
            self.model.gradient_checkpointing_disable()
        dtype = {"fp16": torch.float16, "bf16": torch.bfloat16}[precision]
        scaler, b = torch.amp.GradScaler("cuda", enabled=precision == "fp16"), self.batch(micro, k)
        torch.cuda.reset_peak_memory_stats()

        def step():
            with torch.autocast("cuda", dtype=dtype):
                good = kit._reward(self.model, b["chosen_input_ids"], b["chosen_attention_mask"])
                bad = kit._reward(self.model, b["rejected_input_ids"], b["rejected_attention_mask"])
                loss = kit.bt_loss(good, bad, b["margin"])
            scaler.scale(loss).backward()
            scaler.step(self.optim)
            scaler.update()
            self.optim.zero_grad(set_to_none=True)

        row = {"precision": precision, "checkpointing": checkpointing, "micro": micro, "tokens": b["chosen_input_ids"].shape[1]}
        try:
            row["s_per_pair"] = round(timed(step) / micro, 4)
            row["memory_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 1)
        except torch.cuda.OutOfMemoryError:
            row["out_of_memory"] = True
            self.optim.zero_grad(set_to_none=True)
        torch.cuda.empty_cache()
        return row

    def score(self, micro, k):
        b = self.batch(micro, k)
        self.model.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            took = timed(lambda: kit._reward(self.model, b["chosen_input_ids"], b["chosen_attention_mask"]))
        self.model.train()
        return {"micro": micro, "tokens": b["chosen_input_ids"].shape[1], "s_per_text": round(took / micro, 4)}


def main():
    bench = Bench()
    if sys.argv[1:] == ["satu"]:
        print(json.dumps(bench.train("fp16", 0, 4, 5)))
        return
    out = {"gpu": torch.cuda.get_device_name(0), "gpus": torch.cuda.device_count(), "torch": torch.__version__, "load_s": round(time.time() - START, 1),
           "train": [], "score": [], "together": []}
    target = pathlib.Path(os.environ["KELUAR"]) / "gpu.json"

    def keep():
        target.write_text(json.dumps(out, indent=1))

    for part, cases, measure in (("train", TRAIN, bench.train), ("score", SCORE, bench.score)):
        for case in cases:
            if time.time() - START > LIMIT * 0.6:
                out["cut_short"] = True
                break
            out[part].append(measure(*case))
            print(out[part][-1], flush=True)
            keep()
    del bench
    torch.cuda.empty_cache()
    jobs = [subprocess.Popen([sys.executable, __file__, "satu"], env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(i)), stdout=subprocess.PIPE, text=True)
            for i in range(out["gpus"])]
    out["together"] = [json.loads(job.communicate()[0].strip().splitlines()[-1]) for job in jobs]
    out["total_s"] = round(time.time() - START, 1)
    keep()
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
