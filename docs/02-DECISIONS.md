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
