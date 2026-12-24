"""Second path: walks the stay night by night and hands out rooms one at a time."""
import datetime
from fractions import Fraction


def _nights(facts):
    day = datetime.date.fromisoformat(facts["start"])
    out = []
    while len(out) < facts["nights"]:
        out.append(day)
        day += datetime.timedelta(days=1)
    return out, day


def _bill(price, facts):
    bill = Fraction(0)
    for _ in range(facts["nights"]):
        for _ in range(facts["rooms"]):
            bill += Fraction(price)
    return f"{float(bill):.2f} {facts['currency']}"


def answer(facts):
    if "offers" in facts:
        bookable = [(Fraction(price), price) for _, price, free in facts["offers"] if not free < facts["rooms"]]
        price = min(bookable)[1]
        return {"price_per_night": f"{price} {facts['currency']}", "total": _bill(price, facts)}
    stay, leave = _nights(facts)
    out = {"check_out": leave.isoformat()}
    if "closed_from" in facts:
        first, last = (datetime.date.fromisoformat(facts[k]) for k in ("closed_from", "closed_to"))
        return out | {"available": not any(first <= night <= last for night in stay)}
    if "free" in facts:
        left = sorted(count for _, count in zip(stay, facts["free"], strict=False))[0]
    else:
        left = facts["all_rooms"]
        for taken in (facts["booked"], facts["closed"]):
            left -= taken
        out["total"] = _bill(facts["rate"], facts)
    return out | {"rooms_left": left, "available": left - facts["rooms"] >= 0}
