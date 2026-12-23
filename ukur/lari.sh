#!/usr/bin/env bash
# Training seconds: SPEC='1:2 1:5 1:14 0:2 0:5' bash lari.sh. Scoring seconds only: bash lari.sh.
# Runs on the lab machine; /cache keeps the kit, model, Go and venv between runs.
set -euo pipefail
exec > >(tee "$KELUAR/log.txt") 2>&1
t0=$(date +%s); tik(){ echo "[$(( $(date +%s)-t0 ))s] $*"; }
C=/cache; ls -d $C; nproc
id -u; which gcc git curl python3; export HOME=/tmp UV_CACHE_DIR=$C/uv UV_PYTHON_INSTALL_DIR=$C/py; [ -x $C/uvbin/uv ] || curl -fsSL https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=$C/uvbin UV_NO_MODIFY_PATH=1 sh >/dev/null 2>&1; tik uv
[ -d $C/kit ] || { git clone -q https://github.com/telegraphprotocol/telegraph-wasm-baseline $C/kit; git -C $C/kit checkout -q 702b82c; }
( cd $C/kit; [ -s foundation/training-base/model.safetensors ] || bash scripts/download-foundation.sh foundation --training-base >"$KELUAR/muat.log" 2>&1; tik foundation ) & a=$!
( [ -x $C/go/bin/go ] || curl -fsSL https://go.dev/dl/go1.25.7.linux-amd64.tar.gz | tar xz -C $C; cd $C/kit; export GOPATH=$C/gopath GOCACHE=$C/gocache; $C/go/bin/go build -o adapterbuild ./cmd/adapterbuild; $C/go/bin/go build -o adapterexec ./cmd/adapterexec; tik go ) & b=$!
( [ -x $C/venv/bin/python ] || $C/uvbin/uv venv -q --python 3.12 $C/venv; export VIRTUAL_ENV=$C/venv; $C/uvbin/uv pip install -q --index-url https://download.pytorch.org/whl/cpu 'torch==2.8.0'; $C/uvbin/uv pip install -q -r $C/kit/requirements.txt; tik pip ) & c=$!
wait $a; wait $b; wait $c
$C/venv/bin/python -c 'import transformers.models.deberta_v2.modeling_deberta_v2, torch; print("IMPORT-OK", torch.__version__)'
du -shL $C/kit/foundation $C/venv; free -g | sed -n 2p
$C/venv/bin/python "$KERJA/saat.py" $C/kit $C/kit/foundation/training-base "${THREADS:-2}" /tmp/ad ${SPEC-}; tik latih
cd $C/kit
$C/venv/bin/python tools/minicheck/export_adapter.py --peft /tmp/ad --manifest foundation/foundation.json --class judgment --intent HOTEL_AVAILABILITY --max-tokens 512 --out /tmp/x.safetensors; ls -l /tmp/x.safetensors; tik eksport
export FOUNDATION_MODEL_PATH=$PWD/foundation/foundation.json FOUNDATION_MODEL_HASH=ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726 FOUNDATION_MODEL_VERSION=minicheck-deberta-v3-large FOUNDATION_ENGINE_WASM_PATH=$PWD/foundation/foundation_engine.wasm FOUNDATION_ENGINE_WASM_HASH=7927d9c857e575ac21b3f2a7b6d5b2fa0d1af8f2c8dd68ef75078ff56ef9a5e8
for n in 1; do
  p=""
  s=$(date +%s); $p ./adapterexec --package /tmp/x.safetensors --listen 127.0.0.1:8080 >/tmp/e$n.log 2>&1 & e=$!
  until curl -s -o /dev/null http://127.0.0.1:8080/; do kill -0 $e; sleep 1; done; echo "muat($n cpu) $(( $(date +%s)-s )) s"
  python3 "$KERJA/skor.py" cpu$n; grep VmHWM /proc/$e/status; kill $e; wait $e || true
done; tik tamat
