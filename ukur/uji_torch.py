"""Training and scoring with real torch on a tiny model of the same kind. Runs on the lab server (scripts/gate-torch.sh); the gate has no torch.

The kit comes from env KIT. Its tokenizer is the real one, the model has two small layers with random weights.
"""
import json
import os
import pathlib
import struct
import types

import pytest
import torch
from peft import LoraConfig, TaskType, get_peft_model
from transformers import DebertaV2Config, DebertaV2ForSequenceClassification

from penilai import eksport, latih, model, tetapan

KIT = pathlib.Path(os.environ["KIT"])
kit = model.load_kit(KIT)
TRAINING = tetapan.load()["training"] | {"score_batch": 5}
TOK = kit.load_foundation_tokenizer(KIT / "foundation" / "training-base")
PAIRS = [kit._pair(f"Is {n} more than {n // 2}?", f"Yes, by {n - n // 2}" + " indeed" * (n % 5), f"No, {n // 3} is the answer.", 0.0, f"{n} is more.") for n in range(20, 44)]


def tiny():
    torch.manual_seed(0)
    net = DebertaV2ForSequenceClassification(DebertaV2Config(
        vocab_size=128100, hidden_size=32, num_hidden_layers=2, num_attention_heads=2, intermediate_size=48, max_position_embeddings=512, relative_attention=True,
        position_buckets=32, norm_rel_ebd="layer_norm", share_att_key=True, pos_att_type=["p2c", "c2p"], position_biased_input=False, type_vocab_size=0,
        num_labels=2, pad_token_id=TOK.pad_token_id, pooler_hidden_size=32))
    return get_peft_model(net, LoraConfig(task_type=TaskType.SEQ_CLS, r=TRAINING["lora_rank"], lora_alpha=TRAINING["lora_alpha"], lora_dropout=TRAINING["dropout"],
                                          target_modules=["query_proj", "value_proj"], modules_to_save=["classifier"]))


def learner(net, steps=7):
    return model.Learner(kit, net, TOK, TRAINING | {"learning_rate": 0.01}, 3, lambda s: latih.rate(s, steps, TRAINING["warmup_share"]))


def weights(folder):
    return (latih.checkpoint(folder) / "adapter" / "adapter_model.safetensors").read_bytes()


PLAN = latih.Plan(7, 8, 1, 3, {"run": 1})


def test_a_run_that_was_cut_ends_with_the_same_weights(tmp_path):
    latih.train(learner(tiny()), PAIRS, PLAN, tmp_path / "whole", float("inf"))
    broken = learner(tiny())
    real, broken.step = broken.step, lambda n, p: real(n, p) if n < 5 else (_ for _ in ()).throw(KeyboardInterrupt)
    with pytest.raises(KeyboardInterrupt):
        latih.train(broken, PAIRS, PLAN, tmp_path / "cut", float("inf"))
    assert latih.checkpoint(tmp_path / "cut").name == "step-000003"
    latih.train(learner(tiny()), PAIRS, PLAN, tmp_path / "cut", float("inf"))
    assert weights(tmp_path / "cut") == weights(tmp_path / "whole")


def test_training_changes_the_scores_and_a_family_starts_from_the_shared_start(tmp_path):
    net = tiny()
    before = model.score(kit, net, TOK, PAIRS, TRAINING)
    latih.train(learner(net), PAIRS, PLAN, tmp_path, float("inf"))
    after = model.score(kit, net, TOK, PAIRS, TRAINING)
    assert before != after
    fresh = tiny()
    assert model.score(kit, fresh, TOK, PAIRS, TRAINING) == before
    model.put_adapter(fresh, latih.checkpoint(tmp_path) / "adapter")
    assert model.score(kit, fresh, TOK, PAIRS, TRAINING) == after


def test_scores_keep_their_pair_whatever_the_batch(tmp_path):
    net = tiny()
    alone = [model.score(kit, net, TOK, [p], TRAINING)[0] for p in PAIRS]
    for one, together in zip(alone, model.score(kit, net, TOK, PAIRS, TRAINING), strict=True):
        assert one == pytest.approx(together, abs=1e-5)


def test_the_package_scores_like_the_checkpoint(tmp_path):
    """The kit's exporter, our header, and back into the model."""
    import sys

    sys.path.insert(0, str(KIT / "tools" / "minicheck"))
    import export_adapter
    import lorav2

    net = tiny()
    latih.train(learner(net), PAIRS, PLAN, tmp_path, float("inf"))
    expected = model.score(kit, net, TOK, PAIRS, TRAINING)
    tensors, rank, alpha, targets = export_adapter.convert(latih.checkpoint(tmp_path) / "adapter", 2, 32)
    target = tmp_path / "x.safetensors"
    lorav2.write_lora_v2(target, tensors=tensors, rank=rank, alpha=alpha, targets=targets, cls="judgment", intent="HOTEL_AVAILABILITY", foundation_hash="0",
                         foundation_version="v", tokenizer_hash="0", max_tokens=512)
    raw = target.read_bytes()
    same = eksport.with_record(raw, {"family": "HOTEL_AVAILABILITY"}, 1)
    target.write_bytes(same)
    size = struct.unpack("<Q", same[:8])[0]
    assert json.loads(same[8:8 + size])["__metadata__"]["training"] and (8 + size) % 8 == 0
    fresh = tiny()
    model.put_adapter(fresh, target)
    assert model.score(kit, fresh, TOK, PAIRS, TRAINING) == expected


def test_a_package_with_more_parts_and_another_rank_is_scored(tmp_path):
    """An opponent may train every part the node accepts; ours trains two."""
    import sys

    sys.path.insert(0, str(KIT / "tools" / "minicheck"))
    import export_adapter
    import lorav2

    plain = tiny().unload()
    before = model.score(kit, plain, TOK, PAIRS, TRAINING)
    other = get_peft_model(plain, LoraConfig(task_type=TaskType.SEQ_CLS, r=4, lora_alpha=12, modules_to_save=["classifier"],
                                             target_modules=["query_proj", "key_proj", "value_proj", "attention.output.dense"]))
    torch.manual_seed(3)
    with torch.no_grad():
        for name, weight in other.named_parameters():
            if "lora_" in name or "modules_to_save" in name:
                weight += 0.2 * torch.randn_like(weight)
    expected = model.score(kit, other, TOK, PAIRS, TRAINING)
    assert max(abs(a - b) for old, new in zip(before, expected, strict=True) for a, b in zip(old, new, strict=True)) > 0.01
    other.save_pretrained(tmp_path / "adapter")
    tensors, rank, alpha, targets = export_adapter.convert(tmp_path / "adapter", 2, 32)
    target = tmp_path / "x.safetensors"
    lorav2.write_lora_v2(target, tensors=tensors, rank=rank, alpha=alpha, targets=targets, cls="judgment", intent="HOTEL_AVAILABILITY", foundation_hash="0",
                         foundation_version="v", tokenizer_hash="0", max_tokens=512)
    assert (rank, len(targets)) == (4, 4)
    fresh = tiny()
    model.put_adapter(fresh, target)
    for one, wanted in zip(model.score(kit, fresh, TOK, PAIRS, TRAINING), expected, strict=True):
        assert one == pytest.approx(wanted, abs=1e-4)


def test_an_adapter_of_another_shape_is_refused(tmp_path):
    latih.train(learner(tiny()), PAIRS, PLAN, tmp_path, float("inf"))
    folder = latih.checkpoint(tmp_path) / "adapter"
    from safetensors.torch import load_file, save_file

    some = load_file(str(folder / "adapter_model.safetensors"))
    some.pop(next(k for k in some if "lora_A" in k))
    save_file(some, str(folder / "adapter_model.safetensors"))
    with pytest.raises(ValueError, match="trained parts"):
        model.put_adapter(tiny(), folder)


def test_rows_become_what_the_node_shows():
    row = types.SimpleNamespace(prompt="Q?", truth=types.SimpleNamespace(text="T"), chosen=types.SimpleNamespace(text="good"), rejected=types.SimpleNamespace(text="bad"))
    assert model.texts(kit, model.as_pairs(kit, [row])[0]) == tuple(f"### Task:\nQ?\n\n### Reference:\nT\n\n### Answer:\n{a}" for a in ("good", "bad"))
