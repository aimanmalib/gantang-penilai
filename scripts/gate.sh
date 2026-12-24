#!/usr/bin/env bash
# Everything that has to pass before a commit. Needs only uv; no test touches the network, a GPU or the model.
set -euo pipefail
cd "$(dirname "$0")/.."

fail() { echo "gate: $*" >&2; exit 1; }

uv sync --frozen --quiet

# Training data never comes from the evaluation pool.
if grep -rnE --include='*.py' --include='*.yaml' 'evalpool|/api/miners' penjana; then fail "a generator reads the node"; fi

uv run --frozen --quiet ruff check --quiet . &
lint=$!
uv run --frozen --quiet pytest -n "${GATE_WORKERS:-2}" || { wait "$lint" || true; fail "tests failed"; }
wait "$lint" || fail "lint failed"
echo "gate: passed"
