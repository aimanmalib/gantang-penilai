"""The journal of registrations, state/adapter.jsonl: what was about to be sent, what came of it, and every change the node showed.

  intent   before a transaction: name, family, keccak256, nonce, block
  result   the registration id;  failed   the transaction can never count
  status   what the node says about a registration, one line for each change
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib

QUALITY = ("won", "lost")


def utc() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def when(row: dict) -> dt.datetime:
    return dt.datetime.fromisoformat(row["at"])


class Journal:
    def __init__(self, path: pathlib.Path, clock=utc):
        self.path, self.clock = path, clock

    def rows(self, *kinds: str) -> list[dict]:
        if not self.path.exists():
            return []
        rows = [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]
        return [r for r in rows if not kinds or r["kind"] in kinds]

    def add(self, kind: str, **row) -> dict:
        row = {"at": self.clock().isoformat(timespec="seconds"), "kind": kind, **row}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps(row) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return row

    def sends(self) -> list[dict]:
        """Registrations that count, oldest first: those with an id, and the one whose outcome is unknown (`id` None). `at` is when it was known."""
        done, waiting = [], {}
        for row in self.rows("intent", "result", "failed"):
            if row["kind"] == "intent":
                waiting[row["name"]] = row
                continue
            intent = waiting.pop(row["name"], row)
            if row["kind"] == "result":
                done.append({**intent, "at": row["at"], "id": row["id"], "tx": row.get("tx")})
        return done + [{**row, "id": None} for row in waiting.values()]

    def open(self) -> dict | None:
        return next((s for s in self.sends() if s["id"] is None), None)

    def last_status(self, number: int) -> dict | None:
        return next((r for r in reversed(self.rows("status")) if r["id"] == number), None)

    def endpoint_checked(self, number: int | None) -> bool:
        """The node has left the endpoint alone: it decided, or it moved on to wait for the hidden round."""
        return any(r["id"] == number and (r["outcome"] or r["stage"] not in (None, "", "registered_eligible")) for r in self.rows("status"))

    def quality(self) -> list[dict]:
        """The first won/lost line of every registration, in the order they came. Technical refusals are not in it."""
        first: dict[int, dict] = {}
        for row in self.rows("status"):
            if row["outcome"] in QUALITY:
                first.setdefault(row["id"], row)
        return list(first.values())

    def lost_from_the_start(self, count: int) -> bool:
        """The stop rule: the first `count` decisions about quality are all losses."""
        first = self.quality()[:count]
        return len(first) == count and all(r["outcome"] == "lost" for r in first)
