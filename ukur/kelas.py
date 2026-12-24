"""Records how the node judges each family of set A (rekod/kelas.json): python3 ukur/kelas.py

The kit's list of intents is older than these families, so the package check (pelayan/semak) takes the class from this reading of the node.
"""
import datetime as dt
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = "https://devnode.telegraphprotocol.com/engine/v1/intents"


def classes(intents: list[dict], families: set[str]) -> dict[str, str]:
    """family -> class, from the entries the node says a family adapter serves. Two answers for one family are an error."""
    found: dict[str, set] = {f: set() for f in families}
    for row in intents:
        plan = row.get("adapter_registration") or {}
        if plan.get("register_on") in found and plan.get("serves_intent"):
            found[plan["register_on"]].add(plan["tested_as"])
    if unclear := sorted(f for f, seen in found.items() if len(seen) != 1):
        raise ValueError(f"no single class for {', '.join(unclear)}")
    return {f: seen.pop() for f, seen in sorted(found.items())}


if __name__ == "__main__":
    with urllib.request.urlopen(SOURCE, timeout=60) as reply:
        read = json.load(reply)["intents"]
    wanted = {row["family"] for row in json.loads((ROOT / "teras" / "set-intent.json").read_text())["A"]}
    record = {"source": SOURCE, "read_at": f"{dt.datetime.now(dt.UTC):%Y-%m-%dT%H:%MZ}", "classes": classes(read, wanted)}
    (ROOT / "rekod" / "kelas.json").write_text(json.dumps(record, indent=1) + "\n")
    sys.stdout.write(json.dumps(record["classes"]) + "\n")
