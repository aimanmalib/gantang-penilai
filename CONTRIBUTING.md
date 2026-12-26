# Contributing

You need [uv](https://docs.astral.sh/uv/). Go is needed only for the scoring server, and a GPU only for training.

```sh
bash scripts/gate.sh            # tests and lint; run it before every pull request
bash scripts/gate-go.sh         # when pelayan/ changes
uv run python skrip/ulang.py    # when a generator or the gate changes
```

- Values that may change belong in `config/`, wording of questions in `penjana/templat/`, code reads both.
- A generator has a second program that computes the same values by another method. The two never import each other.
- A changed generator has to be measured again (`docs/ADAPTER-CONTRACT.md`), otherwise its digest turns the gate red.
- Training data never comes from an evaluation pool or from questions of the node. A pull request that adds such rows is closed.
- Figures in the README come from `rekod/`: run `uv run python skrip/readme.py`, do not type them.
- A repaired bug gets a test that fails without the repair.
- Note a decision that others will ask about in `docs/02-DECISIONS.md`.

Your contribution is licensed under the [Apache License 2.0](LICENSE), and the [Code of Conduct](CODE_OF_CONDUCT.md) applies.
