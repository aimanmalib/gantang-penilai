"""Registers one adapter with `registerWasm` on Ethereum Sepolia. Without --hidup it only looks: nothing is sent, nothing is recorded.

  python -m penilai.daftar <slug>-v<n> [--hidup]

Reads state/adapter/<name>.json (written by penilai.eksport, brought in by penilai.kitar). In order:
  1. the record: passed the gate, with full training, on a family of set A;
  2. the rules of config/latihan.json `registration`: last day, number of attempts, pairs and the gap between them, one adapter for a family;
  3. the opponent is still the one the adapter was measured against, and our intent sets are apart (GANTANG_SEPARATION);
  4. the public address serves the recorded bytes, and the public scoring address answers a small batch with this adapter;
  5. bond, dry `cast call`, a line in the journal, the transaction, the result. All of it under the lock of the wallet.

Environment: GANTANG_WALLET (file with address and key), GANTANG_WALLET_LOCK (shared by everything that sends from this wallet),
GANTANG_SEPARATION (the script that compares the intent sets), PERANAN_HENTI (stop file; while it exists nothing is sent).
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import datetime as dt
import fcntl
import hashlib
import json
import os
import pathlib
import subprocess
import sys

from penilai import nilai, pantau, tetapan
from penilai.lejar import Journal, when
from penilai.nod import Node, hash_text
from penilai.rantai import Cast, Refused, registered, wallet

REGISTER = "registerWasm(bytes32,string,string,address,string)"
GATE = "gantang-adapter"  # our name in the owner's list of outgoing actions
STOPPED = 5


class Stopped(Refused):
    """The owner stopped every outgoing action."""


class NotYet(Refused):
    """Nothing is wrong; a rule says later."""


@dataclasses.dataclass
class Desk:
    """Everything a registration touches. Tests put stand-ins here."""
    config: dict
    settings: dict
    journal: Journal
    node: Node
    cast: Cast | None = None
    address: str = ""
    lock: pathlib.Path | None = None
    separation: str | None = None
    records: pathlib.Path = pantau.STATE / "adapter"

    @property
    def rule(self) -> dict:
        return self.config["registration"]

    def now(self) -> dt.datetime:
        return self.journal.clock()


def ask_owner(settings: dict) -> None:
    """The last question before every transaction. A broken reporter changes nothing: the stop file alone decides."""
    if not os.path.exists(os.environ.get("PERANAN_HENTI") or os.path.expanduser(settings["stop_file"])):
        return
    if reporter := os.environ.get("PERANAN_KELUAR_PY"):
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run([sys.executable, reporter, "tolak", GATE], capture_output=True, timeout=30, check=False)
    raise Stopped("stopped by the owner; nothing is sent until the stop file is gone")


# --- rules that need no network ---

def is_trial(training: dict, config: dict) -> bool:
    """A shortened run, made to try the chain. `steps` may be lower than planned when time ran out; the plan may not."""
    full = config["training"]
    return training["steps_planned"] < full["family_steps"] or training["shared_start"]["steps"] < full["shared_start_steps"]


def record_problems(name: str, record: dict, config: dict) -> list[str]:
    """Why this record may not be registered. The numbers are judged again here; the word `pass` alone is not enough."""
    slugs = {f["slug"]: f for f in config["families"]}
    slug, gate, rule = name.rpartition("-v")[0], record["gate"], config["gate"]
    known = slugs.get(slug, {"name": None, "active": False})
    checks = [
        (record["family"] == known["name"], f"{record['family']} is not the family name of {slug} in set A"),
        (known["active"], f"{slug} is switched off in the configuration"),
        (name == f"{slug}-v{record['version']}", f"the record is about version {record['version']}"),
        (record["verdict"] == "pass", f"the local gate says: {record['verdict']}"),
        (gate["probability"] >= rule["probability_min"], f"probability {gate['probability']} is below the gate"),
        (gate["base_accuracy"] < rule["skip_if_base_at_least"], "the foundation is already good enough"),
        (gate["pairs"] >= config["data"]["test_pairs"], f"only {gate['pairs']} held-out pairs"),
        (record["engine_check"]["same"] is True, "the engine does not repeat the scores"),
        (not is_trial(record["training"], config), "a shortened trial run is never registered"),
        (record["url"] == f"{config['registration']['public_url']}/adapter/{name}.safetensors", f"{record['url']} is not the public address of {name}"),
    ]
    return [why for fine, why in checks if not fine]


def window(earlier: list[dict], checked: bool, now: dt.datetime, rule: dict) -> None:
    """Raises NotYet or Refused unless one more registration may be sent now. `checked`: the node has finished with the last one's endpoint."""
    if now >= dt.datetime.fromisoformat(rule["closes_at"]):
        raise Refused(f"registration closed at {rule['closes_at']}")
    if len(earlier) >= rule["attempts_max"]:
        raise Refused(f"all {rule['attempts_max']} attempts are used")
    gap, group = dt.timedelta(hours=rule["gap_hours_min"]), []
    for send in earlier:
        if len(group) >= rule["batch"] or (group and when(send) - when(group[-1]) >= gap):
            group = []
        group.append(send)
    if not group or now - when(group[-1]) >= gap:
        return
    last = when(group[-1])
    if len(group) >= rule["batch"]:
        raise NotYet(f"the next pair may start at {(last + gap).isoformat()}")
    wait = dt.timedelta(minutes=rule["pair_wait_minutes"])
    if not checked and now - last < wait:
        raise NotYet(f"the node is still at the endpoint of {group[-1]['name']}; the second of the pair goes at {(last + wait).isoformat()} at the latest")


def used_before(desk: Desk, name: str, record: dict, earlier: list[dict]) -> None:
    for send in earlier:
        if send["name"] == name or send["keccak256"] == record["keccak256"]:
            raise Refused(f"the same adapter was registered as {send['id']} ({send['name']})")
        said = desk.journal.last_status(send["id"]) or {}
        if send["family"] == record["family"] and (said.get("outcome") is None or said["status"] == "active"):
            raise Refused(f"{send['name']} ({send['id']}) of the same family is {said.get('status', 'not read yet')}")


# --- an interrupted registration ---

def settle(desk: Desk) -> str | None:
    """Clears up a transaction whose result was never seen. Returns the name that has to be sent again with the same nonce, or None.
    Call it under the lock of the wallet: only then is no other transaction of ours on its way.

    The chain decides. The event is there: it is recorded. The nonce went to something else: ours can never land. The nonce is still
    free after `settle_minutes`: the same registration may be sent again, because only one transaction with that nonce can ever count.
    """
    intent = desk.journal.open()
    if intent is None:
        return None
    nonce = desk.cast.nonce(desk.address)  # read before the events, so that a transaction landing in between is not taken for lost
    for event in desk.cast.registrations(desk.rule["diamond"], desk.address, intent["block"]):
        if event["keccak256"] == intent["keccak256"]:
            desk.journal.add("result", name=intent["name"], id=event["id"], tx=event["tx"], found="on the chain afterwards")
            return None
    if desk.now() - when(intent) < dt.timedelta(minutes=desk.settings["settle_minutes"]):
        raise NotYet(f"the transaction of {intent['name']} sent at {intent['at']} is not settled yet")
    if nonce > intent["nonce"]:
        desk.journal.add("failed", name=intent["name"], reason=f"nonce {intent['nonce']} was used by another transaction")
        return None
    return intent["name"]


# --- checks against the outside ---

def check_opponent(desk: Desk, record: dict) -> None:
    now = opponent_name(desk.node.champion(record["family"]))
    if record["opponent"] != now:
        raise Refused(f"measured against {record['opponent']}, but the family is held by {now}: export it again")


def opponent_name(champion: dict | None) -> str:
    """The opponent as a record names it: the foundation, or the file name kitar gives to the active package."""
    return nilai.FOUNDATION if champion is None else f"registration-{champion['registration_id']}.safetensors"


def check_separation(desk: Desk) -> None:
    if not desk.separation:
        raise Refused("GANTANG_SEPARATION is not set, so the intent sets cannot be compared")
    done = subprocess.run([sys.executable, desk.separation, "--compare", str(tetapan.SETS), "--address", desk.address], capture_output=True, text=True, timeout=300)
    if done.returncode:
        raise Refused(f"the intent sets are not proven apart (exit code {done.returncode}): {done.stderr.strip()[-400:]}")


def check_public(desk: Desk, name: str, record: dict) -> str:
    """The hash is taken from the bytes the public serves. Returns the scoring address after it answered a batch with this adapter."""
    raw = desk.node.package(record["url"])
    if hashlib.sha256(raw).hexdigest() != record["sha256"] or desk.cast.keccak(raw) != record["keccak256"]:
        raise Refused(f"{record['url']} serves other bytes than the record names")
    address = f"{desk.rule['public_url']}/skor/{name.rpartition('-v')[0]}"
    batch = {"batch": [{"tokens": t} for t in desk.settings["probe_tokens"]], "adapter_hash": record["keccak256"].removeprefix("0x")}
    reply = desk.node.json(address, batch, desk.settings["probe_timeout_seconds"])
    results = reply.get("results") or []
    if len(results) != len(batch["batch"]) or not all(isinstance(r.get("score"), int) for r in results):
        raise Refused(f"{address} did not score the small batch: {str(reply)[:200]}")
    if hash_text(reply.get("adapter_hash", "")) != record["keccak256"]:
        raise Refused(f"{address} answers with another adapter: {reply.get('adapter_hash')}")
    return address


def ensure_bond(desk: Desk, live: bool, out) -> bool:
    """Test USDC for the bond, and the allowance to take it. Returns whether the bond is covered now."""
    cast, s, diamond = desk.cast, desk.settings, desk.rule["diamond"]
    steps = []
    if cast.number(s["usdc"], "balanceOf(address)(uint256)", desk.address) < s["bond_usdc"]:
        steps.append(("mint(address,uint256)", desk.address, s["mint_usdc"]))
    if cast.number(s["usdc"], "allowance(address,address)(uint256)", desk.address, diamond) < s["bond_usdc"]:
        steps.append(("approve(address,uint256)", diamond, s["approve_usdc"]))
    for signature, who, amount in steps:
        out(f"daftar: {signature.partition('(')[0]} {amount}{'' if live else ' (needed, not sent)'}")
        if live:
            ask_owner(s)
            cast.send(s["usdc"], signature, who, amount, nonce=cast.nonce(desk.address), fees=cast.fees())
    return live or not steps


@contextlib.contextmanager
def wallet_lock(path: pathlib.Path | None):
    if path is None:
        raise Refused("GANTANG_WALLET_LOCK is not set; nothing is sent without the lock of the wallet")
    with path.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


# --- the registration ---

def register(desk: Desk, name: str, live: bool = False, out=print) -> dict | None:
    """Registers <slug>-v<n>. Returns the `result` line, or None for a dry run that found nothing wrong."""
    record = json.loads((desk.records / f"{name}.json").read_text())
    if found := record_problems(name, record, desk.config):
        raise Refused("; ".join(found))
    if live:
        ask_owner(desk.settings)
    desk.cast.guard(desk.address)
    if (gas := desk.cast.gas(desk.address)) < desk.settings["gas_min_wei"]:
        raise Refused(f"the wallet holds {gas} wei, {desk.settings['gas_min_wei']} are needed")
    if not live or desk.journal.open() is None:
        check_rules(desk, name, record, None)  # before the slow checks, and again under the lock
    check_opponent(desk, record)
    check_separation(desk)
    runnable = check_public(desk, name, record)
    with wallet_lock(desk.lock) if live else contextlib.nullcontext():
        again = settle(desk) if live else None
        check_rules(desk, name, record, again)
        if (listed := desk.node.ours(desk.address).get(record["keccak256"])) is not None:
            raise Refused(f"the node already lists this package as registration {listed}; the journal does not know it")
        if not ensure_bond(desk, live, out):
            return None  # the call below can only revert until the bond is covered
        diamond, args = desk.rule["diamond"], [record["keccak256"], record["url"], record["family"], desk.address, runnable]
        expected = desk.cast.number(diamond, REGISTER + "(uint256)", *args, sender=desk.address)
        out(f"daftar: {name}: the dry call returns registration {expected}")
        if not live:
            return None
        nonce = desk.journal.open()["nonce"] if again else desk.cast.nonce(desk.address)
        block, fees = desk.cast.block(), desk.cast.fees()  # read before the intent: a failure here has sent nothing
        ask_owner(desk.settings)
        # NIAT_KELUAR: the intent is on disk before the transaction leaves; `settle` compares it with the chain after a crash.
        desk.journal.add("intent", name=name, family=record["family"], keccak256=record["keccak256"], url=record["url"], runnable=runnable, nonce=nonce, block=block)
        try:
            event = registered(desk.cast.send(diamond, REGISTER, *args, nonce=nonce, fees=fees), desk.cast.topic(), diamond)
        except Refused as e:
            if "revert" in str(e).lower():  # refused while estimating, or mined without effect
                desk.journal.add("failed", name=name, reason=str(e))
            raise
        return desk.journal.add("result", name=name, id=event["id"], tx=event["tx"])


def check_rules(desk: Desk, name: str, record: dict, again: str | None) -> None:
    """`again` is the interrupted registration that may be repeated; nothing else goes before it."""
    if again and again != name:
        raise NotYet(f"{again} was interrupted and has to be sent first")
    earlier = desk.journal.sends()
    waiting = next((s for s in earlier if s["id"] is None), None)
    if waiting and not again:
        raise NotYet(f"the transaction of {waiting['name']} has no known result yet")
    earlier = [s for s in earlier if s["id"] is not None]
    used_before(desk, name, record, earlier)
    window(earlier, bool(earlier) and desk.journal.endpoint_checked(earlier[-1]["id"]), desk.now(), desk.rule)


def open_desk(live: bool) -> Desk:
    config, settings = tetapan.load(), json.loads(pantau.CHAIN.read_text())
    desk = Desk(config, settings, Journal(pantau.STATE / pantau.JOURNAL), Node(settings), separation=os.environ.get("GANTANG_SEPARATION"))
    if lock := os.environ.get("GANTANG_WALLET_LOCK"):
        desk.lock = pathlib.Path(lock)
    if not os.environ.get("GANTANG_WALLET"):
        raise Refused("GANTANG_WALLET is not set")
    desk.address, key = wallet(pathlib.Path(os.environ["GANTANG_WALLET"]), settings)
    desk.cast = Cast(settings, key if live else None)
    return desk


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="<slug>-v<n>")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--hidup", action="store_true", help="really send")
    choice.add_argument("--kering", action="store_true", help="only look (the default)")
    args = parser.parse_args(argv)
    try:
        row = register(open_desk(args.hidup), args.name, args.hidup)
    except Stopped as e:
        print(f"daftar: {e}", file=sys.stderr)
        return STOPPED
    except (Refused, OSError, ValueError, KeyError) as e:
        print(f"daftar: refused: {e if isinstance(e, Refused) else f'{type(e).__name__}: {e}'}", file=sys.stderr)
        return 3
    print(json.dumps(row) if row else "daftar: dry run, nothing was sent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
