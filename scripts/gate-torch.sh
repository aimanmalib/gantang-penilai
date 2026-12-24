#!/usr/bin/env bash
# Tests of the training code with real torch on a tiny model: bash scripts/gate-torch.sh [pytest arguments]
# KIT is a checkout of the kit with its foundation files, PYTHON an interpreter with the kit's requirements. The defaults are those of the lab server.
set -euo pipefail
cd "$(dirname "$0")/.."
export KIT="${KIT:-/cache/kit}" PYTHONDONTWRITEBYTECODE=1 HOME="${HOME_FOR_TESTS:-/tmp}"
PYTHON="${PYTHON:-/cache/venv/bin/python}"
UV="${UV:-/cache/uvbin/uv}"
tools=$(mktemp -d)
trap 'rm -rf "$tools"' EXIT
"$UV" pip install --quiet --python "$PYTHON" --target "$tools" pytest pytest-xdist
# One thread for each process: a container limited to 2 CPUs still sees every processor of the machine.
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
PYTHONPATH="$PWD:$tools" "$PYTHON" -m pytest -p no:cacheprovider -n "${GATE_WORKERS:-2}" --durations=5 "$@" ukur/uji_torch.py
