"""Second path: walks through items, days and minutes one by one, and compares sets by hand."""
import datetime
from decimal import ROUND_HALF_UP, Decimal


def _percent(part, whole):
    return Decimal(part * 100 / Decimal(whole)).quantize(Decimal("0.1"), ROUND_HALF_UP)


def _walk(day, days):
    day = datetime.date.fromisoformat(day)
    for _ in range(days):
        day += datetime.timedelta(days=1)
    return day.isoformat()


def _purchase(f):
    owed = Decimal(f["shipping"])
    for _ in range(f["pieces"]):
        owed += Decimal(f["each"])
    owed -= Decimal(f["discount"])
    return {"amount": f"{owed} {f['currency']}", "ok": owed == Decimal(f["charged"])}


def _delivery(f):
    due = _walk(f["sent"], f["days"])
    return {"due": due, "ok": not due > f["needed"]}


def _freight(f):
    cost = Decimal(f["base"])
    for _ in range(f["weight"]):
        cost += Decimal(f["rate"])
    return {"amount": f"{cost} {f['currency']}", "ok": f["limit"] - f["weight"] >= 0}


def _connection(f):
    first, last = (datetime.datetime.fromisoformat(f[k]) for k in ("lands", "leaves"))
    minutes = 0
    while first < last:
        first += datetime.timedelta(minutes=1)
        minutes += 1
    return {"time": f"{minutes} minutes", "ok": not minutes < f["needed"]}


def _tasks(f):
    open_ = [t for t in f["tasks"] if t not in f["done"]]
    share = _percent(len(f["tasks"]) - len(open_), len(f["tasks"]))
    return {"count": len(open_), "percent": f"{share}%", "ok": share >= f["target"]}


def _ports(f):
    unexpected = set(f["found"]).difference(f["allowed"])
    return {"count": len(unexpected), "ok": unexpected == set()}


def _spending(f):
    room = f["limit"]
    for payment in f["paid"]:
        room -= payment
    return {"amount": f"{f['limit'] - room} {f['currency']}", "ok": room >= 0}


def _posting(f):
    daily = 0
    while (daily + 1) * f["days"] <= f["posts"]:
        daily += 1
    return {"count": daily, "ok": f["posts"] <= f["limit"] * f["days"]}


def _overlap(f):
    both, either = set(f["left"]) & set(f["right"]), set(f["left"]) | set(f["right"])
    share = _percent(len(both), len(either))
    return {"count": len(both), "percent": f"{share}%", "ok": share >= f["target"]}


BY_FACT = {"pieces": _purchase, "sent": _delivery, "base": _freight, "lands": _connection, "tasks": _tasks, "found": _ports,
           "paid": _spending, "posts": _posting, "left": _overlap}


def answer(facts):
    return next(solve(facts) for key, solve in BY_FACT.items() if key in facts)
