# Third-party code, models and services

No third-party source file is copied into this repository. It uses:

| What | Licence | Used for |
|---|---|---|
| [telegraph-wasm-baseline](https://github.com/telegraphprotocol/telegraph-wasm-baseline), commit `702b82c` | MIT | renders the text, defines the training loss, writes packages; its Go runtime scores in `pelayan/` |
| [telegraph-foundation](https://github.com/telegraphprotocol/telegraph-foundation), release `minicheck-deberta-v3-large-512-with-ref-v1-with-training-base` | MIT, as its notice says | the model that every adapter changes; fetched and checked by hash, never stored here |
| [MiniCheck-DeBERTa-v3-Large](https://huggingface.co/lytang/MiniCheck-DeBERTa-v3-Large) by Liyan Tang and the MiniCheck authors | MIT | the model the foundation derives from ("MiniCheck: Efficient Fact-Checking of LLMs on Grounding Documents", EMNLP 2024) |
| [go-ethereum](https://github.com/ethereum/go-ethereum) | LGPL-3.0 (library) | Keccak-256 in the tests of the scoring server; a dependency of the kit |
| [Wasmtime for Go](https://github.com/bytecodealliance/wasmtime-go) | Apache-2.0 with LLVM exception | runs the engine; comes with the kit |
| [QA-Eval](https://github.com/wangcunxiang/QA-Eval), commit `90007d3`, by Cunxiang Wang and others | Apache-2.0 | 100 pairs of the independent test ("Evaluating Open-QA Evaluation", NeurIPS 2023); fetched and checked by hash, never stored here |
| [PyTorch](https://github.com/pytorch/pytorch), [Transformers](https://github.com/huggingface/transformers), [PEFT](https://github.com/huggingface/peft) | BSD-3-Clause, Apache-2.0, Apache-2.0 | training, on the GPU machine only |
| [PyYAML](https://github.com/yaml/pyyaml) | MIT | reads the templates |
| [Tokenizers](https://github.com/huggingface/tokenizers) | Apache-2.0 | `skrip/tanya.py` only |
| [pytest](https://github.com/pytest-dev/pytest), [pytest-xdist](https://github.com/pytest-dev/pytest-xdist), [Ruff](https://github.com/astral-sh/ruff) | MIT | tests and lint |
| [Playwright](https://github.com/microsoft/playwright-python) | Apache-2.0 | makes the pictures of the README |

Exact versions are in `uv.lock`, `pelayan/go.sum` and `config/latihan.json`.

Services: GPU hours of [Kaggle](https://www.kaggle.com) (free quota), Ethereum Sepolia, and the Telegraph test node.

`rekod/kelas.json` and `ujian/fikstur/intent/` hold public answers of the Telegraph test node: the names, classes and field descriptions of intents.
The adapter that was active on `SOCIAL_BOT_DETECTION` (registration 1021) was downloaded once from its public address to be the opponent in the test. So was the one on `FLIGHT_AVAILABILITY` (registration 1965), for the independent test. Neither is part of this repository.
