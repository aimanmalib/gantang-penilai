#!/usr/bin/env bash
# Full-size data checks on the lab server (/cache holds the kit, its tokenizer and a Python with numpy): bash ukur/data.sh <slug>...
# Generators run side by side. Results go to $KELUAR; then: python ukur/data.py record <results>
set -euo pipefail
cd "$(dirname "$0")/.."
export HOME=/tmp OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
pids=()
for slug in "$@"; do
  /cache/venv/bin/python ukur/data.py measure "$slug" --kit /cache/kit --out "$KELUAR" >"$KELUAR/$slug.log" 2>&1 & pids+=($!)
done
bad=0
for p in "${pids[@]}"; do wait "$p" || bad=1; done
tail -n 4 "$KELUAR"/*.log
rm -f "$KELUAR"/*.train.jsonl
exit "$bad"
