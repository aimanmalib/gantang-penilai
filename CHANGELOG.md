# Changelog

## Unreleased

- Fourteen adapters, version 1, one for each family in `config/latihan.json`.
- The scoring server, the pair generators, the training, the local gate and the registration tool.
- The scoring server keeps the node's batches in its own queue instead of refusing the third one, remembers finished scores, and scores three texts at once.
- `skrip/ulang.py` repeats the local test, `skrip/tanya.py` asks the live server.
