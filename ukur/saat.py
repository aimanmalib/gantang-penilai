# Seconds per training pair (forward + backward, chosen + rejected) for the kit base model.
# Usage: python saat.py <kit> <training-base> <threads> <out-adapter-dir> [<gc 0|1>:<k> ...]   (env KELUAR = result directory)
# k = 2, 5, 14 gives about 133, 261, 512 tokens. No spec = only save an untrained adapter (enough for skor.py).
# 0:14 needs more than 14 GB of memory: use 1:14 on a CPU machine.
import json
import os
import resource
import statistics as st
import sys
import time
from pathlib import Path

import torch

sys.path.insert(0, sys.argv[1])
from float_runtime import train_adapter as t  # noqa: E402

torch.set_num_threads(int(sys.argv[3]))
out = {"threads": torch.get_num_threads()}
base = sys.argv[2]
t.verify_training_base(base)
w = "The hotel has rooms on 14 March for 320.00 EUR per night, checked at 09:00 UTC, total for three nights is 960.00 EUR. "


def pair(k):
    return t._pair("Is the hotel free on 14 March for 3 nights, and what does it cost?", w * k + "Yes.", w * k + "No, 330.00.", 0.0, w * max(1, k // 2))


spec = [(x.split(":")[0] == "1", int(x.split(":")[1])) for x in sys.argv[5:]]
for gc in sorted({g for g, _ in spec} or {True}):
    m, tok = t.build_model(base, t.Hyperparams(grad_checkpointing=gc))
    m.train()
    opt = torch.optim.AdamW([p for p in m.parameters() if p.requires_grad], lr=1e-4)
    col = t.PairCollator(tok, 512)
    for k in [k for g, k in spec if g == gc]:
        b = col([pair(k)])
        T = []
        for _ in range(4):
            a = time.time()
            rc = t._reward(m, b["chosen_input_ids"], b["chosen_attention_mask"])
            rr = t._reward(m, b["rejected_input_ids"], b["rejected_attention_mask"])
            t.bt_loss(rc, rr, b["margin"]).backward()
            T.append(time.time() - a)
        a = time.time()
        opt.step()
        opt.zero_grad()
        so = time.time() - a
        out[f"gc={gc} tok={b['chosen_input_ids'].shape[1]}"] = {"s_per_pair": round(st.median(T[1:]), 2), "opt_step_s": round(so, 3)}
        print(json.dumps(out), flush=True)
    d = Path(sys.argv[4])
    m.save_pretrained(d)
    tok.save_pretrained(d)
    t.save_reward_head(m, d)
    del m
out["rss_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1)
json.dump(out, open(os.environ["KELUAR"] + "/latih.json", "w"), indent=1)
print(json.dumps(out))
