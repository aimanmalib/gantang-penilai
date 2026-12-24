# Build log

## 24 December 2026: measure first

- `ukur/lari.sh` ran on the lab server in two containers: training seconds on 4 CPUs, scoring seconds on 2 CPUs. Thirty texts of 512 tokens take 12.4 minutes,
  inside the node's 30.
- `kaggle/tolak.py` is the only way to start a GPU kernel. It books the hours before the push, stops at 8, and refuses while another GPU kernel of the account runs.
- The first GPU run stopped after a minute: the image tells `uv` to install into the system interpreter, so the new environment stayed empty. The target
  interpreter is now named, and setup ends with an import check. The second run measured every case. Together they used 0.07 hours.
- Decision 0001: 16 pairs per step, training on the GPU.

## 24 December 2026: pairs and the local gate

- `penilai/pasangan.py` builds pairs and checks each row and each set; `penilai/bacaan.py` reads values back out of the texts with exact fractions.
- `penilai/banding.py` estimates the chance of winning the node's contest. It agrees with the closed form of the multivariate hypergeometric distribution.
- `penilai/tetapan.py` refuses a configuration that is looser than the fixed limits.
- The kit's own data check refused the example generator twice. In 3,000 pairs only wrong answers used terabytes, and a word count found them in 77.6 % of cases.
  With that repaired, wrong answers still used the full sentence more often (67.3 % of 900 pairs). Now both sides draw from the same forms and it passes at 51.6 %.

## 24 December 2026: the scoring server

- `pelayan/` serves every adapter in a folder from one foundation: scores, package downloads, health. New files are loaded while it runs.
- An adapter refused by a passing engine fault used to stay refused until a restart. Now only a fault of the file itself is final.
- The tests use the kit's small foundation and its recorded bits, with the race detector. They share one engine, because compiling it took most of the first run's
  three minutes.
