#!/usr/bin/env bash
# Put one package on the running server:  bash deploy/terbit.sh <folder>/<slug>-v<n>.safetensors
# Ends with 0 once the public address shows it as loaded. A published name never changes its bytes: a new package needs a new version.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
# shellcheck disable=SC1091
. "$ROOT/deploy/deploy.conf"
# shellcheck disable=SC1091
if [ -r "$ROOT/state/deploy/host.conf" ]; then . "$ROOT/state/deploy/host.conf"; fi
die() { printf 'terbit: %s\n' "$*" >&2; exit 1; }

name=$(basename "${1:?usage: terbit.sh <package>}")
[[ $name =~ ^[a-z0-9]+(-[a-z0-9]+)*-v[1-9][0-9]*\.safetensors$ ]] || die "$name is not <slug>-v<n>.safetensors"
[ -s "$1" ] || die "$1 is missing or empty"
target="$ADAPTERS_DIR/$name"
if [ -e "$target" ]; then
  cmp -s "$1" "$target" || die "$name is already published with other bytes"
else
  # The server looks at *.safetensors only, so it never sees half a file.
  half=$(mktemp "$ADAPTERS_DIR/.half.XXXXXX")
  trap 'rm -f "$half"' EXIT
  cp "$1" "$half"
  chmod 644 "$half"
  mv "$half" "$target"
fi
for ((i = 0; i < SHOWN_TRIES; i++)); do
  answer=$(curl -fsS --max-time 10 "https://$HOST/skor/healthz" 2>/dev/null || true)
  if grep -F "\"package\":\"/adapter/$name\"" <<<"$answer" >/dev/null; then echo "terbit: https://$HOST/adapter/$name"; exit 0; fi
  # The reason stands behind the file name in "refused".
  if reason=$(grep -oE "\"$name\":\"([^\"\\]|\\\\.)*\"" <<<"$answer"); then
    rm -f "$target"  # it was never served, and a refused file would fail the next release
    die "refused by the server: $reason"
  fi
  sleep "$SHOWN_WAIT_S"
done
die "the server does not show $name yet"
