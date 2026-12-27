#!/usr/bin/env bash
# Scores the independent test on the lab server (/cache holds the kit, the foundation and a Python with torch):
#   bash ukur/bebas.sh <judge>:<slug>[,<slug>...]...        see ukur/bebas/skor.py
# The folder must hold NQ.json of QA-Eval (address and hash in config/bebas.json) and the packages. One file of scores for each judge goes to $KELUAR.
set -euo pipefail
cd "$(dirname "$0")/.."
export HOME=/tmp PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
/cache/venv/bin/python -m ukur.bebas.skor --kit /cache/kit --out "$KELUAR" --public NQ.json "$@"
