# Changelog

## Unreleased

- Fourteen adapters, version 1, one for each family in `config/latihan.json`.
- The scoring server, the pair generators, the training, the local gate and the registration tool.
- The scoring server keeps the node's batches in its own queue instead of refusing the third one, remembers finished scores, and scores three texts at once.
- An independent test of all fourteen adapters: new types of question, answers that persuade, and a public set judged by people. `skrip/bebas.py` repeats it.
- The inventory and both READMEs tell an adapter that won and was replaced from one that is still active.
- Read from the node on 1 January 2027: all four adapters that won their family have been replaced since, and none is active. The READMEs say so in their first line.
- `skrip/ulang.py` repeats the local test, `skrip/tanya.py` asks the live server.
