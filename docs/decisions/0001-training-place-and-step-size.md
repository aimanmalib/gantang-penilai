# 0001. Training runs on a GPU, 16 pairs per step

Date: 24 December 2026. Status: accepted. Numbers: `rekod/ukuran.json`; table: `python3 ukur/ramal.py`.

## Question

A family needs 300 optimiser steps on top of a shared start of 1,500. Where do they run, and how many pairs go into one step? The limits are 3 hours
per adapter and 8 GPU hours for the whole project.

## Measured

At 261 tokens, one pair (right and wrong text, forward and backward) takes 7.24 s on 4 CPUs of the lab server and 0.12 s on one Tesla T4.

| Pairs per step | Shared start, lab / GPU | One family, lab / GPU | Everything on the GPU |
|---|---|---|---|
| 4 | 12.1 h / 0.20 h | 2.4 h / 0.04 h | 0.75 h |
| 8 | 24.1 h / 0.39 h | 4.8 h / 0.08 h | 1.49 h |
| 16 | 48.3 h / 0.79 h | 9.7 h / 0.16 h | 2.98 h |

## Decision

- 16 pairs per step, the kit's own default. Shared start and families both train on the GPU: about 3 of the 8 hours.
- When the GPU is refused (weekly quota used up, or another project's kernel is running), a family can train on the lab server with 4 pairs per step in
  about 2.4 hours. The shared start cannot: it would take 12.
- fp16, not the precision the kit picks. PyTorch reports bf16 support on a T4, but it is emulated: 0.41 s per pair against 0.12 s.
- Up to 261 tokens: 4 pairs per forward pass without gradient checkpointing (8.5 GB). Longer texts: 8 pairs with checkpointing (3.4 GB, 0.40 s per pair);
  without it, 4 pairs of 512 tokens do not fit in memory.
- The accelerator has two GPUs and both run at almost full speed at the same time, so two families can train side by side in one session.

## Limits of this measurement

Each case is the median of 3 (CPU) or 5 (GPU) repeats on made-up text of one length. The table covers optimiser steps only; evaluation and saving are extra.
If every text were 512 tokens long, the plan would need about 10 GPU hours, so the generators must keep most rows well below that.
Setting up a session takes about a minute.

## Way back

Change `training` in `config/latihan.json`. `ukur/ramal.py` and its test fail when the configuration no longer follows from the measurement.
