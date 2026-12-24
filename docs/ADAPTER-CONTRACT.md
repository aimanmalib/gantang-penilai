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

It runs on a machine with the kit, writes `<slug>-v<n>.safetensors` and `<slug>-v<n>.json` (the record for `rekod/adapter/`) and registers nothing. The training record in the
package says where the data came from. The engine the node runs scores `gate.engine_texts` of the held-out texts again; a difference above `gate.engine_tolerance` fails the adapter.
The record is written for a failing adapter too: read `verdict`. Any class but `judgment` is refused. When an adapter is active on the family, score it with
`python -m penilai.nilai score <package> <slug> …` and pass that sheet with `--active`: it is then the opponent.

## Local gate before registering

On 300 held-out pairs, compare the adapter with its opponent: the adapter that is active on the family, or the foundation when there is none.
Draw 30 pairs 2,000 times (fixed seed). The share of draws where the adapter wins at least 2 more pairs than the opponent must be 0.7 or higher.
A family where the foundation already reaches 0.95 is skipped. These pairs are easier than the hidden ones, and every record says so.

## Registration

- `registerWasm(bytes32 hash, string url, string FAMILY, address fee, string runnableUrl)` on the family name, never on `<FAMILY>_GENERAL`.
- Dry run first, intent record on disk before sending, one sender at a time.
- Two per window, windows at least 3 hours apart. Send the second one only after the node has finished checking the first endpoint, or after 30 minutes: one batch of 30 long texts takes about 14 minutes on 2 CPUs, and both share one queue.
- The node first asks the runnable URL for 30 texts (15 public pairs) and needs 70 % in the right order. Then it downloads the package,
  repeats the scores bit for bit, and runs 30 hidden pairs against the opponent. The adapter must win at least 2 more.

## Scoring server

One process loads the foundation once and serves every adapter:

- `POST /skor/<slug>` with `{"batch":[{"tokens":[...]}], "foundation_hash", "adapter_hash", "tokenizer_hash", "input_root"}`.
  Reply: `{"results":[{"score": <f32 bits as uint32>}], ...}` in order, plus the identity that was actually used. Same bits as the kit's `adapterexec`.
  A slug may have several versions: the one named by `adapter_hash` answers, or else the newest. A registered version keeps working after the next one arrives.
- A text that cannot be scored (no tokens, a token outside the vocabulary) gets `{"error": ...}` in its own place. A fault of the server is a 503 for the whole
  batch, because the node counts an item error against the adapter.
- 400 without a `batch` array, at most 100 items and 1 MiB. Requests wait in one queue. A full queue answers 503, never a partial result.
- `GET /adapter/<slug>-v<n>.safetensors`: immutable bytes. A new version is a new name.
- `GET /skor/healthz`: foundation hash, the list of loaded adapters, the reason for each refused file, and the queue.
- Packages are read from one folder, checked every few seconds. A file is refused when its name is not `<slug>-v<n>.safetensors`, when the package was built for another
  family or class, or when its bytes changed after it was loaded.
- `config/pelayan.json` holds the settings, `Dockerfile` the image; the foundation and the adapters are mounted. `scripts/gate-go.sh` runs the tests.
  `ukur/skor_sama.sh` compares the server with `adapterexec` on the real foundation.

No redirect, no HTML in front of it, and no proxy that cuts requests at 100 seconds: a batch takes minutes.

## A GPU run

`kaggle/tolak.py hantar <name> <payload> --jam <limit>` pushes one private kernel: one file in (a `.py`, or a `.pyz` archive with its data), one folder out.
`kaggle/kernel.py` prepares the pinned kit and runs the payload with `KIT` (kit checkout), `BASE` (training weights; the tokenizer is next to it),
`KELUAR` (output folder), `HAD_SAAT` (seconds left) and `MASUK` (output of the kernel named with `--dari`). The kernel source, payload included, stays under 1 MB. `tuai` downloads the folder and books the measured hours.
Step size, precision and batch sizes are in `config/latihan.json` `training`; the reasons are in `docs/decisions/0001-training-place-and-step-size.md`.
