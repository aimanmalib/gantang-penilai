"""Second path: pays person by person, uses up the stock day by day, marks every free minute, and sorts the offers."""
import datetime
from decimal import Decimal


def _free(times):
    first, last = (datetime.time.fromisoformat(t) for t in times)
    return set(range(first.hour * 60 + first.minute, last.hour * 60 + last.minute))


def answer(facts):
    if "people" in facts:
        bill = sum([facts["fare"]] * facts["people"] + [facts["rate"]] * facts["nights"])
        return {"amount": f"{bill} {facts['currency']}", "goal_met": not bill > facts["budget"]}
    if "log" in facts:
        worked = {tool for tool, result in facts["log"] if result == "ok"}
        return {"count": len([1 for _, result in facts["log"] if result != "ok"]), "status": set(facts["tools"]) <= worked}
    if "stock" in facts:
        day, left = datetime.date.fromisoformat(facts["start"]), facts["stock"]
        while left > 0:
            left -= facts["daily"]
            day += datetime.timedelta(days=1)
        return {"due": day.isoformat(), "goal_met": (day - datetime.date.fromisoformat(facts["arrives"])).days >= 0}
    if "exchange" in facts:
        money = Decimal(facts["exchange"]) * facts["sum"] - facts["fee"]
        return {"amount": f"{money} {facts['currency']}", "goal_met": money >= facts["needed"]}
    if "length" in facts:
        both = _free(facts["one"]) & _free(facts["two"])
        return {"overlap": f"{len(both)} minutes", "goal_met": facts["length"] <= len(both)}
    good = sorted(price for _, price, rating in facts["offers"] if not Decimal(rating) < Decimal(facts["minimum"]))
    if not good:
        raise ValueError("no shop is rated high enough")
    return {"amount": f"{good[0]} {facts['currency']}", "count": len(good), "goal_met": good[0] <= facts["budget"]}
