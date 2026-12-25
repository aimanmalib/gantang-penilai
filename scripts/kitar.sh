#!/usr/bin/env bash
# One round of the queue, for a timer: bash scripts/kitar.sh [--kering]. Rounds never overlap.
# state/kitar.env sets what differs between machines (see penilai/daftar.py and penilai/kitar.py); it is never committed.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p state
if [ -f state/kitar.env ]; then set -a; . state/kitar.env; set +a; fi
export PATH="$HOME/.local/bin:$PATH"
exec 9>state/kitar.lock
flock -n 9 || { echo "kitar: the round before is still running"; exit 0; }
uv run --frozen --quiet python -m penilai.kitar "$@"
