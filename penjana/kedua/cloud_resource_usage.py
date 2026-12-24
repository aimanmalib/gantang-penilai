"""Second path: fills the quota piece by piece, bills machine by machine, and lets the volume grow day by day."""
import datetime
import statistics
from decimal import ROUND_HALF_UP, Decimal


def _tenth(value):
    return f"{Decimal(value).quantize(Decimal('0.1'), ROUND_HALF_UP)}%"


def answer(facts):
    if "quota" in facts:
        room = facts["quota"]
        for part in facts["parts"]:
            room -= part
        used = facts["quota"] - room
        return {"usage": f"{used} GB", "within_limit": room >= 0, "usage_percent": _tenth(Decimal(used) / Decimal(facts["quota"]) * 100)}
    if "machines" in facts:
        paid = -facts["free"]
        for _ in range(facts["machines"]):
            paid += facts["hours"]
        cost = Decimal(facts["price"]) * paid
        return {"cost": f"{cost} {facts['currency']}", "within_limit": not cost > facts["budget"]}
    if "readings" in facts:
        mean = statistics.mean(Decimal(r) for r in facts["readings"])
        return {"usage_percent": _tenth(mean), "peak": f"{max(facts['readings'])}%", "within_limit": not mean > facts["limit"]}
    if "daily" in facts:
        day, used = datetime.date.fromisoformat(facts["start"]), facts["used"]
        while used < facts["size"]:
            used += facts["daily"]
            day += datetime.timedelta(days=1)
        return {"full_on": day.isoformat(), "within_limit": facts["asked"] < day.isoformat()}
    total = 0
    for count, each in zip(facts["counts"], facts["each_mib"], strict=True):
        for _ in range(count):
            total += each
    return {"usage": f"{total} MiB", "within_limit": Decimal(total) / 1024 <= facts["node_gib"]}
