"""Second path: lets the clock run hour by hour or minute by minute, and collects the money seat by seat."""
import datetime
from fractions import Fraction

MINUTE = datetime.timedelta(minutes=1)


def _at(text):
    return datetime.datetime.fromisoformat(text)


def _collect(facts, fare, fee="0"):
    money = Fraction(fee)
    for _ in range(facts["seats"]):
        money += Fraction(fare)
    return money, f"{float(money):.2f} {facts['currency']}"


def answer(facts):
    if "hours" in facts:
        clock = _at(facts["placed"])
        for _ in range(facts["hours"]):
            clock += 60 * MINUTE
        return {"expires_at": clock.isoformat()[:16], "locked": _at(facts["asked"]) < clock}
    if "legs" in facts:
        ends = sorted(_at(until) for _, until in facts["legs"])
        return {"expires_at": ends[0].isoformat()[:16], "locked": all(_at(facts["asked"]) < end for end in ends)}
    if "fee" in facts:
        money, stated = _collect(facts, facts["fare"], facts["fee"])
        return {"price": stated, "locked": not Fraction(facts["paid"]) < money}
    if "until" in facts:
        late = (datetime.date.fromisoformat(facts["bought"]) - datetime.date.fromisoformat(facts["until"])).days > 0
        return {"price": _collect(facts, facts["today" if late else "agreed"])[1], "locked": not late}
    left, clock = 0, _at(facts["now"])
    if _at(facts["end"]) - clock > datetime.timedelta(100):
        raise ValueError("no hold runs that long")
    while clock < _at(facts["end"]):
        clock += MINUTE
        left += 1
    return {"time_left": f"{left} minutes", "locked": facts["needed"] <= left}
