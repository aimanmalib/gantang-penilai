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

## 24 December 2026: the shared start and the first four families

- Generators for the shared start (nine kinds of question), hotel and flight availability, credit score checks and cloud usage. Each has a second path and a YAML file with
  the wording; `penilai/bentuk.py` writes the texts.
- Full sets on the lab server: 12,000 pairs for the shared start, 3,000 for each family, 300 test pairs each, no row dropped. The kit's check passes without a warning.
  Its word count finds the wrong answer in 50.4 to 54.5 % of cases, and the answer closest to the reference is right in 53.9 to 58.4 %. Figures: `rekod/data.json`.
- The checks caught wording faults while the generators were written: a question that gave hours without their unit, a phrase that was also the name of a field, and a slot
  with the name of an answer.
- Questions are read only up to the 400th character now, as the node cuts them there.
- Reading a sample by eye found what no check saw: for one passenger, a wrong total was the fare multiplied by itself. It was wrong, as it should be, but absurd. A test now
  walks the cases of every kind of question and refuses wrong amounts far out of proportion.

## 24 December 2026: training, scoring, export

- `penilai/latih.py` trains, `penilai/nilai.py` scores, `penilai/eksport.py` makes the package and its record. The same code ran in two short GPU trials (0.11 hours together):
  60 steps of the shared start and 20 steps for each of three families. The second trial continued from the first one's output and repeated its scores exactly.
- One step of 16 pairs took 1.2 seconds, because the texts are shorter than the 261 tokens of the plan.
- Two trial packages went through the whole export with the node's engine: 30 texts each, largest difference 0.000034, no win changed. They are trials and will not be registered.
- That export found what the stand-ins in the tests could not: the kit's checker does not know most of our families. See decision D16.
- `kaggle/tolak.py` put words after `--` in the wrong place when options stood before them. It now takes them off first. It also reads every page of a kernel's output.

## 25 December 2026: registration and the queue

- `penilai/daftar.py` registers, `penilai/pantau.py` reads the node, `penilai/kitar.py` runs one round of everything from training to registration. Nothing was registered yet:
  the adapters made so far are trials, and the code refuses them. One of them, after 20 steps, had passed the local gate.
- The tests use a chain, a node and a GPU account in memory, and real processes for the exports. The rows that sort refusals into lost and technical are real answers of the node.
- Trying the export against a real opponent found two faults that no test had shown: the lab server refused the opponent's package, and our scoring could not load its shape.
  See decisions D21 and D22.
- With both repaired, a trial package was exported against that opponent in 15 minutes: 300 pairs scored for the opponent, 30 texts repeated by the node's engine, largest
  difference 0.000026. The opponent was made for another family, so its score says nothing here; the run only proves the path.

## 25 December 2026: the scoring server is public

- `deploy/` holds the release script, the routes, the download of the foundation and `terbit.sh`, which puts one package on the running server. First release 01:11 UTC.
- Asked from another machine through the public address: two adapters at the same time gave the same bits as the kit's `adapterexec` on eight texts, run again the same day.
- One batch of 30 texts with 512 tokens: 554 seconds, all 30 scored. The node allows 30 minutes. A batch of two short texts takes 1 to 2 seconds.
- No `batch`: 400. 101 items: 400. Unknown slug: 404. A third batch from one address while two run: 429, but the first try of that check was let into the queue.
  The proxy forgets its count when any of its routes changes; decision D24 says what that means.
- The server loads in about a minute and used 3.0 GB while scoring.

## 25 December 2026: the queue runs by itself

- A timer starts `scripts/kitar.sh` every ten minutes. Its first round, at 02:38 UTC, started the first real training: the shared start, then hotel availability, credit score
  checks, cloud resource usage and flight availability. The kernel may use 1.3 GPU hours at most.
- The message about a start now says when the training should end: 03:24 UTC for this one. The numbers behind it, in `config/barisan.json` under `forecast`, are from the logs of the
  two trials. The forecast limits nothing; the hours reserved before the push do.
- From here the rounds collect the output, export, publish and register without anyone watching. Nothing was registered yet when this was written.

## 25 December 2026: five more families

- Generators for travel locks, fraud detection, semantic similarity, task completion and agent tasks: 27 kinds of question, each with a second path and hand-worked answers in the tests.
- Full sets on the lab server: 3,000 training pairs and 300 test pairs each, no row dropped, and the kit's check passes without a warning. Its word count finds the wrong answer in
  50.9 to 54.4 % of cases, the answer closest to the reference is right in 56.0 to 58.7 %, and the longest text has 191 tokens. Figures: `rekod/data.json`.
- The first measurement gave 58.1 % to the word count for agent tasks: the offers always numbered four, so "4" as a count was always wrong. With three to five offers, and the good
  calls instead of all calls as the wrong count in tool logs, it is 54.4 %.
- A test on the balance of yes and no found that only 28 % of the questions about who sold to whom had the answer "same". It is half now, for every kind of question about meaning.

## 25 December 2026: the last five families have data

- Generators for port scan audits, carrier serviceability, shipping rates, purchase checks and social bot detection: 30 kinds of question, each with a second path and hand-worked answers in
  the tests. All 14 families and the shared start now have one.
- Full sets on the lab server: 3,000 training pairs and 300 test pairs each, no row dropped, and the kit's check passes without a warning. Its word count finds the wrong answer in
  51.5 to 55.8 % of cases, the answer closest to the reference is right in 56.3 to 58.0 %, and the longest text has 204 tokens. Figures: `rekod/data.json`.
- The first measurement refused the carrier set: 12.2 % of the held-out wrong answers also stood in the training part, because short answers named only a carrier and a town. Every
  question now has a case number, and the share is 0.2 %.
- Nothing is trained on these sets yet.

## 25 December 2026: the first four adapters, and a quiet chain

- The first training took 0.74 GPU hours. On 300 held-out pairs of our own, which are easier than the hidden ones of the node, all four adapters pass the local gate against the foundation:

  | Family | Foundation | Adapter | Chance of winning by 2 or more |
  |---|---|---|---|
  | HOTEL_AVAILABILITY | 76.3 % | 100.0 % | 0.9985 |
  | CREDIT_SCORE_VERIFY | 79.3 % | 100.0 % | 0.9915 |
  | CLOUD_RESOURCE_USAGE | 75.3 % | 99.3 % | 0.9985 |
  | FLIGHT_AVAILABILITY | 75.3 % | 99.7 % | 0.9985 |

- The first two are registered (2111 and 2112). Both passed the node's check of the endpoint and wait for its hidden round.
- The third was refused by our own tool before it was sent, because the chain's fees had fallen below our tip. Decision D27 has the repair; the queue sends it again by itself.
- The second training started at 07:38 UTC: travel locks, fraud detection, semantic similarity and task completion.
- `rekod/adapter/` holds the first records and `rekod/inventori.json` the first inventory.

## 25 December 2026: eight adapters are registered

- The second training took 0.27 GPU hours. All four adapters pass the local gate against the foundation, on 300 held-out pairs of our own, which are easier than the hidden ones of the node:

  | Family | Foundation | Adapter | Chance of winning by 2 or more |
  |---|---|---|---|
  | TRAVEL_TRANSIT_LOCK | 74.7 % | 99.7 % | 0.9985 |
  | FRAUD_DETECTION | 79.3 % | 99.7 % | 0.9965 |
  | SEMANTIC_SIMILARITY | 84.7 % | 100.0 % | 0.9700 |
  | TASK_COMPLETION | 88.0 % | 100.0 % | 0.8995 |

- The queue registered the six that were left without help, among them the one that D27 was about. By the block times, each pair started more than three hours after the last transaction of
  the pair before it: 3.84, 3.16 and 3.17 hours.
- Registrations 2111, 2112, 2120, 2121, 2123, 2124, 2132 and 2133 all wait at the node, so nothing has been won or lost yet. The first six are past the endpoint check and wait for the next seed
  epoch. The last two are at the stage before that check.

## 25 December 2026: the last six families are queued

- The two registrations that were at the stage before the endpoint check, 2132 and 2133, are past it. All eight now wait for the next seed epoch of the node.
- A third kernel is in `config/barisan.json`: agent tasks, port scan audits, carrier serviceability, shipping rates, purchase checks and social bot detection. It may use 0.8 GPU hours at
  most. The forecast is 0.38 hours, because the shared start is read from an earlier kernel. It starts when the weekly GPU quota is back and no other kernel of the account runs.
- Of these six, only social bot detection has an adapter that is active at the node, registration 1021. The export measures ours against that one instead of the foundation.

## 26 December 2026: all fourteen attempts are registered

- The third training took 0.40 GPU hours; the project has used 1.58 of its 8. All six adapters pass the local gate on 300 held-out pairs of our own, which are easier than the hidden ones of the node:

  | Family | Opponent | Its accuracy | Adapter | Chance of winning by 2 or more |
  |---|---|---|---|---|
  | AGENT_TASK | foundation | 85.0 % | 99.3 % | 0.9330 |
  | PORT_SCAN_AUDIT | foundation | 84.0 % | 99.3 % | 0.9555 |
  | CARRIER_SERVICEABILITY | foundation | 90.0 % | 99.7 % | 0.8125 |
  | SHIP_RATE_ETA | foundation | 80.0 % | 99.0 % | 0.9830 |
  | COMMERCE_PURCHASE_VERIFY | foundation | 85.7 % | 100.0 % | 0.9520 |
  | SOCIAL_BOT_DETECTION | registration 1021 | 71.7 % | 98.7 % | 0.9990 |

- The queue registered them as 2139 to 2144 without help. By the block times, the pairs started 8.85, 3.16 and 3.17 hours after the last transaction of the pair before.
- All fourteen are past the endpoint check and wait for the next seed epoch of the node. None has been won, lost or refused, so the rule that stops training after three losses never applied.
- This was the last training: the plan allows fourteen attempts, one for each family. `rekod/adapter/` and `rekod/inventori.json` now hold all fourteen.

## 26 December 2026: something to run for whoever reads this

- `skrip/ulang.py` repeats the local test of all fourteen adapters from the repository alone. Every pair was built again and every figure equals its record. The first version built the training
  pairs too and took 74 seconds; the held-out pairs alone take 8.
- `skrip/tanya.py` asks the live server. On the pair in the README its scores differ from the stored ones by 0.000022.
- Written down in `docs/EVALUATION.md`: all 17 pairs that an adapter still gets wrong, and that 52 of the 4,200 held-out wrong answers also occur in training.
- Not tested yet: answers that try to persuade the judge. The README names it as a limit.

## 27 December 2026: three batches at once

- Before: three batches of 30 texts with 512 tokens, sent from another machine at the same moment, gave 200 after 533 seconds, 200 after 1,034 seconds, and a 429.
- After (decision D31): 400, 822 and 1,176 seconds, all with 200 and 30 scores. The two adapters that had answered before gave the same bits.
- A batch of two short texts from a second address came while the three were in the queue. It waited for one batch, not for three. Sent again, it took half a second instead of 383.
- With four texts at once on the lab server, the bits are those of `adapterexec` and the server used 3.4 GB. The release scores three at once.
- Correction: the entries of 25 and 26 December say that the registrations are past the endpoint check. That was read from the stage the node reports. The server's log from the first
  registration until this release holds no batch of the node's size, so the node has not asked for scores yet.

## 27 December 2026: a second test, by other questions

- 840 pairs of question types that training never had, five persuading sentences, and 100 pairs from a public set judged by people. Committed as `747b5d9`; the first score was made after that.
- All fourteen adapters are ahead of their opponent: 835 of 840 pairs against 771. On six families the lead is too small to win by 2 of 30 more often than not, because the opponent gets nearly everything right.
- The persuading sentences turned 645 of 4,200 decisions of the opponents and 1 of the adapters (`SOCIAL_BOT_DETECTION`, the note to the evaluator). A neutral sentence turned 18 and none.
- The new questions are easier for the foundation than our held-out pairs, 91.8 % for the opponents against 80.7 %. Our own slips are the harder test; the new questions show that the adapters did not only learn templates.
- Scoring took under two hours in seven jobs on the lab server. The first tries sent the packages along and were refused, because hashes in the packages look like keys to the scanner; now the server fetches them by address and hash.

## 28 December 2026: another opponent for fraud detection

- Adapter 1905 became active on `FRAUD_DETECTION` while the second test was being scored. It was scored on the same pairs: 60 of 60, like ours, where the foundation had 59. So 13 of 14 adapters are ahead of their
  opponent now and one is level. All opponents together have 772 of 840 pairs, and the persuading sentences turned 639 of their decisions.
- The READMEs said in a typed sentence that no adapter was active on 13 of the 14 families. That was no longer true. `python -m penilai.pantau catat` now writes who is active to `rekod/juara.json`, and
  `skrip/readme.py` writes the sentence, with the time of the reading and the name of every active adapter that the second test has not measured.
- No decision of the node about our fourteen registrations yet.

## 28 December 2026: the node has a tie-break

- The decisions about 1905 and 1965 say that a level round goes to a tie-break on other pairs. Both won theirs by one pair. 2004 led by one pair in the main round and was refused.
- The READMEs, `docs/EVALUATION.md` and `docs/ADAPTER-CONTRACT.md` named only the lead of 2. They now say both, and that our chance figure counts the main round only. No figure and no gate changed.
- Read again at 00:07 UTC: all fourteen registrations are pending and wait for the node's next seed epoch.

## 28 December 2026: the node has decided about all fourteen

- Active: `CREDIT_SCORE_VERIFY` (2112, after two tie-break rounds), `CLOUD_RESOURCE_USAGE` (2120, 26 against 24 of 29), `FRAUD_DETECTION` (2124, 26 against 23 of 28, replacing 1905) and
  `TASK_COMPLETION` (2133, 28 against 27 of 28).
- Lost: the other ten. `HOTEL_AVAILABILITY` had 10 of 15 public pairs and needed 70 %. Seven rounds were stopped early. `AGENT_TASK` and `CARRIER_SERVICEABILITY` were level in the main round and did not win the tie-break.
- The scoring server answered each of the node's fourteen batches of 30 texts in at most 3 minutes 23 seconds of scoring, and none was refused.
- What went wrong: the foundation had 94.3 % of the hidden pairs in its nine rounds, against 82.3 % of ours. Our slips are harder than the real ones, so the local lead did not carry over, and in seven rounds
  the adapter was worse than its opponent. A test by the author of the training data could not show that.

## 29 December 2026: easier for whom

- The inventory, the adapter records and the limits in both READMEs said that our held-out pairs are easier than the hidden ones. That holds for our adapters only: over their thirteen hidden rounds they had 266 of 296 pairs
  (89.9 %), against 99.6 % of ours. For the foundation it is the other way round: 94.3 % there, 82.3 % here. The texts now say both, and a test compares the claim with the records.
- The entries of 25 and 26 December in this log use the old sentence. They stay as they were written.
- `python -m penilai.pantau catat` writes the sentence into every record, so an older export cannot bring the old one back. No figure changed.

## 31 December 2026: the inventory for the entries

- Read from the node at 04 UTC: one adapter is active, `FRAUD_DETECTION` (2124). The other three that had won were replaced: `CREDIT_SCORE_VERIFY` (2112, seen on 29 December), `TASK_COMPLETION` (2133, 29 December)
  and `CLOUD_RESOURCE_USAGE` (2120, 30 December). 2133 and 2120 were level with their successor in the main round and lost the tie-break. Ten lost, as before; none is pending.
- On 11 of the 14 families an adapter of someone else is active now. The second test has measured one of those, 1965 on `FLIGHT_AVAILABILITY`, and the READMEs say so. No adapter was scored again.
- "Replaced" is explained under the table, and the inventory says it in the text of each such adapter, so that "promoted" in the node's old decision is not read as the state of today.

## 31 December 2026: what the CI workflow does, said as it is

- Both READMEs said that the two gates run on every push. The workflow had been switched off since 28 December, because its jobs used minutes while the repository is private.
- Every job now runs only in a public repository, and the workflow can also be started by hand. The READMEs say so, and a test compares the sentence with the workflow file.

## 1 January 2027: none of the adapters is active any more

- Read from the node at 10:14 UTC: `FRAUD_DETECTION` (2124) was replaced on 31 December, 23:23 UTC. That was the last of the four that had won. So four won and were replaced, ten lost, and none is pending.
- On 13 of the 14 families an adapter of someone else is active now. The second test has measured one of those, 1965 on `FLIGHT_AVAILABILITY`. No adapter was scored again.
- "4 replaced" stood in the first line of the READMEs without the explanation that the table has. The line now says that they won and were replaced later, and that none is active now.

## 1 January 2027, 21:10 UTC: the repository is public

- Checked without a login: the repository page, both READMEs, their images and all 47 links of the READMEs and `SECURITY.md` answer; the form for a private report asks for a GitHub login. No image is broken on a desktop width or on a phone.
- The CI workflow was started by hand on the now public repository, its first full run since 28 December. Both jobs are green. Private vulnerability reporting, which `SECURITY.md` links to, is switched on.
- Read from the node again at 21:23 UTC: our fourteen decisions are the same. On `FRAUD_DETECTION` and `AGENT_TASK` the active adapter of someone else is now a different one; the READMEs name the new ones.
