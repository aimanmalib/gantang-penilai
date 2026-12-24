#!/usr/bin/env bash
# Exports trained adapters on the lab server (/cache holds the kit, the foundation and a Python with torch), one after the other:
#   bash ukur/eksport.sh <session output> <slug>:<version>...
# Packages and records go to $KELUAR. Exit code 1 when one of them was refused.
set -euo pipefail
cd "$(dirname "$0")/.."
export HOME=/tmp PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS="${OMP_NUM_THREADS:-2}"
run=$1; shift
export GOTOOLCHAIN=local GOFLAGS=-mod=readonly GOPATH=/cache/gopath GOCACHE=/cache/gocache
(cd pelayan && /cache/go/bin/go build -o /tmp/semak ./semak)
bad=0
for one in "$@"; do
  /cache/venv/bin/python -m penilai.eksport "${one%:*}" --run "$run" --version "${one#*:}" --kit /cache/kit --checker /tmp/semak --out "$KELUAR" || bad=1
done
exit "$bad"
