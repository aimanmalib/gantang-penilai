"""Asks the node about every registration and keeps a line whenever the answer changes.

  python -m penilai.pantau            one round
  python -m penilai.pantau catat      copies the records with their registration ids and decisions to rekod/adapter/,
                                    and writes rekod/inventori.json from them; then asks which adapter is active on each family (rekod/juara.json)
                                    and how the hidden rounds went (rekod/pertandingan.json)
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys

from penilai import inventori, nilai, pertandingan, tetapan
from penilai.lejar import Journal
from penilai.nod import CHAIN, Node
from penilai.rantai import Refused

STATE = tetapan.ROOT / "state"
JOURNAL = "adapter.jsonl"
FLOOR = re.compile(r"ordered \d+ of \d+ public pairs correctly")
KEPT = ("status", "stage", "decision", "reason", "outcome")


def outcome(status: str, decision: str | None, reason: str) -> str | None:
    """won, lost, technical, ended, or None while the node has not decided.

    Lost means that the scores were not good enough: the hidden round, or fewer than 70 % of the public pairs. Every other refusal
    (no answer, other bytes, a fault of the node) says nothing about the adapter.
    """
    if status in ("active", "superseded"):
        return "won"
    if status == "deregistered":
        return "ended"
    if status != "rejected":
        return None
    return "lost" if decision == "lost" or FLOOR.search(reason) else "technical"


def reading(row: dict) -> dict:
    judged = row.get("eval") or {}
    status, decision, reason = row["activation_status"], judged.get("decision"), row.get("rejection_reason") or judged.get("reason") or ""
    return {"status": status, "stage": row.get("stage"), "decision": decision, "reason": reason[:600], "outcome": outcome(status, decision, reason)}


def poll(journal: Journal, node: Node, out=print) -> int:
    """One round; returns the number of new lines. A registration that cannot be read is read again next time."""
    new = 0
    for send in journal.sends():
        if send["id"] is None:
            continue
        before = journal.last_status(send["id"]) or {}
        if before.get("status") in ("rejected", "deregistered"):
            continue  # final
        try:
            row = node.registration(send["id"])
            if row["intent_id"] != send["family"]:
                raise Refused(f"the node lists it under {row['intent_id']}")
            now = reading(row)
        except (Refused, KeyError, TypeError) as e:
            out(f"pantau: {send['name']} ({send['id']}) not read: {e}")
            continue
        if any(before.get(k) != now[k] for k in KEPT):
            journal.add("status", name=send["name"], family=send["family"], id=send["id"], **now)
            out(f"pantau: {send['name']} ({send['id']}): {now['status']}, {now['outcome'] or 'undecided'} {now['reason'][:200]}")
            new += 1
    return new


def publish_records(journal: Journal, source, target) -> list[str]:
    """Records of adapters that were registered or refused here, with what the node said, for the repository."""
    sent, written = {s["name"]: s for s in journal.sends() if s["id"]}, []
    for path in sorted(source.glob("*.json")):
        record, send = json.loads(path.read_text()) | {"note": nilai.PAIRS_NOTE}, sent.get(path.stem)
        if send:
            said = journal.last_status(send["id"])
            record |= {"registration_id": send["id"], "transaction": send["tx"], "registered_at": send["at"],
                       "decision": said and {k: said[k] for k in KEPT} | {"read_at": said["at"]}}
        if not (target / path.name).exists() or json.loads((target / path.name).read_text()) != record:
            nilai.write_json(target / path.name, record)
            written.append(path.stem)
    return written


def champions(node: Node, families: list[str]) -> dict:
    """The registration that is active on each family now, or null where the foundation still judges."""
    active = {name: node.champion(name) for name in families}
    return {"note": "The adapter that the node lists as active on each family; null: none. Written by python -m penilai.pantau catat.",
            "read_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "families": {name: row and int(row["registration_id"]) for name, row in active.items()}}


def main(argv: list[str]) -> int:
    journal = Journal(STATE / JOURNAL)
    if argv == ["catat"]:
        print("written:", ", ".join(publish_records(journal, STATE / "adapter", tetapan.RECORDS)) or "nothing new")
        print("inventory:", inventori.write(tetapan.RECORDS, tetapan.RECORDS.parent / "inventori.json") or "no registration")
        node = Node(json.loads(CHAIN.read_text()))  # a refusal ends here and the old readings stay
        found = champions(node, [f["name"] for f in tetapan.load()["families"]])
        rounds = pertandingan.collect(node, [s["id"] for s in journal.sends() if s["id"]], lambda row: reading(row)["outcome"])
        nilai.write_json(tetapan.RECORDS.parent / "juara.json", found)
        nilai.write_json(tetapan.RECORDS.parent / "pertandingan.json", rounds)
        print("active:", ", ".join(f"{name} {number}" for name, number in found["families"].items() if number) or "none")
    elif argv:
        print(__doc__, file=sys.stderr)
        return 2
    else:
        poll(journal, Node(json.loads(CHAIN.read_text())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
