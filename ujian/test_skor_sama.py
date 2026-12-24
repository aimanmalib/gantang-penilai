"""The comparison of two scoring endpoints, and the test adapter it uses."""
import hashlib
import importlib.util
import json
import pathlib
import struct

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def tool(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "ukur" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


skor_sama, adapter_uji = tool("skor_sama"), tool("adapter_uji")
ONE = {"bits": [1, 2], "adapter_hash": "aa", "seconds": 1.0}
TWO = {"bits": [3, 4], "adapter_hash": "bb", "seconds": 2.0}


def test_same_scores_pass_whatever_the_time():
    assert skor_sama.differences([{"a": ONE, "b": TWO}, {"a": ONE | {"seconds": 9.0}, "b": TWO}]) == []


@pytest.mark.parametrize("answers, said", [
    ([{"a": ONE, "b": TWO}, {"a": ONE | {"bits": [1, 3]}, "b": TWO}], "a differs in bits"),
    ([{"a": ONE, "b": TWO}, {"a": ONE, "b": TWO | {"adapter_hash": "aa"}}], "b differs in adapter_hash"),
    ([{"a": ONE, "b": TWO}, {"a": ONE}], "other adapters"),
    ([{"a": ONE, "b": ONE}, {"a": ONE, "b": ONE}], "keeping them apart"),
    ([{"a": ONE, "b": TWO}], "nothing to compare"),
    ([{}, {}], "nothing to compare"),
])
def test_a_difference_is_named(answers, said):
    assert any(said in line for line in skor_sama.differences(answers))


def test_the_test_adapter_is_a_whole_package():
    entries = {"head.weight": {"shape": [1024, 2], "data_offsets": [0, 8192]}, "head.bias": {"shape": [2], "data_offsets": [8192, 8200]}}
    text = json.dumps(entries).encode()
    head = struct.pack("<Q", len(text)) + text + bytes(8200)
    manifest = {"revision": "r", "tokenizer_sha256": "t", "max_tokens": 512}
    first, again, other = (adapter_uji.package(manifest, "f", head, "UJI", seed) for seed in (1, 1, 2))
    header, data = adapter_uji.read(first)
    spans = [e["data_offsets"] for name, e in header.items() if name != "__metadata__"]
    assert len(spans) == 24 * 2 * 2 + 2 and spans[0][0] == 0 and spans[-1][1] == len(data)
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:], strict=False))
    assert hashlib.sha256(first).digest() == hashlib.sha256(again).digest() != hashlib.sha256(other).digest()
    assert not any(adapter_uji.read(adapter_uji.package(manifest, "f", head, "UJI", 0))[1])
