"""Kaggle side of a GPU run: one file in, one folder out.

tolak.py fills PARAMS and pushes this script as a private kernel. It installs the pinned kit, fetches the foundation's
training weights, then runs the payload (a .py file or a .pyz archive) with these environment variables:

  KIT       checkout of the baseline kit at the pinned commit
  BASE      folder with the training weights and tokenizer
  KELUAR    output folder; everything written there comes back
  HAD_SAAT  seconds the payload may use
  MASUK     output folder of the earlier kernel named with --dari; empty without one
"""
import base64
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

PARAMS = {}

START = time.time()
WORK = pathlib.Path("/tmp/kerja")
OUT = pathlib.Path("/kaggle/working/keluar")


def sh(command, **kw):
    return subprocess.Popen(["bash", "-euo", "pipefail", "-c", command], **kw)


def earlier(root: pathlib.Path) -> str:
    """The output folder of the mounted kernel. Every run of this script leaves a kernel.json there."""
    found = sorted(root.rglob("kernel.json"))
    if len(found) != 1:
        raise RuntimeError(f"{len(found)} earlier outputs under {root}, one is expected")
    return str(found[0].parent)


def main() -> int:
    p, times = PARAMS, {}
    masuk = earlier(pathlib.Path("/kaggle/input")) if p["earlier"] else ""
    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    kit, base, venv = WORK / "kit", WORK / "foundation" / "training-base", WORK / "venv"
    base.mkdir(parents=True)
    release = f"https://github.com/{p['foundation_repo']}/releases/download/{p['foundation_release']}"
    fetch = "curl -fsSL --retry 3 -o"
    jobs = {
        "weights": sh(f"{fetch} {base}/model.safetensors {release}/model.safetensors"),
        "small files": sh(f"{fetch} {base}/config.json {release}/config.json; "
                          f"for f in foundation.json head.safetensors tokenizer.json; do {fetch} {base.parent}/$f {release}/$f; done"),
        "environment": sh(
            f"git clone -q https://github.com/{p['kit_repo']} {kit}; git -C {kit} checkout -q {p['kit_commit']}; "
            # --python names the target: the Kaggle image tells uv to install into the system interpreter
            f"command -v uv >/dev/null || pip install -q uv; uv venv -q --python 3.12 {venv}; into='uv pip install -q --python {venv}/bin/python'; "
            f"$into --index-url {p['torch_index']} torch=={p['torch']}; $into -r {kit}/requirements.txt; "
            f"{venv}/bin/python -c 'import torch, peft, transformers.models.deberta_v2.modeling_deberta_v2; assert torch.cuda.is_available()'"),
    }
    failed = [name for name, job in jobs.items() if job.wait() != 0]
    times["setup_s"] = round(time.time() - START, 1)
    code = 1
    if failed:
        print("setup failed:", ", ".join(failed), flush=True)
    elif hashlib.sha256((base.parent / "foundation.json").read_bytes()).hexdigest() != p["foundation_sha256"]:
        print("foundation.json is not the pinned foundation", flush=True)
    else:
        payload = WORK / p["payload_name"]
        payload.write_bytes(base64.b64decode(p["payload"]))
        left = int(p["seconds"] - (time.time() - START) - p["closing_seconds"])
        env = dict(os.environ, KIT=str(kit), BASE=str(base), KELUAR=str(OUT), HAD_SAAT=str(left), MASUK=masuk, PYTHONUNBUFFERED="1")
        try:
            code = subprocess.run([f"{venv}/bin/python", str(payload), *p["args"]], env=env, timeout=left).returncode
        except subprocess.TimeoutExpired:
            code = 124
    times.update(total_s=round(time.time() - START, 1), code=code)
    (OUT / "kernel.json").write_text(json.dumps(times))
    print("kernel", json.dumps(times), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
