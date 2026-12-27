"""The parts that need torch and the kit: opening the foundation, one training step, scoring. Torch is imported inside, so the gate can read this file.

Everything about the text (template, cuts, tokenizer) and the reward comes from the kit; this file adds what the kit's own loop lacks:
fp16 on request, a step that depends only on its number (so a run can go on after a crash), and a start from another adapter.
"""
from __future__ import annotations

import json
import pathlib
import sys

PACKAGE_PARTS = {"attn.query": "query_proj", "attn.value": "value_proj"}  # lora-v2 name -> name in the PyTorch model
EVERY_PART = {"attn.query": "self.query_proj", "attn.key": "self.key_proj", "attn.value": "self.value_proj", "attn.out": "output.dense"}  # all the node accepts


def load_kit(folder):
    sys.path.insert(0, str(folder))
    from float_runtime import train_adapter

    return train_adapter


def device_name() -> str:
    import torch

    return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"


def open_model(kit, base, training: dict, checkpointing: bool = False):
    """The foundation with a fresh LoRA and its own head: until it is trained it scores exactly like the foundation."""
    import torch

    torch.manual_seed(training["seed"])
    model, tok = kit.build_model(str(base), kit.Hyperparams(
        max_length=training["max_tokens"], grad_checkpointing=checkpointing, lora_rank=training["lora_rank"], lora_alpha=training["lora_alpha"],
        lora_dropout=training["dropout"], seed=training["seed"]))
    return model.to("cuda" if torch.cuda.is_available() else "cpu"), tok


def as_pairs(kit, rows: list) -> list[dict]:
    return [kit._pair(r.prompt, r.chosen.text, r.rejected.text, 0.0, r.truth.text) for r in rows]


def texts(kit, pair: dict) -> tuple[str, str]:
    """What the judge reads: with the better answer, with the worse one."""
    return tuple(kit.render_with_ref(pair["prompt"], pair["reference"], pair[side]) for side in ("chosen", "rejected"))


def tokens(tok, some: list[str], longest: int) -> list[list[int]]:
    return [list(ids) for ids in tok(some, truncation=True, max_length=longest)["input_ids"]] if some else []


def add_to_weights(model, raw: dict, scale: float) -> None:
    """A package of another shape than ours, such as the adapter that is active on a family now: its change is added to the foundation's weights.
    Only for scoring with a model that has no trained adapter yet."""
    import torch

    state = dict(model.named_parameters())
    changes = {name.removesuffix(".A"): (raw[name], raw[name.removesuffix("A") + "B"]) for name in raw if name.endswith(".A")}
    if len(raw) != 2 * len(changes) + 2:
        raise ValueError("the package holds weights this model has no place for")
    with torch.no_grad():
        for name, (a, b) in changes.items():
            _, layer, *target = name.split(".")
            place = f"base_model.model.deberta.encoder.layer.{layer}.attention.{EVERY_PART['.'.join(target)]}"
            weight = state.get(f"{place}.base_layer.weight", state.get(f"{place}.weight"))
            weight += scale * (a @ b).T.to(weight)
        for part in ("weight", "bias"):
            given = raw[f"head.{part}"]
            state[f"base_model.model.classifier.modules_to_save.default.{part}"].copy_(given.T if part == "weight" else given)


def put_adapter(model, source) -> None:
    """Loads trained weights: a folder saved by `Learner.save`, or a lora-v2 package."""
    from peft import set_peft_model_state_dict
    from safetensors import safe_open
    from safetensors.torch import load_file

    source = pathlib.Path(source)
    if source.is_dir():
        weights = load_file(str(source / "adapter_model.safetensors"))
    else:
        with safe_open(str(source), "pt") as f:
            meta, raw = f.metadata(), {name: f.get_tensor(name) for name in f.keys()}  # noqa: SIM118
        settings = model.peft_config["default"]
        if set(json.loads(meta["target_modules"])) != set(PACKAGE_PARTS) or (int(meta["rank"]), float(meta["alpha"])) != (settings.r, float(settings.lora_alpha)):
            return add_to_weights(model, raw, float(meta["alpha"]) / int(meta["rank"]))
        weights = {"base_model.model.classifier.weight": raw.pop("head.weight").T.contiguous(), "base_model.model.classifier.bias": raw.pop("head.bias")}
        for name, tensor in raw.items():
            _, layer, *target, part = name.split(".")
            weights[f"base_model.model.deberta.encoder.layer.{layer}.attention.self.{PACKAGE_PARTS['.'.join(target)]}.lora_{part}.weight"] = tensor.T.contiguous()
    wanted = {n for n, p in model.named_parameters() if p.requires_grad}
    left = set_peft_model_state_dict(model, weights)
    if left.unexpected_keys or len(weights) != len(wanted):
        raise ValueError(f"{source}: {len(weights)} weights for {len(wanted)} trained parts, unknown: {left.unexpected_keys[:3]}")


def rewards(kit, model, tok, some: list[str], training: dict) -> list[float]:
    """The reward of every text, in full precision like the node's engine. Texts of similar length share a batch."""
    import torch

    device = next(model.parameters()).device
    ids = tokens(tok, some, training["max_tokens"])
    order, out = sorted(range(len(ids)), key=lambda i: len(ids[i])), [0.0] * len(ids)
    model.eval()
    with torch.no_grad():
        for at in range(0, len(order), training["score_batch"]):
            part = order[at:at + training["score_batch"]]
            batch = tok.pad({"input_ids": [ids[i] for i in part]}, return_tensors="pt").to(device)
            for i, value in zip(part, kit._reward(model, batch["input_ids"], batch["attention_mask"]).float().cpu().tolist(), strict=True):
                out[i] = value
    return out


def score(kit, model, tok, pairs: list[dict], training: dict) -> list[tuple[float, float]]:
    """(better, worse) reward of every pair."""
    out = rewards(kit, model, tok, [t for p in pairs for t in texts(kit, p)], training)
    return list(zip(out[::2], out[1::2], strict=True))


class Learner:
    """Trains the adapter one optimiser step at a time. `rate` gives the share of the learning rate for a step."""

    def __init__(self, kit, model, tok, training: dict, micro: int, rate):
        import torch

        self.torch, self.kit, self.model, self.training, self.micro, self.rate = torch, kit, model, training, micro, rate
        self.device = next(model.parameters()).device
        self.collate = kit.PairCollator(tok, training["max_tokens"])
        self.params = [p for p in model.parameters() if p.requires_grad]
        self.optim = torch.optim.AdamW(self.params, lr=training["learning_rate"], weight_decay=training["weight_decay"])
        self.half = self.device.type == "cuda" and training["gpu_precision"] == "fp16"
        self.scaler = torch.amp.GradScaler("cuda", enabled=self.half)

    def step(self, number: int, pairs: list[dict]) -> float:
        torch, total = self.torch, 0.0
        self.model.train()
        for group in self.optim.param_groups:
            group["lr"] = self.training["learning_rate"] * self.rate(number)
        pairs = sorted(pairs, key=lambda p: len(p["chosen"]) + len(p["rejected"]) + len(p["prompt"]) + len(p["reference"]))
        for at in range(0, len(pairs), self.micro):
            part = pairs[at:at + self.micro]
            b = {name: x.to(self.device) for name, x in self.collate(part).items()}
            # The dropout of a step follows from its number, so a run that goes on after a crash repeats the same steps.
            torch.manual_seed((self.training["seed"] * 1_000_003 + number) * 1_009 + at)
            with torch.autocast(self.device.type, dtype=torch.float16, enabled=self.half):
                good = self.kit._reward(self.model, b["chosen_input_ids"], b["chosen_attention_mask"])
                bad = self.kit._reward(self.model, b["rejected_input_ids"], b["rejected_attention_mask"])
                loss = self.kit.bt_loss(good.float(), bad.float(), b["margin"]) * len(part) / len(pairs)
            self.scaler.scale(loss).backward()
            total += loss.item()
        self.scaler.unscale_(self.optim)
        torch.nn.utils.clip_grad_norm_(self.params, self.training["clip_norm"])
        self.scaler.step(self.optim)
        self.scaler.update()
        self.optim.zero_grad(set_to_none=True)
        return total

    def save(self, folder: pathlib.Path) -> None:
        self.model.save_pretrained(folder / "adapter")
        self.torch.save({"optim": self.optim.state_dict(), "scaler": self.scaler.state_dict()}, folder / "state.pt")

    def load(self, folder: pathlib.Path) -> None:
        put_adapter(self.model, folder / "adapter")
        state = self.torch.load(folder / "state.pt", map_location=self.device, weights_only=True)
        self.optim.load_state_dict(state["optim"])
        self.scaler.load_state_dict(state["scaler"])
