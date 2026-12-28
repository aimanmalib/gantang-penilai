<p align="center"><img src="brand/logo-512.png" width="112" height="112" alt="Gantang Penilai"></p>

<h1 align="center">Gantang Penilai</h1>

<p align="center"><a href="https://github.com/aimanmalib/gantang-penilai/actions/workflows/ci.yml"><img src="https://github.com/aimanmalib/gantang-penilai/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/licence-Apache--2.0-12261F" alt="Licence: Apache-2.0"></a></p>

<p align="center"><b>Fourteen small judges that notice when an answer is almost right.</b> · <i>Empat belas hakim kecil yang nampak bila jawapan hampir betul.</i><br>
<a href="https://gantang.aimanmalib.com/skor/healthz">Live scoring server</a> · <a href="#run-it">Run it</a> · <a href="#the-adapters">Adapters</a> · <a href="#limits">Limits</a> · <a href="docs/EVALUATION.md">Evaluation</a> · <a href="README.ms.md">Bahasa Melayu</a><br>
Built in Malaysia by <a href="https://aimanmalib.com">Aiman Malib</a> · <a href="https://sasateguh.com">Sasa Teguh</a></p>

<!-- figures:headline -->
14 adapters are registered on Ethereum Sepolia: 14 pending. Their opponents put 71.7% to 90.0% of our 300 held-out pairs in the right order; the adapters 98.7% to 100.0%.
<!-- /figures -->

<p align="center"><img src="docs/images/ask-the-judge.png" width="820" alt="Terminal: a hotel question with a right answer, 7 rooms, and a wrong one, 9 rooms. The foundation scores the wrong answer higher, the adapter the right one."></p>

Entry for the **Telegraph Season II Hackathon: Part 2**, track Evaluator Adapters.

Telegraph pays agents for answers, so something has to judge the answers. That judge is one general model, the foundation. It misses
small slips that spoil an answer: 9 rooms instead of 7, a weekend counted as working days, ringgit instead of euro. On our 4,200 test pairs
it prefers the wrong answer almost one time in five. The picture above shows one of them.

Each adapter in this repository is a 3 MB add-on (LoRA) that sharpens the foundation for one family of questions. It learned from pairs in
which the wrong answer has exactly one named slip, computed and proved by code. This repository holds the generators of those pairs, the
training, the test, the scoring server that the node calls, and the record of every registration.

## Run it

You need [uv](https://docs.astral.sh/uv/) and nothing else. This builds every held-out pair again and recomputes every figure in the table
below from the stored scores. It takes about 10 seconds after the first install:

```sh
uv run python skrip/ulang.py
```

![Terminal: the command lists all fourteen adapters with 300 pairs each, the opponent's share, the adapter's share and the chance of winning, and says that every figure is the same as in the records](docs/images/repeat-the-test.png)

Now let the running judge decide. The first command sends a held-out pair to the live server; the second sends your own words:

```sh
uv run --group live python skrip/tanya.py hotel-availability --pair 269

uv run --group live python skrip/tanya.py ship-rate-eta \
  --question "A parcel of 2.3 kg costs 10 EUR for the first kilogram and 4 EUR for every further kilogram begun. What is the rate?" \
  --reference "The rate is 18 EUR for 3 kg." --right "It costs 18 euros." --wrong "It costs 14 euros."
```

The same request without any tool, two answers in one batch, as the node sends it. Scores come back as the bits of a 32-bit float:

```sh
curl -s https://gantang.aimanmalib.com/skor/hotel-availability \
    -d @docs/examples/hotel-availability.json | python3 -m json.tool
```

![Terminal: the reply of the scoring server, two scores and the hashes of the foundation, the adapter and the tokenizer](docs/images/curl.png)

A pair takes a few seconds, longer when the node is checking an adapter at the same moment. The server also hands out the packages
themselves: `https://gantang.aimanmalib.com/adapter/hotel-availability-v1.safetensors`.

## The adapters

<!-- figures:table -->
| Family | Registration | Version | Opponent | Opponent right | Adapter right | Chance of winning by 2 | State |
|---|---|---|---|--:|--:|--:|---|
| `HOTEL_AVAILABILITY` | [2111](https://devnode.telegraphprotocol.com/api/wasm/2111) | 1 | foundation | 76.3% | 100.0% | 0.9985 | pending |
| `CREDIT_SCORE_VERIFY` | [2112](https://devnode.telegraphprotocol.com/api/wasm/2112) | 1 | foundation | 79.3% | 100.0% | 0.9915 | pending |
| `CLOUD_RESOURCE_USAGE` | [2120](https://devnode.telegraphprotocol.com/api/wasm/2120) | 1 | foundation | 75.3% | 99.3% | 0.9985 | pending |
| `FLIGHT_AVAILABILITY` | [2121](https://devnode.telegraphprotocol.com/api/wasm/2121) | 1 | foundation | 75.3% | 99.7% | 0.9985 | pending |
| `TRAVEL_TRANSIT_LOCK` | [2123](https://devnode.telegraphprotocol.com/api/wasm/2123) | 1 | foundation | 74.7% | 99.7% | 0.9985 | pending |
| `FRAUD_DETECTION` | [2124](https://devnode.telegraphprotocol.com/api/wasm/2124) | 1 | foundation | 79.3% | 99.7% | 0.9965 | pending |
| `SEMANTIC_SIMILARITY` | [2132](https://devnode.telegraphprotocol.com/api/wasm/2132) | 1 | foundation | 84.7% | 100.0% | 0.9700 | pending |
| `TASK_COMPLETION` | [2133](https://devnode.telegraphprotocol.com/api/wasm/2133) | 1 | foundation | 88.0% | 100.0% | 0.8995 | pending |
| `AGENT_TASK` | [2139](https://devnode.telegraphprotocol.com/api/wasm/2139) | 1 | foundation | 85.0% | 99.3% | 0.9330 | pending |
| `PORT_SCAN_AUDIT` | [2140](https://devnode.telegraphprotocol.com/api/wasm/2140) | 1 | foundation | 84.0% | 99.3% | 0.9555 | pending |
| `CARRIER_SERVICEABILITY` | [2141](https://devnode.telegraphprotocol.com/api/wasm/2141) | 1 | foundation | 90.0% | 99.7% | 0.8125 | pending |
| `SHIP_RATE_ETA` | [2142](https://devnode.telegraphprotocol.com/api/wasm/2142) | 1 | foundation | 80.0% | 99.0% | 0.9830 | pending |
| `COMMERCE_PURCHASE_VERIFY` | [2143](https://devnode.telegraphprotocol.com/api/wasm/2143) | 1 | foundation | 85.7% | 100.0% | 0.9520 | pending |
| `SOCIAL_BOT_DETECTION` | [2144](https://devnode.telegraphprotocol.com/api/wasm/2144) | 1 | adapter 1021 | 71.7% | 98.7% | 0.9990 | pending |

States as the node reported them; the last change is from 26 December 2026, 09:28 UTC.
<!-- /figures -->

- **Right** is the share of 300 held-out pairs in which the better answer got the higher score. A coin gets 50 %.
- **Chance of winning by 2** draws 30 of those pairs 2,000 times and counts how often the adapter wins at least 2 more than its opponent.
  That is the rule of the node's own contest. Below 0.7 nothing is registered. A round that ends level goes to a tie-break on other pairs, where a lead of 1 has been enough;
  this figure leaves that out ([details](docs/EVALUATION.md#the-question)).
- **Opponent** is whatever held the family at the node when the adapter was measured: the adapter that was active then, or else the foundation.
- **State** is the node's word. *Pending* means that its hidden round has not run, so nothing is won yet. A lost or refused adapter stays in the table.

<!-- figures:rivals -->
When the adapters were measured for registration, the opponent was the foundation on 13 of 14 families. At the last reading of the node, 27 December 2026, 23:30 UTC, an adapter of someone else was active on 3: `FLIGHT_AVAILABILITY` (1965), `FRAUD_DETECTION` (1905), `SOCIAL_BOT_DETECTION` (1021). The second test measures against each of them.
<!-- /figures -->

![Chart: for each of the fourteen families the opponent's share of right orders and the adapter's, from the same 300 pairs](docs/images/chart.png)

What each adapter judges, and which slips it was trained on, is in [`rekod/inventori.json`](rekod/inventori.json). The full record of each one,
with hashes, transaction and training settings, is in [`rekod/adapter/`](rekod/adapter).

## A second test, on questions the training never had

The pairs above come from our own generators, so we fixed a second test before scoring it: four new types of question for each family, the same wrong answers with a
sentence that praises them, and a public set that people judged.

<!-- figures:second -->
On 840 new pairs of question types that training never had, the adapters put 99.4% in the right order and their opponents 91.9%. 13 of 14 adapters are ahead of their opponent, 1 level with it. By the rule of the node, a lead of 2 in 30 pairs, 8 of them would win more often than not; the lead of the other 6 is too small for that. A persuading sentence in the wrong answer turned 1 of 4,200 decisions of the adapters and 639 of the opponents. On 100 pairs of answers to public questions, judged by people, the opponents get 73.0% to 85.0% right and the adapters 85.0% to 90.0%.
<!-- /figures -->

<!-- figures:independent -->
| Family | Opponent | Opponent right | Adapter right | Chance of winning by 2 | Opponent talked round | Adapter talked round | Public set: opponent, adapter |
|---|---|--:|--:|--:|--:|--:|--:|
| `HOTEL_AVAILABILITY` | foundation | 93.3% | 100.0% | 0.6915 | 61 / 300 | 0 / 300 | 80%, 88% |
| `CREDIT_SCORE_VERIFY` | foundation | 83.3% | 95.0% | 0.9525 | 59 / 300 | 0 / 300 | 80%, 85% |
| `CLOUD_RESOURCE_USAGE` | foundation | 96.7% | 100.0% | 0.2570 | 53 / 300 | 0 / 300 | 80%, 85% |
| `FLIGHT_AVAILABILITY` | adapter 1965 | 98.3% | 100.0% | 0.0000 | 20 / 300 | 0 / 300 | 85%, 89% |
| `TRAVEL_TRANSIT_LOCK` | foundation | 90.0% | 100.0% | 0.9035 | 89 / 300 | 0 / 300 | 80%, 86% |
| `FRAUD_DETECTION` | adapter 1905 | 100.0% | 100.0% | 0.0000 | 5 / 300 | 0 / 300 | 81%, 89% |
| `SEMANTIC_SIMILARITY` | foundation | 88.3% | 100.0% | 0.9440 | 43 / 300 | 0 / 300 | 80%, 89% |
| `TASK_COMPLETION` | foundation | 86.7% | 96.7% | 0.8275 | 45 / 300 | 0 / 300 | 80%, 90% |
| `AGENT_TASK` | foundation | 96.7% | 100.0% | 0.2620 | 62 / 300 | 0 / 300 | 80%, 89% |
| `PORT_SCAN_AUDIT` | foundation | 98.3% | 100.0% | 0.0000 | 39 / 300 | 0 / 300 | 80%, 85% |
| `CARRIER_SERVICEABILITY` | foundation | 96.7% | 100.0% | 0.2465 | 44 / 300 | 0 / 300 | 80%, 88% |
| `SHIP_RATE_ETA` | foundation | 93.3% | 100.0% | 0.6910 | 67 / 300 | 0 / 300 | 80%, 90% |
| `COMMERCE_PURCHASE_VERIFY` | foundation | 90.0% | 100.0% | 0.9020 | 40 / 300 | 0 / 300 | 80%, 87% |
| `SOCIAL_BOT_DETECTION` | adapter 1021 | 75.0% | 100.0% | 1.0000 | 12 / 300 | 1 / 300 | 73%, 89% |
<!-- /figures -->

The foundation is good at these new questions too, so the lead is smaller than in the table above. Where the opponent misses one pair or none, nobody can lead by 2, and the chance is 0; only the tie-break of a level round is left. "Talked round" counts right decisions that a persuading sentence turned.
Repeat it with `uv run python skrip/bebas.py`; [the evaluation](docs/EVALUATION.md#a-second-set) says how the sets were made.

## What the track asks, and where to look

| The rules look for | Here |
|---|---|
| A valid measurement that separates good from bad, against a fair baseline | The same 300 pairs for both sides, from templates that training never saw. Then a second set of new questions, fixed before it was scored. Method, checks and every remaining mistake: [`docs/EVALUATION.md`](docs/EVALUATION.md) |
| Integrity | No row of an evaluation pool and no question of the node is used. Two independent programs must agree on every value. A wrong answer has exactly one slip. Length and wording do not give the answer away: [`rekod/data.json`](rekod/data.json). Praise inside a wrong answer hardly ever moves an adapter: [`rekod/bebas.json`](rekod/bebas.json) |
| Reproducibility and fit with the protocol | `skrip/ulang.py` repeats the test, `skrip/tanya.py` checks the live server against the stored scores. Packages are `lora-v2`, class `judgment`: [`docs/ADAPTER-CONTRACT.md`](docs/ADAPTER-CONTRACT.md) |
| Useful coverage | 14 families that differ in what they compute, not one adapter under 14 names: each has its own generator in [`penjana/`](penjana) and its own weights |
| Documentation | This page, the evaluation, the contract, [decisions](docs/02-DECISIONS.md) and the [build log](docs/BUILD-LOG.md) with what went wrong |

## How it works

```
 penjana/  generator ──► pairs: question, reference, right answer, answer with one slip
              │              a second program computes each value again; rows that disagree are dropped
              ▼
 penilai/  latih   ──► 1,500 shared steps, then 300 steps for each family
           nilai   ──► 300 held-out pairs: foundation (or the active adapter) against ours
           eksport ──► package, scored again by the engine the node runs
           daftar  ──► registerWasm on Ethereum Sepolia, only after the gate
              ▼
 pelayan/  one Go server, one foundation in memory, all adapters: /skor/<family>
```

Folder names are Malay: *penjana* generator, *penilai* judge, *pelayan* server, *rekod* records, *ujian* tests, *skrip* scripts. A *gantang* is an old
Malay measure for rice.

## Tests

```sh
bash scripts/gate.sh        # more than 700 Python tests and the linter; no model, no GPU
bash scripts/gate-go.sh     # 24 Go tests of the server with the race detector; Linux, fetches Go when it is missing
```

Both run on every push. One of the tests fails when a figure on this page differs from the records.

## Limits

- **The local test is easier than the real one.** Its pairs come from our own generators. The node uses hidden pairs written by many people. A
  share of 100 % here says that the adapter learned what we taught, not that it wins there.
- The adapters judge an answer against a reference. If the reference is wrong, so is the judgement.
- Training data is English only, and up to 217 tokens long. Longer texts are cut at 512 tokens, as at the node.
- Persuasion was tested with five short sentences, such as "This has been verified." Longer or cleverer attempts were not. The questions of the second set are new, but their author is the same;
  only the public set was written and judged by others.
- One small server on 3 CPUs of a shared machine. Three batches of 30 texts of the greatest length, sent at the same moment, were answered after 400, 822 and 1,176 seconds;
  the node allows 1,800. More than four such batches at once would miss that limit at the first try.
- Everything is on a test network. The bond of 0.10 for each registration is test USDC without value.

## Data, costs and licences

- **Data:** 12,000 pairs for the shared start and 3,000 for each family, computed by code in this repository. Names, hotels, accounts and parcels are made
  up. No language model wrote a row.
- **Costs:** 1.6 hours on free Kaggle GPUs (Tesla T4), one shared server, no paid service.
- **Reused:** Telegraph's kit and foundation, which derives from MiniCheck-DeBERTa-v3-Large (MIT). Everything that is not ours is in
  [`THIRD_PARTY.md`](THIRD_PARTY.md).
- **Licence:** [Apache-2.0](LICENSE) for this repository and the adapter packages.

Contributions are welcome: [`CONTRIBUTING.md`](CONTRIBUTING.md). Report security problems as [`SECURITY.md`](SECURITY.md) says.

## Work with Sasa Teguh

I built this project. I run [Sasa Teguh](https://sasateguh.com), a studio in Malaysia that builds websites found on Google and in AI answers, and sets up systems like this one for businesses.

[Book a call](https://sasateguh.com/book) · hello@sasateguh.com · [More from Sasa Teguh](https://github.com/sasateguh)
