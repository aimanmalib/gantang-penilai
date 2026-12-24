"""Writes a test adapter for the real foundation: random small weights, no training. Standard library only.

  python3 ukur/adapter_uji.py <foundation folder> <FAMILY> <seed> <out.safetensors>      seed 0 = all LoRA weights zero, the foundation itself

It checks the scoring server (same bits as the kit, adapters kept apart). It is never registered.
"""
from __future__ import annotations

import array
import json
import pathlib
import random
import struct
import sys

LAYERS, HIDDEN, RANK, TARGETS = 24, 1024, 8, ("attn.query", "attn.value")
SPREAD = 0.02


def read(raw: bytes) -> tuple[dict, bytes]:
    size = struct.unpack("<Q", raw[:8])[0]
    return json.loads(raw[8 : 8 + size]), raw[8 + size :]


def package(manifest: dict, manifest_sha256: str, head: bytes, family: str, seed: int) -> bytes:
    rng = random.Random(seed)
    tensors = {}
    for layer in range(LAYERS):
        for target in TARGETS:
            for part, shape in (("A", [HIDDEN, RANK]), ("B", [RANK, HIDDEN])):
                values = array.array("f", (rng.gauss(0, SPREAD) if seed else 0.0 for _ in range(HIDDEN * RANK)))
                tensors[f"lora.{layer}.{target}.{part}"] = (shape, values.tobytes())
    entries, data = read(head)
    for name in ("head.weight", "head.bias"):
        start, end = entries[name]["data_offsets"]
        tensors[name] = (entries[name]["shape"], data[start:end])
    header = {"__metadata__": {
        "format_version": "2", "abi": "lora-v2", "class": "judgment", "intent": family, "foundation_hash": manifest_sha256,
        "foundation_version": manifest["revision"], "tokenizer_hash": manifest["tokenizer_sha256"], "rank": str(RANK), "alpha": str(2 * RANK),
        "target_modules": json.dumps(TARGETS), "max_tokens": str(manifest["max_tokens"])}}
    at = 0
    for name, (shape, raw) in tensors.items():
        header[name] = {"dtype": "F32", "shape": shape, "data_offsets": [at, at + len(raw)]}
        at += len(raw)
    text = json.dumps(header).encode()
    return struct.pack("<Q", len(text)) + text + b"".join(raw for _, raw in tensors.values())


if __name__ == "__main__":
    import hashlib

    folder, family, seed, out = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), pathlib.Path(sys.argv[4])
    raw = (folder / "foundation.json").read_bytes()
    out.write_bytes(package(json.loads(raw), hashlib.sha256(raw).hexdigest(), (folder / "head.safetensors").read_bytes(), family, seed))
