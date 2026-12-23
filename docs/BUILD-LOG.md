# Build log

## 24 December 2026: measure first

- `ukur/lari.sh` ran on the lab server in two containers: training seconds on 4 CPUs, scoring seconds on 2 CPUs. Thirty texts of 512 tokens take 12.4 minutes,
  inside the node's 30.
- `kaggle/tolak.py` is the only way to start a GPU kernel. It books the hours before the push, stops at 8, and refuses while another GPU kernel of the account runs.
- The first GPU run stopped after a minute: the image tells `uv` to install into the system interpreter, so the new environment stayed empty. The target
  interpreter is now named, and setup ends with an import check. The second run measured every case. Together they used 0.07 hours.
- Decision 0001: 16 pairs per step, training on the GPU.
