# Evaluation

How the adapters were tested before registration, what the test proves, and what it does not. Every figure here comes from `rekod/`; repeat it with
`uv run python skrip/ulang.py`.

## The question

The node keeps an adapter when it wins at least 2 more of 30 hidden pairs than its opponent. A pair is won when the better answer gets the strictly higher score. Before that, the
adapter must put 70 % of 15 public pairs in the right order. The local test asks the same question on pairs of our own.

## The pairs

Each family has a generator (`penjana/<family>.py`) and a second program (`penjana/kedua/<family>.py`) that computes the same values by another method and may not import the first.
For each question there are three texts: the reference, a right answer in other words, and a wrong answer with exactly one named slip, such as `unit_slip` or `forgot_fee`.
Code reads every number, date, unit and yes/no phrase back out of the finished text. A row is dropped when the programs disagree, when the right answer has a slip, or when the wrong one has none or two.

- 300 held-out pairs for each family. Their question templates are never used in training.
- Every pair is fixed by a seed. `skrip/ulang.py` builds them again and compares the SHA-256 with the one the scores were made for.
- No row of an evaluation pool, ours or anyone's, and no question of the node is used, neither for training nor for this test.

## Could a judge pass by a trick?

If the wrong answers were longer, or used other words, a judge could win without reading the question. The kit's own data check measures that; 50 % is a coin.
Over the 14 families (`rekod/data.json`):

| Trick | Gets right |
|---|--:|
| Go by the length of the answer | 50.0 to 51.4 % |
| Count words, without seeing the question | 50.4 to 55.8 % |
| Take the answer closest to the reference | 53.9 to 58.7 % |

Short wrong answers can repeat. Of the 4,200 held-out wrong answers, 52 also occur word for word as a wrong answer in training, at most 21 of the 300 of one family
(`SEMANTIC_SIMILARITY`). No held-out question occurs in training.

## The comparison

Both sides score the same 300 pairs with the same text, the same tokenizer and 512 tokens. The opponent is the adapter that is active on the family, or the foundation when there is none.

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

The chance of winning draws 30 pairs 2,000 times without replacement, with a fixed seed. An adapter below 0.7 is not registered, and a family where the foundation alone reaches 95 % is
skipped. Neither happened. The limits stand in `config/latihan.json`; code refuses a file that loosens them.

## What the adapters still get wrong

<!-- figures:mistakes -->
Over all 4,200 held-out pairs the opponents put 812 in the wrong order. The adapters put 17 in the wrong order: 8 that the opponent had right, and 9 that both had wrong.

| Family | Opponent wrong | Adapter wrong | Pairs the adapter gets wrong: number and kind of slip |
|---|--:|--:|---|
| `HOTEL_AVAILABILITY` | 71 | 0 | none |
| `CREDIT_SCORE_VERIFY` | 62 | 0 | none |
| `CLOUD_RESOURCE_USAGE` | 74 | 2 | 79 `unit_slip`, 270 `skipped_part` |
| `FLIGHT_AVAILABILITY` | 74 | 1 | 201 `single_fare` |
| `TRAVEL_TRANSIT_LOCK` | 76 | 1 | 219 `flipped_decision` |
| `FRAUD_DETECTION` | 62 | 1 | 73 `hour_off` |
| `SEMANTIC_SIMILARITY` | 46 | 0 | none |
| `TASK_COMPLETION` | 36 | 0 | none |
| `AGENT_TASK` | 45 | 2 | 94 `hour_slip`, 144 `one_person_only` |
| `PORT_SCAN_AUDIT` | 48 | 2 | 57 `overlooked`, 190 `minute_slip` |
| `CARRIER_SERVICEABILITY` | 30 | 1 | 291 `day_off` |
| `SHIP_RATE_ETA` | 60 | 3 | 29 `leg_twice`, 185 `leg_twice`, 278 `wrong_quote` |
| `COMMERCE_PURCHASE_VERIFY` | 43 | 0 | none |
| `SOCIAL_BOT_DETECTION` | 85 | 4 | 113 `day_slip`, 162 `flipped_verdict`, 192 `flipped_verdict`, 257 `day_slip` |
<!-- /figures -->

Look at one of them with `uv run --group live python skrip/tanya.py <family> --pair <number>`.

## Are these the scores of the registered package?

The scores were made on a GPU, the node uses its own engine. So 30 texts of every package were scored again with that engine. No order changed, and the largest
difference was 0.000105 (`engine_check` in each record; the limit is 0.001). `skrip/tanya.py` makes the same comparison with the running server. The server returns the same bits as the kit's `adapterexec` (`ukur/skor_sama.sh`).

## What this does not prove

- The hidden pairs are written by many people in many styles. Ours come from generators, so a share near 100 % is a sign of learning, not a forecast.
- The chance of winning inherits that. It compares with the opponent on our pairs only.
- 300 pairs leave room for chance: a true share of 98 % shows up as 96.4 to 99.6 % in 95 of 100 tests.
- Not tested: other languages, answers that try to persuade the judge, and references that are wrong themselves.
