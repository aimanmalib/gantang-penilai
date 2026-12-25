"""A chain (the command line of `cast`) and a node that exist only in memory, for the tests of registration and of the queue."""
import datetime as dt
import hashlib
import json
import subprocess

from penilai import daftar, nilai, tetapan
from penilai.lejar import Journal
from penilai.pantau import CHAIN
from penilai.rantai import REGISTERED, SEPOLIA, Cast, Refused

ADDRESS, KEY = "0x" + "ab" * 20, "0x" + "5e" * 32
SETTINGS = json.loads(CHAIN.read_text())
CONFIG = tetapan.load()
START = dt.datetime(2026, 12, 25, 10, 0, tzinfo=dt.UTC)


def keccak(data: bytes) -> str:
    return "0x" + hashlib.sha256(b"stand-in" + data).hexdigest()


class Clock:
    def __init__(self, now=START):
        self.now = now

    def __call__(self):
        return self.now

    def wait(self, **much):
        self.now += dt.timedelta(**much)


class Chain:
    """Answers `cast`. `fault` is what goes wrong with the next registration: "before" it is sent, "after" it was mined, or "revert"."""

    def __init__(self):
        self.id, self.nonce, self.gas, self.balance, self.allowance = SEPOLIA, 7, 10**17, 10**9, 10**9
        self.base_fee = 10**9
        self.events, self.sent, self.commands, self.fault, self.watch = [], [], [], None, None

    def __call__(self, command, input=None, **_):
        self.commands.append(command)
        words = [str(w) for w in command[1:]]
        try:
            return subprocess.CompletedProcess(command, 0, str(self.answer(words, input)).encode() + b"\n", b"")
        except Refused as e:
            return subprocess.CompletedProcess(command, 1, b"", f"{e} {' '.join(words)}".encode())  # like a careless tool, it repeats its arguments

    def answer(self, words, given):
        match words[0]:
            case "chain-id":
                return self.id
            case "wallet":
                return ADDRESS
            case "balance":
                return self.gas
            case "nonce":
                return self.nonce
            case "block-number":
                return 1000 + len(self.events)
            case "base-fee":
                if self.base_fee is None:
                    raise Refused("the RPC is down")
                return f"{self.base_fee} [3.027e5]"
            case "keccak":
                return keccak(given)
            case "logs":
                return json.dumps(self.events)
            case "call":
                if words[2].startswith("registerWasm") and self.allowance < SETTINGS["bond_usdc"]:
                    raise Refused("execution reverted: insufficient allowance")
                return {"b": self.balance, "a": f"{self.allowance} [1e9]", "r": 2100 + len(self.events)}[words[2][0]]
            case "send":
                return self.send(words)

    def send(self, words):
        signature, args, nonce = words[2], words[3:words.index("--nonce")], int(words[words.index("--nonce") + 1])
        tip, highest = (int(words[words.index(f"--{n}") + 1]) if f"--{n}" in words else 3 * self.base_fee for n in ("priority-gas-price", "gas-price"))
        if tip > highest:
            raise Refused(f"max priority fee per gas ({tip}) cannot exceed max fee per gas ({highest})")
        if self.watch:
            self.watch(signature)
        if self.fault == "revert":
            raise Refused("execution reverted: duplicate wasm hash")
        if self.fault == "before":
            raise Refused("connection reset by peer")
        if nonce != self.nonce:
            raise Refused("nonce too low")
        self.nonce += 1
        self.sent.append((signature.partition("(")[0], args))
        logs = []
        if signature.startswith("registerWasm"):
            event = {"address": CONFIG["registration"]["diamond"].lower(), "topics": [keccak(REGISTERED.encode()), hex(2100 + len(self.events))],
                     "data": "0x" + "0" * 62 + "a0" + args[0].removeprefix("0x") + "00" * 64, "transactionHash": f"0xt{nonce}"}
            self.events.append(event)
            stranger = event | {"address": "0x" + "00" * 20, "topics": [event["topics"][0], "0x1"]}
            logs = [{"address": SETTINGS["usdc"], "topics": ["0xother", "0x1"], "data": "0x"}, stranger, event]
        elif signature.startswith("mint"):
            self.balance += int(args[1])
        else:
            self.allowance = int(args[1])
        if self.fault == "after":
            raise Refused("timed out waiting for the receipt")
        return json.dumps({"status": "0x1", "transactionHash": f"0xt{nonce}", "logs": logs})

    def names(self):
        return [name for name, _ in self.sent]


class FakeNode:
    def __init__(self):
        self.rows, self.champions, self.files, self.listed, self.scores, self.down = {}, {}, {}, {}, {}, False

    def registration(self, number):
        if self.down or number not in self.rows:
            raise Refused("the node is down")
        return self.rows[number]

    def champion(self, family):
        return self.champions.get(family)

    def ours(self, address):
        return self.listed

    def package(self, url):
        if url not in self.files:
            raise Refused(f"{url} answered HTTP 404")
        return self.files[url]

    def json(self, url, body, timeout):
        return self.scores.get(url) or {"results": [{"score": 1} for _ in body["batch"]], "adapter_hash": body["adapter_hash"]}

    def say(self, number, family, status="pending", stage="registered_eligible", decision=None, reason=""):
        """What the node shows about a registration, in the shape of its real answers."""
        self.rows[number] = {"registration_id": number, "intent_id": family, "activation_status": status, "stage": stage,
                             "eval": {"decision": decision, "reason": reason}, "author_address": ADDRESS}


def record(slug="hotel-availability", version=1, raw=b"package", **change):
    family = tetapan.family_name(CONFIG, slug)
    return {
        "family": family, "version": version, "url": f"{CONFIG['registration']['public_url']}/adapter/{slug}-v{version}.safetensors",
        "sha256": hashlib.sha256(raw).hexdigest(), "keccak256": keccak(raw), "bytes": len(raw), "opponent": nilai.FOUNDATION,
        "gate": {"probability": 0.9, "base_accuracy": 0.8, "accuracy": 0.95, "pairs": 300}, "verdict": "pass", "engine_check": {"same": True},
        "training": {"steps": 300, "steps_planned": 300, "shared_start": {"steps": 1500}}, "registration_id": None, "decision": None} | change


class World:
    """One wallet, one node, one journal; `add` puts an adapter on the disk and on the public server."""

    def __init__(self, tmp_path):
        self.state, self.clock, self.chain, self.node = tmp_path / "state", Clock(), Chain(), FakeNode()
        self.state.mkdir(exist_ok=True)
        (tmp_path / "apart.py").write_text("")
        self.journal = Journal(self.state / "adapter.jsonl", self.clock)
        self.desk = daftar.Desk(CONFIG, SETTINGS, self.journal, self.node, Cast(SETTINGS, KEY, self.chain), ADDRESS, self.state / "lock",
                                str(tmp_path / "apart.py"), self.state / "adapter")

    def add(self, slug="hotel-availability", version=1, online=True, **change):
        name, raw = f"{slug}-v{version}", f"package of {slug} {version}".encode()
        made = record(slug, version, raw, **change)
        nilai.write_json(self.desk.records / f"{name}.json", made)
        (self.desk.records / f"{name}.safetensors").write_bytes(raw)
        if online:
            self.node.files[made["url"]] = raw
        return name

    def register(self, name, live=True):
        return daftar.register(self.desk, name, live, lambda *_: None)
