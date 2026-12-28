"""The hidden rounds of our registrations in numbers, as the node publishes them. Written to rekod/pertandingan.json by `python -m penilai.pantau catat`."""
from __future__ import annotations

import datetime as dt
import re

from penilai import nilai

PUBLIC = re.compile(r"ordered (\d+) of (\d+) public pairs correctly")


def hidden(row: dict) -> dict | None:
    """One round, or None when the node held none. After an early stop `pairs` is what was played; the opponent always plays the whole round."""
    e = row.get("eval") or {}
    if e.get("candidate_pairs") is None:
        return None
    rival = e.get("incumbent_registration_id")
    return {"opponent": nilai.FOUNDATION if e["opponent"] == "foundation" else f"registration-{int(rival)}",
            "right": round(e["candidate_win_rate"] * e["candidate_pairs"]), "pairs": e["candidate_pairs"],
            "opponent_right": round(e["incumbent_win_rate"] * e["incumbent_pairs"]), "opponent_pairs": e["incumbent_pairs"],
            "lead_needed": e.get("effective_margin_pairs"), "tie_breaks": e.get("tie_break_rounds") or 0, "stopped_early": bool(e.get("early_eliminated"))}


def judged(row: dict, outcome: str) -> dict:
    public = PUBLIC.search(row.get("rejection_reason") or "")
    return {"family": row["intent_id"], "outcome": outcome, "round": hidden(row),
            "public_pairs": {"right": int(public[1]), "pairs": int(public[2])} if public else None}


def collect(node, numbers: list[int], outcome) -> dict:
    """Every registration that the node has decided about; `outcome` sorts a row into won, lost and so on."""
    found = {}
    for number in numbers:
        row = node.registration(number)
        if said := outcome(row):
            found[str(number)] = judged(row, said)
    return {"note": "What the node measured for each of our registrations. Written by python -m penilai.pantau catat.",
            "read_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "registrations": found}
