# Decisions

One entry per decision. A later entry that replaces an earlier one says so; earlier entries are not edited.

## D1. Training runs on a GPU, 16 pairs per step

Full text with measurements: `docs/decisions/0001-training-place-and-step-size.md`.

## D2. A text carries its claims, and code reads them back

Two paths that agree on a value prove the value, not the sentence. Each answer therefore records which words state which field. The checks parse those words again
and refuse any other number, quantity, date or yes/no phrase that the question does not contain. This makes "exactly one named error" something code can prove.
The cost: a generator must phrase its texts so that they can be read. Way back: the checks are a list, `ROW_CHECKS`; each stands alone.

## D3. The second path uses the standard library only

It may not import the first path, the shared code or a dynamic importer, and the first may not import the second. The rule is checked on the syntax tree when a
generator is loaded. A shared helper would let one mistake appear in both paths and pass as agreement.

## D4. Fixed limits live in code, values in the configuration

`config/latihan.json` holds every value. `penilai/tetapan.py` holds the loosest value allowed and refuses to load anything looser, so a hurried edit cannot
register an adapter that failed its gate.

## D5. 2,000 draws, not the closed form

The probability has an exact formula, used in the tests. The record uses seeded draws because the published rule says so, and anyone can repeat them from the win
vectors. The sampling error at 0.7 is about 0.01.

## D6. The gate runs here, the kit's data check outside

`scripts/gate.sh` needs only `uv`: no model, GPU or network access to the node. The kit's data check needs its own checkout and numpy, so it runs as a separate command
before training; its warnings are treated as failures.

## D7. The scoring server is the kit's runtime behind our own routes

The kit's `adapterexec` serves one adapter per process, and each process holds the whole foundation (about 3 GB). Ours loads the foundation once and keeps every adapter
on it, with the kit imported as a Go module at the pinned commit, so no scoring code is copied. `ukur/skor_sama.sh` checks the bits against `adapterexec`.

## D8. One batch at a time, two texts at once

One queue, three batches waiting, then 503: the node retries a 503, but a batch that waits past its 30 minutes is lost anyway. Within a batch two texts are scored at
once on 2 CPUs. That nearly halves the time (60.1 to 32.8 seconds for four texts) and leaves the bits alone; measurements in `rekod/ukuran.json` `scoring_server`. Way back: `lanes` in `config/pelayan.json`.

## D9. The foundation is mounted, not baked into the image

The image is about 40 MB and does not change when a model file moves. The server checks the pinned hashes at start and refuses anything else. The health check allows
300 seconds for the start, since loading takes about half a minute on 2 free CPUs and longer on busy ones.

## D10. One writer for all generators, wording in YAML

`penilai/bentuk.py` turns a case into the three texts. A generator only computes. That way the rules against giving the answer away are written and tested once, and wording
can be changed without touching code. The second path does not use it. Way back: a generator may still write its own rows; `penilai/pasangan.py` checks them all the same.

## D11. Copies of the reference on both sides

A judge that only picks the answer closest to the reference would look good on pairs where the right answer repeats it. Here the wrong answer repeats the reference's wording
at least as often as the right one (`data.writing` in `config/latihan.json`), and the measured share where the closest answer wins must stay between 35 % and 65 %.

## D12. Full sets are measured on the lab server, small samples in the gate

A full build with the kit's check takes minutes of processor time. The gate builds about 120 rows of each generator with every check, and compares a digest of
the generator with the one in `rekod/data.json`, so a changed generator without a new measurement turns the gate red.

## D13. The shared start covers nine trades, with 12,000 pairs

1,500 steps of 16 pairs would repeat 3,000 pairs eight times. With 12,000 pairs each is seen twice. The kinds of question are the ones the families ask, in simpler form, so the
family runs start from a judge that already compares amounts, dates, durations, shares, counts and verdicts.

## D14. Our own training loop around the kit's parts

The kit's trainer works in epochs, cannot go on after a crash, cannot start from another adapter and picks bf16 on a T4, which decision 0001 rejects. Model, text, tokenizer,
reward and loss still come from the kit; `penilai/latih.py` decides which pairs form a step and when to save. Way back: the kit's `train_adapter` reads the same pairs.

## D15. Scores in full precision, checked by the engine

Training uses fp16, the 300 held-out pairs are scored in fp32. On two trial packages the largest difference to the node's engine over 30 texts was 0.000034, so
the limit is 0.001. It is there to catch a package that is not the model that was judged.

## D16. The package check takes the class from the node

`adapterbuild lora` refuses most of our families, because the list of intents compiled into the kit is older than they are. The kit prefers a loaded classification
over that list, but its command has no option to load one. `pelayan/semak` calls the same `CheckLoRA` after loading `rekod/kelas.json`, the node's own answer (`ukur/kelas.py`).
A package of another class than the node's is still refused. Way back: use `adapterbuild` once its list knows the families.

## D17. A later kernel reads the output of an earlier one

The shared start is 3 MB and does not fit into a kernel source of 1 MB. `tolak.py hantar --dari <name>` mounts the output of one of our own kernels, so no data set is uploaded.

## D18. An interrupted registration is settled by the chain

A transaction whose receipt was never seen is neither forgotten nor sent again blindly. The event on the chain settles it. If the nonce went to something else, ours can
never land. If the nonce is still free after 30 minutes, the same registration goes out again with that same nonce, and the chain accepts only one of the two.
Nothing else is registered in the meantime.

## D19. Lost and technical are different things

Of 75 registrations on our families read on 24 December, 27 fell below the 70 % floor and one lost the hidden round; 16 were refused because the endpoint did not answer, the
batch was not understood or the node ran out of memory. Only the first two say something about an adapter, so only they count for the stop rule.

## D20. The queue keeps its state in files that are not committed

The timer runs every ten minutes, and a tree it changed would block the next commit. Records therefore live in `state/adapter/`, and `penilai.pantau catat` copies them to
`rekod/adapter/` when somebody commits them.

## D21. An opponent travels as an address and a hash

The lab server refuses unknown binary files that look like they hold a secret, and another author's package did. It now gets the public address and the sha256, which the host computes
after checking the registered hash, and fetches the package itself.

## D22. An opponent of another shape is added to the weights

The active adapter on one of our families trains four parts of the attention, ours two. For scoring, its change is added to the foundation's weights, which works for every
rank and part the node accepts. Checked against the ordinary way of loading it, on a tiny model (`ukur/uji_torch.py`).

## D23. The scoring server runs next to the API

The plan was the lab server when the shared host has less than 18 GB free. It had 19 GB before the foundation was fetched (1.8 GB). One machine less has to
stay up while the node checks. Way back: the same container on the lab server behind a small tunnel container of the same name; packages come from `state/skor/adapters`.

## D24. One address gets half the queue

Four batches fit into the queue and a batch may take minutes, so one caller could keep the node out. The proxy lets one address have two batches at a time. The cost: a third batch
of the node at the same moment gets a 429, which the kit treats as a fault of the moment and not as a verdict on the adapter.

It is not a guarantee. The proxy starts counting again whenever any route on the host changes: with two batches running, a third was refused, and after a harmless change
of a route the next one was let in. Someone with several addresses gets past it too. A count inside the server would close the first gap only, so it was not built.

## D25. Meaning is compared through facts, not opinions

Semantic similarity has no published answer format, and a judgement such as "these two feel alike" cannot be computed. The generator therefore builds statements from known facts (who, how
many, what, where, when) and says them in other words; two statements mean the same when every fact agrees. Vectors, word lists and scores cover the numeric side. In a quarter of
the questions about a sale only seller and buyer change places, so that the same words carry another meaning. The limit: irony, vagueness and general paraphrase are not trained.

The other families take their field names from the intent: `locked`, `price`, `expires_at`; `verdict`, `risk_score`, `signals`; `status`. A status or a verdict is read as yes or no, so
the values between the two ends (`partially_completed`, `INCONCLUSIVE`) never appear.

## D26. The last five families: results stand in the question

`PORT_SCAN_AUDIT` has no published answer format, like semantic similarity, so its field names are ours: `passed`, `exposed`, `count`, `port`, `score`, `duration`. Every question carries the
scan result it asks about. Nothing is scanned and no host is real. The other four take their names from the intent: `serviceable` and `services`; `rate`, `transit_days` and `eta`; `verified`
and `amount`; `verdict`, `bot_score` and `signals`. Between two ends such as `bot` and `human`, a value like `inconclusive` never appears.

A field name may not be one of its own yes/no words: in the record `serviceable: no` the check reads both answers. So a record says `served` or `true`, never `serviceable`.

A new test asks that yes and no are about equally common in every kind of question. One old kind fails it: the task lists of the shared start say yes in 29 % of cases. That start is already
trained and registered adapters grew from it, so its data stays as it was and the test names the exception.

## D27. Every transaction names its highest price

The third registration was refused by `cast` before anything was sent: "max priority fee per gas (10000000) cannot exceed max fee per gas (911954)". Without a stated limit `cast` offers a
small multiple of the base fee, and on 25 December the chain was so quiet that this was less than our tip of 0.01 gwei. The limit is now twice the base fee plus 1 gwei
(`config/pendaftaran.json`), read before the intent line. The stand-in chain of the tests refuses the same way. A lower tip was the other choice, but it would fail again on a quieter day.

## D28. The inventory lists registrations, not successes

`rekod/inventori.json` has one unit for each registration, also for one that lost or still waits, with the node's own word as its state. Whoever writes the entries takes the active ones.
It is made from `rekod/adapter/` alone, so it cannot say more than the records do.

## D29. The scores are in the repository, the figures of the README are not typed

`rekod/skor/` keeps every score behind the local gate (350 kB), so anyone can repeat the comparison without a model: `skrip/ulang.py` builds the held-out pairs again, compares their digest
and computes the record anew. `skrip/readme.py` writes the figures into both READMEs and the evaluation, and a test fails when they differ from the records. Before this the figures would have to be
copied by hand after every decision of the node.

## D30. A small renderer for people who ask the live server

`skrip/tanya.py` writes the text of the node itself, against the rule that only the kit's renderer is used, because the kit needs numpy and more. It is never used for training or for a gate. For a held-out
pair it compares the scores of the live server with the ones made through the kit's renderer, and ends with an error above the engine tolerance. `tokenizers` stays below 1.0, which dropped the calls used here.

## D31. The node is never turned away: a queue in turns, a memory for scores, three CPUs

Replaces the limits of D8 (three batches waiting, two CPUs) and D24 (two batches for one address). The node waits up to 30 minutes for a batch, and our fourteen
adapters are registered one after the other, so it may ask for several at once. Before this change, three batches of 30 texts with 512 tokens sent at the same moment from
one address gave 533 seconds, 1,034 seconds and a 429.

- **Queue.** 20 batches fit, 15 of them from one address: one for each adapter and one to spare. The cap in the proxy is gone. The addresses take turns, so a stranger with many
  batches delays the node by one batch, not by all of them. The address is the last entry of `X-Forwarded-For`, which the proxy writes itself. Someone with many addresses still
  gets more turns; that is accepted.
- **Memory.** The bits of 50,000 finished scores are kept by package hash and tokens; the foundation is fixed while the server runs. A batch whose caller gave up keeps what was
  finished, so the next try is shorter. A batch that is known in full needs no turn. A restart forgets everything.
- **Three CPUs, three texts at once.** On two CPUs the third batch would end after about 26 minutes, too close to 30 on a shared machine. Four CPUs would leave that
  machine too little room when all fourteen adapters are asked for in a row. The bits do not depend on the number of texts at once: 1, 2 and 4 gave the same as `adapterexec`.

Measured afterwards on the released server, from the same place: 400, 822 and 1,176 seconds, three times 200, the bits of the first two as before. The shared machine
was busy with other work. A short batch from a second address, sent while the three were in the queue, had its turn right after the first of them.

Way back: `caller_max`, `waiting_max`, `scores_kept` and `lanes` in `config/pelayan.json`, `cpus` in `deploy/compose.yml`, or `deploy.sh --undur`.

## D32. A second test that the training code did not write, fixed before it was scored

The 300 held-out pairs come from the generators that wrote the training data, so a share near 100 % says little about other questions. `ukur/bebas/` holds four other types of question for each family,
15 pairs of each. It imports nothing from `penjana/` or `penilai/pasangan.py`; a test reads its imports. The same wrong answers are scored again with five sentences that praise them, and with one
neutral sentence for comparison. A third set, 100 pairs from QA-Eval, was judged by people and belongs to none of the families.

- **Order of work.** The sets and the phrases were committed in `747b5d9`, before any score existed, and were not changed afterwards. Whatever comes out is written down, also when an adapter loses.
- **Opponent.** The adapter active on 27 December 2026 where there is one (`FLIGHT_AVAILABILITY`, `FRAUD_DETECTION`, `SOCIAL_BOT_DETECTION`), else the foundation. The gate records keep the opponent of their own day.
  Adapter 1905 became active on `FRAUD_DETECTION` while the test was running, so it was scored afterwards on the same pairs. The foundation's scores for that family stay in `rekod/bebas/foundation.json`.
- **When the node changes again.** `python -m penilai.pantau catat` writes who is active now to `rekod/juara.json`. The READMEs and `docs/EVALUATION.md` then name every active adapter that this test has not measured.
- **No use for training.** No adapter is trained or registered again because of these figures.
- **What it is not.** The new questions have the same author as the training data. Only the public set has other authors, and it tests ordinary judgement, not the families.

Way back: remove `ukur/bebas/`, `rekod/bebas*`, `penilai/bebas.py`, `skrip/bebas.py`, and the blocks `second`, `independent` and `phrases`.

## D33. The node's own numbers stand next to ours, also where they contradict them

The node judged all fourteen adapters on 28 December 2026: 4 active, 10 lost, none refused for a technical reason. Our chance figures had added up to 13.5 wins.

- **Shown, not explained away.** `penilai/pertandingan.py` keeps the pairs of every hidden round in `rekod/pertandingan.json`, and the block `contest` puts them under the table of the local test, in both READMEs
  and in `docs/EVALUATION.md`. The local figures stay as they were measured.
- **No new attempt.** All 14 attempts of `config/latihan.json` are used, and the limit is not raised. The losses are losses of quality, so there is nothing to repair and send again.
- **The margin.** The node asks for a lead of 1 when the opponent missed one pair only. The texts said that nobody could win then; they are corrected. The local gate keeps its lead of 2.
- **The server stays up for all fourteen**, because the pages and `skrip/tanya.py` ask it about lost adapters too.

Way back: remove the block `contest`, `rekod/pertandingan.json` and `penilai/pertandingan.py`.
