# Adapter contract

What an adapter is, how it is trained and checked here, and what the scoring server must answer. Values live in `config/latihan.json`.

## What the node scores

One text per answer, cut to 512 tokens, end of the answer first:

    ### Task:
    <question, first 400 characters>

    ### Reference:
    <reference answer, first 700 characters>

    ### Answer:
    <the answer being judged>

The reward is `logit[1] - logit[0]`. An adapter wins a pair when it scores the better answer strictly above the worse one.
The kit's own renderer builds this text; this repository does not reimplement it.

## The package

`lora-v2` safetensors, class `judgment`, rank 1 to 16 (8 here), attention query and value, plus the two-class head. Built by the kit at the commit
named in `config/latihan.json`, checked as `adapterbuild lora --score` does (`pelayan/semak`, decision D16). The registered hash is Keccak-256 of the bytes downloaded from the public URL.
The training record inside the package says where the data came from: pairs computed by code in this repository.

## Training pairs

- `prompt`, `truth`, `chosen`, `rejected`. Numbers, units, dates and yes/no decisions are computed by code; no language model writes a row.
- A second path, which does not import the first, computes the same value. Rows where the two disagree are dropped.
- `rejected` carries exactly one named error and code proves that it is wrong. `chosen` is worded differently from `truth` in at least half of the rows.
- At least 12 templates and 3,000 pairs for a family; 12,000 pairs for the shared start. Test pairs come from templates that training never sees.
- The kit's own dataset check must pass (`python -m float_runtime.train_adapter --check-data`).
- No row from the evaluation pool, ours or anyone's, and no question from the node is used.

### A generator

Three files with the same name, `<module>` being the slug with underscores (`umum` for the shared start):

- `penjana/<module>.py`, the first path: `KINDS` (field to number, unit, date or yes_no), `ERRORS` (error name to the one field it makes wrong) and
  `make(rng, template) -> Row`. Texts come from `penilai.pasangan.write`, which records which words state which field.
- `penjana/kedua/<module>.py`, the second path: `answer(facts) -> {field: value}`. Standard library only, and by another method than the first.
- `penjana/templat/<module>.yaml`: `train` and `test`, lists of templates with `id` and `prompt`, and `phrases` with the words for yes and no of each yes/no field.

The real generators write their texts with `penilai/bentuk.py`. A generator names one function for each kind of question; it returns a `Case`: the facts, the right values,
one wrong value for each named error, a form for each field, and the words of the question. The YAML file holds the wording under `shapes`: `sentences`, `phrases` and
`label` for each kind, and every template names its `shape`. Rules that keep the wording from giving the answer away:

- The reference, the right and the wrong answer draw from the same sentences and forms. A record such as `available: yes; check_out: 2027-05-08` is one of the forms.
- Either answer may repeat the wording of the reference (`data.writing`), so neither the closest nor the furthest answer is a rule that solves the set.
- Everything the answer depends on stands in the first 400 characters of the question, which is all the node shows.
- Phrases of yes and no must not need the question to be understood: ask "does it fit", never "should it be blocked".

After changing a generator, measure it again on the lab server (`ukur/data.sh`, then `ukur/data.py record`). `rekod/data.json` keeps the sizes, the kit's figures and the
token lengths, and a test compares its `digest` with the files.

`ujian/fikstur/contoh/` holds a complete small example. `penilai/pasangan.py` reads every claimed value back out of the text and drops a row when the two paths
disagree, a claim cannot be read, the reference or the right answer is wrong, the wrong answer has no error, two errors or another error than the named one,
a number, quantity, date or yes/no phrase is neither claimed nor in the question, or the question does not show the facts. The report counts the drops.
What it cannot see: a value from the question that is repeated next to the wrong noun. Units and their words are in `config/unit.json`.

    uv run python -m penilai.pasangan build <slug> --out data-besar/<slug>
    uv run python -m penilai.pasangan kit <slug> data-besar/<slug>/train.jsonl --kit <checkout> --python <interpreter with numpy and pyyaml>

The kit trains a word-counting probe on the answers alone. A unit, date format or phrase that only wrong answers use gives them away, so every form must
appear in right answers too. The kit's warnings count as failures here. Run it on the lab server for a full set.

## Training

    uv run python -m penilai.latih pack latih.pyz
    python3 kaggle/tolak.py hantar gantang-latih-<name> latih.pyz --jam <limit> [--dari <earlier kernel>] --hidup -- run <slug>...

One session trains the shared start on one GPU while the other scores the foundation on every family; then the families train, one on each GPU, from the shared start.
A family where the foundation already reaches `gate.skip_if_base_at_least` is skipped. Every part leaves `<slug>/step-<n>/adapter`, `run.json` and, for a family,
`base.json` and `scores.json`. `session.json` names the state of every part.

- A checkpoint is written every `training.checkpoint_steps` steps. A step depends only on its number and the weights before it, so a run that goes on after a crash
  ends with the same weights as one that was never cut.
- When time runs out the last step is saved and `finished` is false. That checkpoint can be exported, or continued by a new kernel that names the old one with `--dari`.
- A checkpoint of other data, another start or other settings is refused, never mixed in.
- `--shared-steps` and `--family-steps` shorten a trial. The record shows the steps, and a shortened start cannot be continued as a full one.

`scripts/gate-torch.sh` tests this with real torch on a tiny model.

## Export

    bash ukur/eksport.sh <session output> <slug>:<version>...

With `<slug>:<version>:<opponent.json>` the adapter that is active on the family is fetched and scored first. It runs on a machine with the kit, writes `<slug>-v<n>.safetensors` and `<slug>-v<n>.json` (the record for `rekod/adapter/`) and registers nothing. The training record in the
package says where the data came from. The engine the node runs scores `gate.engine_texts` of the held-out texts again; a difference above `gate.engine_tolerance` fails the adapter.
The record is written for a failing adapter too: read `verdict`. Any class but `judgment` is refused. An adapter that is active
on the family is the opponent (`--active` takes its scores); it may have another rank and train other parts than ours.

## Local gate before registering

On 300 held-out pairs, compare the adapter with its opponent: the adapter that is active on the family, or the foundation when there is none.
Draw 30 pairs 2,000 times (fixed seed). The share of draws where the adapter wins at least 2 more pairs than the opponent must be 0.7 or higher.
A family where the foundation already reaches 0.95 is skipped. Over the node's rounds with our adapters, these pairs were easier for ours than the hidden ones, and harder for the foundation. Every record says so.

## Registration

- `registerWasm(bytes32 hash, string url, string FAMILY, address fee, string runnableUrl)` on the family name, never on `<FAMILY>_GENERAL`.
- Dry run first, intent record on disk before sending, one sender at a time.
- Two per window, windows at least 3 hours apart. Send the second one only after the node has finished checking the first endpoint, or after 30 minutes: both share one queue.
- The node first asks the runnable URL for 30 texts (15 public pairs) and needs 70 % in the right order. Then it downloads the package,
  repeats the scores bit for bit, and runs up to 30 hidden pairs against the opponent. The adapter must win at least 2 more,
  or 1 more when the opponent missed one pair only (`effective_margin_pairs`; 2133 won with 28 against 27 of 28, 2004 was refused with 24 against 23 of 27).
  An exact tie goes to a tie-break of at most two rounds on other pairs, where a lead of 1 is enough (1905, 1965, 2112). The local gate counts on neither.
  Read from `eval` of these registrations on 28 December 2026.

`python -m penilai.daftar <slug>-v<n>` checks everything and sends nothing; `--hidup` sends. It refuses a record that did not pass the gate, a shortened trial run
(fewer planned steps than `training` asks for, in the family or in the shared start), an opponent that has changed since the measurement, a public address with other
bytes, a second adapter for a family that has one pending or active, and any chain but Ethereum Sepolia.

- The bond is 0.10 test USDC for each registration. It is minted and approved when missing.
- Every transaction names its highest price: twice the base fee plus `fee_margin_wei`. Only the base fee and the tip are paid. The fee is read before the intent line.
- The journal `state/adapter.jsonl` gets an `intent` line before the transaction and a `result` after it. After a crash the chain decides: the event is there, or the nonce
  went to another transaction, or the same registration is sent again with the same nonce, so that only one can ever count.
- `python -m penilai.pantau` asks the node and keeps every change. **Lost** means the hidden round, or fewer than 70 % of the public pairs in order. Every other refusal
  is **technical**: it is repaired and registered as a new version, whose bytes differ because the version stands in the header.
- When the first three decisions about quality are all losses, no new training starts. Everything else stays.

## The queue

    bash scripts/kitar.sh [--kering]

One round, started by a timer every ten minutes. It polls the node, collects finished kernels and exports, puts passing packages on the server, registers at most one,
and starts what is next in `config/barisan.json`. `--kering` only says what would start. A failing step never holds up the others.

- A kernel that ran out of time is continued by one with the next letter in its name, `continue_max` times. An entry with `"fresh": true` trains its families from the shared
  start again, which is needed after their data was repaired; a checkpoint of other data is refused otherwise.
- An export runs on another machine as a process of its own, in a new folder for every try. A package without a record, a lost process or a crash counts as a technical failure
  and is tried again up to `export.tries_max` times. It is never a loss. A machine without room is not counted at all.
- When another adapter became active on the family, it is fetched, scored on the same pairs, and the export is made again against it.
- `python -m penilai.kitar ulang <slug>` allows a new version after a technical refusal was repaired. `python -m penilai.pantau catat` copies the records with their
  registration ids and decisions to `rekod/adapter/`, and makes `rekod/inventori.json` from them: one unit for each registration, with `id`, `nama`, `intent`, `keadaan`,
  `why_distinct`, `access_url`, `versi` and `baseline`. `keadaan` is the node's word; `active` and `superseded` have won the family, and only `active` still holds it. The texts are in `config/inventori.json`.
- `state/gelombang-<n>-siap` appears when every family of a wave is registered or settled, `state/gelombang-<n>-diputuskan` when the node has decided about each of them.

What differs between machines comes from the environment, or from `state/kitar.env`: `GANTANG_WALLET`, `GANTANG_WALLET_LOCK`, `GANTANG_SEPARATION`, `GANTANG_RUNNER`,
`GANTANG_PUBLISH`, `GANTANG_NOTIFY`. The first lines of `penilai/daftar.py` and `penilai/kitar.py` describe them.

## Scoring server

One process loads the foundation once and serves every adapter:

- `POST /skor/<slug>` with `{"batch":[{"tokens":[...]}], "foundation_hash", "adapter_hash", "tokenizer_hash", "input_root"}`.
  Reply: `{"results":[{"score": <f32 bits as uint32>}], ...}` in order, plus the identity that was actually used. Same bits as the kit's `adapterexec`.
  A slug may have several versions: the one named by `adapter_hash` answers, or else the newest. A registered version keeps working after the next one arrives.
- A text that cannot be scored (no tokens, a token outside the vocabulary) gets `{"error": ...}` in its own place. A fault of the server is a 503 for the whole
  batch, because the node counts an item error against the adapter.
- 400 without a `batch` array, at most 100 items and 1 MiB. Requests wait in one queue, and the addresses in it take turns. A full queue answers 503, never a partial result.
- Finished scores are remembered by package and tokens. A batch that is sent again pays only for the texts that were not finished; one that is known in full is answered at once.
- `GET /adapter/<slug>-v<n>.safetensors`: immutable bytes. A new version is a new name.
- `GET /skor/healthz`: foundation hash, the list of loaded adapters, the reason for each refused file, and the queue.
- Packages are read from one folder, checked every few seconds. A file is refused when its name is not `<slug>-v<n>.safetensors`, when the package was built for another
  family or class, or when its bytes changed after it was loaded.
- `config/pelayan.json` holds the settings, `Dockerfile` the image; the foundation and the adapters are mounted. `scripts/gate-go.sh` runs the tests.
  `ukur/skor_sama.sh` compares the server with `adapterexec` on the real foundation.

### Running it

    bash deploy/model.sh state/skor/model      the foundation, 1.8 GB, every hash checked
    bash deploy/deploy.sh                      build the commit, start it, score two texts through the public address (--status, --undur)
    bash deploy/terbit.sh <package>            put one package on the running server; ends when the public address shows it

- `deploy/deploy.conf` holds the settings; `state/deploy/host.conf` changes them for one machine. A release waits for running batches first, and a failed one goes back by itself.
- The queue holds 20 batches, 15 of them for one address (`config/pelayan.json`); more gets a 503. The proxy lets one address send 30 a minute (`deploy/traefik.yaml`); more gets a 429. The node takes both as "try again" (decision D31).
- `foundation-only` is a package whose LoRA is zero: the foundation itself, for comparison. It is never registered.
- `python3 ukur/skor_sama.py live <https://host>` checks a running server, `burst 30 <endpoint>...` sends the longest batch of the node to
  every endpoint named, all at the same moment.

No redirect, no HTML in front of it, and no proxy that cuts requests at 100 seconds: a batch takes minutes.

## A GPU run

`kaggle/tolak.py hantar <name> <payload> --jam <limit>` pushes one private kernel: one file in (a `.py`, or a `.pyz` archive with its data), one folder out.
`kaggle/kernel.py` prepares the pinned kit and runs the payload with `KIT` (kit checkout), `BASE` (training weights; the tokenizer is next to it),
`KELUAR` (output folder), `HAD_SAAT` (seconds left) and `MASUK` (output of the kernel named with `--dari`). The kernel source, payload included, stays under 1 MB. `tuai` downloads the folder and books the measured hours.
Step size, precision and batch sizes are in `config/latihan.json` `training`; the reasons are in `docs/decisions/0001-training-place-and-step-size.md`.
