#!/usr/bin/env bash
# Exports trained adapters on the lab server (/cache holds the kit, the foundation and a Python with torch), one after the other:
#   bash ukur/eksport.sh <session output> <slug>:<version>[:<opponent.json>]...
# With an opponent (written by penilai/kerja.py), the adapter that holds the family is fetched, scored on the same pairs first and is the one to beat.
# Packages and records go to $KELUAR. Exit code 1 when one of them was refused.
set -euo pipefail
cd "$(dirname "$0")/.."
export HOME=/tmp PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
run=$1; shift
export GOTOOLCHAIN=local GOFLAGS=-mod=readonly GOPATH=/cache/gopath GOCACHE=/cache/gocache
(cd pelayan && /cache/go/bin/go build -o /tmp/semak ./semak)
python=/cache/venv/bin/python kit=/cache/kit
one() {
  local slug version active opponent=()
  IFS=: read -r slug version active <<<"$1"
  if [ -n "$active" ]; then
    active=$("$python" -m penilai.nod "$active" /tmp/lawan) || return 1
    "$python" -m penilai.nilai score "$active" "$slug" --kit "$kit" --base "$kit/foundation/training-base" --out "$KELUAR/active" --as active || return 1
    opponent=(--active "$KELUAR/active/$slug/active.json")
  fi
  "$python" -m penilai.eksport "$slug" --run "$run" --version "$version" --kit "$kit" --checker /tmp/semak --out "$KELUAR" "${opponent[@]}"
}
bad=0
for each in "$@"; do one "$each" || bad=1; done
exit "$bad"
