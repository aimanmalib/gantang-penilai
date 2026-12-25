"""Ethereum Sepolia through Foundry's `cast`, and nothing else: the chain id is fixed here, whatever the configuration says.

`cast` takes a raw key only as an argument. The key stays in this process and in the one `cast` child that signs, and every message
that leaves this module has it blanked out.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess

SEPOLIA = 11155111
KEY = re.compile(r"(?:0x)?[0-9a-fA-F]{64}")
ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
REGISTERED = "WasmRegistered(uint256,address,bytes32,string,bytes32,string,address,string)"


class Refused(RuntimeError):
    """The step was not taken. The message is safe to print and to record."""


def wallet(path: pathlib.Path, settings: dict) -> tuple[str, str]:
    """(address, key) from the wallet file, which stays outside the repository."""
    data = json.loads(path.read_text())

    def first(fields: list[str], shape: re.Pattern) -> str:
        for field in fields:
            if isinstance(data.get(field), str) and shape.fullmatch(data[field].strip()):
                return data[field].strip()
        raise Refused(f"the wallet file has none of {fields} in the expected form")

    key = first(settings["key_fields"], KEY)
    return first(settings["address_fields"], ADDRESS), key if key.startswith("0x") else "0x" + key


class Cast:
    def __init__(self, settings: dict, key: str | None = None, run=subprocess.run):
        self.settings, self._key, self._run = settings, key, run

    def blank(self, text: str) -> str:
        for form in {self._key, self._key.removeprefix("0x")} if self._key else ():
            text = text.replace(form, "<key>")
        return text

    def run(self, *args, signed: bool = False, network: bool = True, given: bytes | None = None) -> str:
        command = [os.path.expanduser(self.settings["cast"]), *map(str, args), *(["--rpc-url", self.settings["rpc"]] if network else [])]
        if signed:
            if not self._key:
                raise Refused("no key was loaded")
            command += ["--private-key", self._key]
        try:
            done = self._run(command, input=given, capture_output=True, timeout=self.settings["cast_timeout_seconds"])
        except (OSError, subprocess.TimeoutExpired) as e:
            raise Refused(f"cast {args[0]} did not finish: {type(e).__name__}") from None  # its text may hold the command
        if done.returncode:
            raise Refused(self.blank(f"cast {args[0]} failed: {(done.stderr or done.stdout).decode(errors='replace').strip()[-600:]}"))
        return done.stdout.decode().strip()

    def guard(self, address: str | None = None) -> None:
        """The right chain and, when something will be signed, a key that belongs to the address."""
        if (chain := int(self.run("chain-id"))) != SEPOLIA:
            raise Refused(f"the RPC serves chain {chain}, only Ethereum Sepolia ({SEPOLIA}) is allowed")
        if self._key and address and self.run("wallet", "address", signed=True, network=False).lower() != address.lower():
            raise Refused("the key does not belong to the address in the wallet file")

    def number(self, to: str, signature: str, *args, sender: str | None = None) -> int:
        """The first integer a read-only call returns; cast may print a readable form after it."""
        return int(self.run("call", to, signature, *args, *(["--from", sender] if sender else [])).split()[0], 0)

    def gas(self, address: str) -> int:
        return int(self.run("balance", address))

    def nonce(self, address: str) -> int:
        return int(self.run("nonce", address, "--block", "latest"))

    def block(self) -> int:
        return int(self.run("block-number"))

    def keccak(self, data: bytes) -> str:
        return self.run("keccak", network=False, given=data).lower()

    def fees(self) -> tuple[int, int]:
        """(tip, highest price for each gas) in wei. Left alone, `cast` offers a small multiple of the base fee; on a quiet chain that is less than the tip, and it refuses."""
        tip = self.settings["priority_fee_wei"]
        return tip, 2 * int(self.run("base-fee").split()[0]) + max(tip, self.settings["fee_margin_wei"])

    def send(self, to: str, signature: str, *args, nonce: int, fees: tuple[int, int]) -> dict:
        receipt = json.loads(self.run("send", to, signature, *args, "--nonce", nonce, "--priority-gas-price", fees[0], "--gas-price", fees[1], "--json", signed=True))
        if str(receipt.get("status")) not in ("0x1", "1"):
            raise Refused(f"transaction {receipt.get('transactionHash')} reverted")
        return receipt

    def topic(self) -> str:
        return self.keccak(REGISTERED.encode())

    def registrations(self, diamond: str, address: str, since: int) -> list[dict]:
        """Every WasmRegistered event of the address from block `since` on."""
        since = max(since, self.block() - self.settings["log_blocks_max"])
        author = "0x" + address.removeprefix("0x").lower().rjust(64, "0")
        listed = json.loads(self.run("logs", "--json", "--from-block", since, "--to-block", "latest", "--address", diamond, self.topic(), "", author) or "[]")
        return [read_event(log) | {"tx": log.get("transactionHash")} for log in listed]


def read_event(log: dict) -> dict:
    """id and package hash of a WasmRegistered log. The hash is the second word of the data; the first is the offset of the family name."""
    return {"id": int(log["topics"][1], 16), "keccak256": "0x" + log["data"].removeprefix("0x")[64:128].lower()}


def registered(receipt: dict, topic: str, diamond: str) -> dict:
    for log in receipt.get("logs", []):
        if log["topics"] and log["topics"][0].lower() == topic and log["address"].lower() == diamond.lower():
            return read_event(log) | {"tx": receipt.get("transactionHash")}
    raise Refused(f"transaction {receipt.get('transactionHash')} has no WasmRegistered event")
