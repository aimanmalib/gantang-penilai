"""Second path: drops the best and the worst score, replays changes one point at a time, and rounds with decimals."""
import datetime
from decimal import ROUND_HALF_UP, Decimal


def answer(facts):
    if "scores" in facts:
        left = list(facts["scores"])
        left.remove(max(left))
        left.remove(min(left))
        score = left[0]
        return {"score": score, "confirmed": not score < facts["minimum"], "points": max(score, facts["minimum"]) - min(score, facts["minimum"])}
    if "claimed" in facts:
        score = facts["start"]
        for change in facts["down"]:
            score -= change
        for change in facts["up"]:
            score += change
        gap = facts["claimed"] - score
        return {"score": score, "confirmed": gap == 0, "points": gap if gap > 0 else -gap}
    if "limits" in facts:
        owed = room = Decimal(0)
        for balance, limit in zip(facts["balances"], facts["limits"], strict=True):
            owed += balance
            room += limit
        share = (owed * 100 / room).quantize(Decimal("0.1"), ROUND_HALF_UP)
        return {"utilisation": f"{share}%", "confirmed": share < facts["ceiling"]}
    day = datetime.date.fromisoformat(facts["issued"])
    for _ in range(facts["days"]):
        day += datetime.timedelta(days=1)
    return {"valid_until": day.isoformat(), "confirmed": datetime.date.fromisoformat(facts["used"]) <= day}
