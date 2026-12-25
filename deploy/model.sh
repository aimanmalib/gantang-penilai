#!/usr/bin/env bash
# Fetch the foundation the server needs (1.8 GB) from its official release and check every file:  bash deploy/model.sh <folder>
# Release and identity come from config/latihan.json. Files that are already right are not fetched again.
set -euo pipefail
cd "$(dirname "$0")/.."
pin() { python3 -c 'import json, sys; print(json.load(open("config/latihan.json"))["kit"][sys.argv[1]])' "$1"; }
FROM="https://github.com/$(pin foundation_repo)/releases/download/$(pin foundation_release)"
IDENTITY=$(pin foundation_sha256)
mkdir -p "$1"
cd "$1"
curl -fsSL --retry 3 -o SHA256SUMS "$FROM/SHA256SUMS"
running=()
while read -r sum file; do
  if [ "$(sha256sum "$file" 2>/dev/null | cut -d' ' -f1)" = "$sum" ]; then continue; fi
  curl -fsSL --retry 3 -o "$file" "$FROM/$file" &
  running+=($!)
done <SHA256SUMS
for one in "${running[@]}"; do wait "$one"; done
sha256sum --quiet -c SHA256SUMS
[ "$(sha256sum foundation.json | cut -d' ' -f1)" = "$IDENTITY" ] || { echo "foundation.json is not the pinned foundation $IDENTITY" >&2; exit 1; }
echo "foundation $IDENTITY is in $1"
