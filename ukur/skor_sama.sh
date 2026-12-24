#!/usr/bin/env bash
# Scores two test adapters on the real foundation, on the lab server (/cache holds the kit, the model and Go):
#   bash ukur/skor_sama.sh kit            with the kit's adapterexec, one adapter after the other
#   bash ukur/skor_sama.sh server <lanes> with our server, both adapters asked at the same time
# Writes $KELUAR/bits.json. Then compare: python3 ukur/skor_sama.py same <kit>/bits.json <server>/bits.json
set -euo pipefail
cd "$(dirname "$0")/.."
MODEL=/cache/kit/foundation
export HOME=/tmp GOTOOLCHAIN=local PATH=/cache/go/bin:$PATH
hash_of() { sha256sum "$1" | cut -d' ' -f1; }
until_up() { until curl -s -o /dev/null "$1"; do kill -0 "$2"; sleep 1; done; }
finish() { echo "$1: loaded in $2 s, $(grep VmHWM "/proc/$3/status")"; kill "$3"; wait "$3" || true; }

mkdir -p /tmp/adapters
n=0
for slug in uji-satu uji-dua; do
  n=$((n + 1)); family=$(tr 'a-z-' 'A-Z_' <<<"$slug")
  python3 ukur/adapter_uji.py "$MODEL" "$family" $n "/tmp/adapters/$slug-v1.safetensors" &
done
wait

if [ "$1" = kit ]; then
  export FOUNDATION_MODEL_PATH=$MODEL/foundation.json FOUNDATION_ENGINE_WASM_PATH=$MODEL/foundation_engine.wasm FOUNDATION_MODEL_VERSION=kit
  FOUNDATION_MODEL_HASH=$(hash_of "$FOUNDATION_MODEL_PATH"); FOUNDATION_ENGINE_WASM_HASH=$(hash_of "$FOUNDATION_ENGINE_WASM_PATH")
  export FOUNDATION_MODEL_HASH FOUNDATION_ENGINE_WASM_HASH
  for slug in uji-satu uji-dua; do
    t=$SECONDS
    /cache/kit/adapterexec --package "/tmp/adapters/$slug-v1.safetensors" --listen 127.0.0.1:8080 2>"$KELUAR/$slug.log" & pid=$!
    until_up http://127.0.0.1:8080/ $pid; t=$((SECONDS - t))
    python3 ukur/skor_sama.py ask "/tmp/$slug.json" "$slug=http://127.0.0.1:8080/"
    finish "$slug" $t $pid
  done
  python3 -c 'import json,sys; print(json.dumps({k: v for p in sys.argv[1:] for k, v in json.load(open(p)).items()}))' /tmp/uji-*.json >"$KELUAR/bits.json"
else
  (cd pelayan && go build -o /tmp/gantang-skor .)
  sed "s/\"lanes\": [0-9]*/\"lanes\": $2/" config/pelayan.json >/tmp/pelayan.json
  t=$SECONDS
  /tmp/gantang-skor -config /tmp/pelayan.json -model "$MODEL" -adapters /tmp/adapters -listen 127.0.0.1:8080 2>"$KELUAR/server.log" & pid=$!
  until_up http://127.0.0.1:8080/skor/healthz $pid; t=$((SECONDS - t))
  /tmp/gantang-skor -check http://127.0.0.1:8080/skor/healthz
  python3 ukur/skor_sama.py ask "$KELUAR/bits.json" uji-satu=http://127.0.0.1:8080/skor/uji-satu uji-dua=http://127.0.0.1:8080/skor/uji-dua
  finish "$2 lanes" $t $pid
fi
