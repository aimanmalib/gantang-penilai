"""Reads the node and fetches packages. What comes back is data from outside: sizes are limited, redirects are refused, and only public hosts are contacted.

  python -m penilai.nod <opponent.json> <folder>     fetches the package {"name", "url", "sha256"} into the folder and prints its path
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import pathlib
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request

from penilai import tetapan
from penilai.rantai import Refused

CHAIN = tetapan.ROOT / "config" / "pendaftaran.json"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, *_):
        raise Refused(f"{req.full_url} answers with a redirect")


def public(url: str, resolve=socket.getaddrinfo) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise Refused(f"{url}: only https addresses are read")
    try:
        found = {row[4][0] for row in resolve(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)}
    except OSError:
        raise Refused(f"{parts.hostname} does not resolve") from None
    if not found or not all(ipaddress.ip_address(a).is_global for a in found):
        raise Refused(f"{parts.hostname} is not a public host")


class Node:
    def __init__(self, settings: dict, opener=None, check=public):
        self.settings, self.check = settings, check
        self.opener = opener or urllib.request.build_opener(NoRedirect).open

    def read(self, url: str, longest: int, body: dict | None = None, timeout: int | None = None) -> bytes:
        self.check(url)
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url, data, {"User-Agent": self.settings["user_agent"], "Content-Type": "application/json"})
        try:
            with self.opener(request, timeout=timeout or self.settings["http_timeout_seconds"]) as reply:
                raw = reply.read(longest + 1)
        except urllib.error.HTTPError as e:
            raise Refused(f"{url} answered HTTP {e.code}") from None
        except OSError as e:
            raise Refused(f"{url} was not read: {type(e).__name__}") from None
        if len(raw) > longest:
            raise Refused(f"{url} sends more than {longest} bytes")
        return raw

    def json(self, url: str, body: dict | None = None, timeout: int | None = None) -> dict:
        try:
            found = json.loads(self.read(url, self.settings["package_bytes_max"], body, timeout))
        except ValueError:
            raise Refused(f"{url} did not answer with JSON") from None
        if not isinstance(found, dict):
            raise Refused(f"{url} answered with something else than an object")
        return found

    def package(self, url: str) -> bytes:
        return self.read(url, self.settings["package_bytes_max"])

    def registration(self, number: int) -> dict:
        return self.json(f"{self.settings['node']}/api/wasm/{number}")["wasm"]

    def champion(self, family: str) -> dict | None:
        """The adapter that is active on the family now."""
        found = self.json(f"{self.settings['node']}/api/wasm?intent={family}")
        if not isinstance(found.get("intents"), dict):
            raise Refused(f"the node's list for {family} has an unknown shape")
        entries = (found["intents"].get(family) or {}).get("entries") or []
        return next((row for row in entries if row.get("activation_status") == "active"), None)

    def ours(self, address: str) -> dict[str, int]:
        """Package hash to registration id, for everything the address has registered."""
        listed = self.json(f"{self.settings['node']}/engine/validator/v1/addresses/{address.lower()}/wasm").get("wasm") or []
        return {hash_text(row["WasmHash"]): int(row["RegistrationID"]) for row in listed}


def hash_text(value: str) -> str:
    return "0x" + value.removeprefix("0x").lower()


def fetch(node: Node, wanted: dict, folder: pathlib.Path) -> pathlib.Path:
    raw = node.package(wanted["url"])
    if hashlib.sha256(raw).hexdigest() != wanted["sha256"]:
        raise Refused(f"{wanted['url']} serves other bytes than {wanted['name']}")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / pathlib.Path(wanted["name"]).name
    target.write_bytes(raw)
    return target


if __name__ == "__main__":
    print(fetch(Node(json.loads(CHAIN.read_text())), json.loads(pathlib.Path(sys.argv[1]).read_text()), pathlib.Path(sys.argv[2])))
