"""The shared start: one kind of question for each trade the adapters work in, before a family gets pairs of its own."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"ok": "yes_no", "amount": "unit", "percent": "unit", "time": "unit", "count": "number", "due": "date"}
ERRORS = {"flipped_decision": "ok", "skipped_item": "amount", "other_currency": "amount", "one_unit_off": "amount", "share_slip": "percent", "swapped_share": "percent",
          "hour_slip": "time", "minute_slip": "time", "miscount": "count", "counted_all": "count", "day_off": "due", "week_off": "due"}
FORMS = {"amount": bentuk.money, "percent": bentuk.percent, "time": bentuk.duration, "count": bentuk.count, "due": bentuk.day}


def _code(rng, short):
    return f"{short}-{rng.randint(1000, 9999)}"


def _miss(rng, number):
    return max(0, number + rng.choice([-1, 1])) if number else 1


def purchase(rng):
    code, pieces, each = rng.choice(bentuk.currencies()), rng.randint(2, 15), rng.randint(300, 24000)
    shipping, discount = rng.randint(2, 60) * 100, rng.randint(1, 5) * 50
    total = pieces * each + shipping - discount
    slips = {"skipped_item": total - shipping, "one_unit_off": total + rng.choice([-1, 1]) * each}
    same = rng.random() < 0.5
    charged = total if same else rng.choice([*slips.values(), total + 2 * discount])
    return Case({"pieces": pieces, "each": bentuk.cash(each), "shipping": bentuk.cash(shipping),
                 "discount": bentuk.cash(discount), "charged": bentuk.cash(charged), "currency": code},
                {"ok": same, "amount": (total, code)},
                {"flipped_decision": not same, "other_currency": (total, bentuk.other_currency(rng, code))} | {k: (v, code) for k, v in slips.items()}, FORMS,
                {"ref": _code(rng, "order"), "pieces": pieces, "item": rng.choice(SPEC["names"]["item"]), "each": f"{bentuk.cash(each)} {code}",
                 "shipping": f"{bentuk.cash(shipping)} {code}", "discount": f"{bentuk.cash(discount)} {code}", "charged": f"{bentuk.cash(charged)} {code}"})


def delivery(rng):
    sent, days = bentuk.random_day(rng), rng.randint(2, 21)
    due = sent + dt.timedelta(days)
    fits = rng.random() < 0.5
    needed = due + dt.timedelta(rng.randint(0, 6)) if fits else due - dt.timedelta(rng.randint(1, min(days, 6)))
    return Case({"sent": sent.isoformat(), "days": days, "needed": needed.isoformat()}, {"ok": fits, "due": due},
                {"flipped_decision": not fits, "day_off": bentuk.near_day(rng, due), "week_off": due + dt.timedelta(rng.choice([-7, 7]))}, FORMS,
                {"ref": _code(rng, "parcel"), "sent": bentuk.day(rng, sent), "days": days, "needed": bentuk.day(rng, needed)})


def freight(rng):
    code, base, rate, weight = rng.choice(bentuk.currencies()), rng.randint(3, 40) * 100, rng.randint(40, 900), rng.randint(2, 70)
    cost, limit = base + rate * weight, rng.randint(2, 70)
    return Case({"base": bentuk.cash(base), "rate": bentuk.cash(rate), "weight": weight, "limit": limit, "currency": code},
                {"ok": weight <= limit, "amount": (cost, code)},
                {"flipped_decision": weight > limit, "skipped_item": (rate * weight, code), "one_unit_off": (cost + rng.choice([-1, 1]) * rate, code),
                 "other_currency": (cost, bentuk.other_currency(rng, code))}, FORMS,
                {"ref": _code(rng, "shipment"), "base": f"{bentuk.cash(base)} {code}", "rate": f"{bentuk.cash(rate)} {code}", "weight": f"{weight} kg",
                 "limit": f"{limit} kg"})


def connection(rng):
    lands = dt.datetime.combine(bentuk.random_day(rng), dt.time(rng.randrange(24), rng.randrange(0, 60, 5)))
    gap = rng.randint(5, 80) * 5
    needed = max(20, gap + rng.choice([-1, 1]) * rng.randint(1, 12) * 5) if rng.random() < 0.9 else gap
    leaves = lands + dt.timedelta(minutes=gap)
    return Case({"lands": f"{lands:%Y-%m-%dT%H:%M}", "leaves": f"{leaves:%Y-%m-%dT%H:%M}", "needed": needed}, {"ok": gap >= needed, "time": gap},
                {"flipped_decision": gap < needed, "hour_slip": gap + (60 if gap <= 60 else rng.choice([-60, 60])),
                 "minute_slip": gap + rng.choice([-10, 10] if gap > 10 else [10])},
                FORMS, {"ref": _code(rng, "trip"), "lands": bentuk.moment(rng, lands), "leaves": bentuk.moment(rng, leaves), "needed": f"{needed} minutes"})


def tasks(rng):
    names = rng.sample(SPEC["names"]["task"], rng.randint(4, 8))
    done = rng.sample(names, rng.randint(1, len(names) - 1))
    share = bentuk.tenths_of(len(done), len(names))
    target = rng.choice([t for t in (30, 40, 50, 60, 70, 75, 80, 90) if t * 10 != share])
    left = len(names) - len(done)
    return Case({"tasks": names, "done": done, "target": target}, {"ok": share > target * 10, "percent": share, "count": left},
                {"flipped_decision": share < target * 10, "swapped_share": 1000 - share, "share_slip": bentuk.tenths_of(len(done), len(names) + 1),
                 "miscount": _miss(rng, left),
                 "counted_all": len(names)}, FORMS,
                {"ref": _code(rng, "job"), "tasks": ", ".join(names), "done": ", ".join(done), "target": f"{target}%"})


def ports(rng):
    found = sorted(rng.sample([21, 22, 25, 53, 80, 110, 143, 443, 445, 993, 3306, 3389, 5432, 6379, 8080, 8443, 9200, 27017], rng.randint(3, 7)))
    extra = rng.sample(found, 0 if rng.random() < 0.5 else rng.randint(1, len(found) - 1))
    allowed = [p for p in found if p not in extra]
    return Case({"found": found, "allowed": allowed}, {"ok": not extra, "count": len(extra)},
                {"flipped_decision": bool(extra), "miscount": _miss(rng, len(extra)), "counted_all": len(found)}, FORMS,
                {"ref": _code(rng, "host"), "found": ", ".join(map(str, found)), "allowed": ", ".join(map(str, allowed))})


def spending(rng):
    code, paid = rng.choice(bentuk.currencies()), [rng.randint(4, 900) for _ in range(rng.randint(3, 6))]
    total = sum(paid)
    limit = total + rng.randint(0, 200) if rng.random() < 0.5 else max(1, total - rng.randint(1, 200))
    return Case({"paid": paid, "limit": limit, "currency": code}, {"ok": total <= limit, "amount": (total * 100, code)},
                {"flipped_decision": total > limit, "skipped_item": ((total - rng.choice(paid)) * 100, code),
                 "other_currency": (total * 100, bentuk.other_currency(rng, code))},
                FORMS, {"ref": _code(rng, "card"), "paid": ", ".join(map(str, paid)), "limit": f"{limit} {code}", "currency": code})


def posting(rng):
    days, daily = rng.randint(2, 30), rng.randint(2, 160)
    limit = max(1, daily + rng.choice([-1, 1]) * rng.randint(1, 30))
    return Case({"posts": days * daily, "days": days, "limit": limit}, {"ok": daily <= limit, "count": daily},
                {"flipped_decision": daily > limit, "miscount": _miss(rng, daily), "counted_all": days * daily}, FORMS,
                {"ref": _code(rng, "account"), "posts": days * daily, "days": days, "limit": limit})


def overlap(rng):
    words = rng.sample(SPEC["names"]["word"], rng.randint(6, 10))
    shared = rng.randint(1, len(words) - 2)
    cut = rng.randint(shared + 1, len(words) - 1)
    left, right = words[:cut], words[:shared] + words[cut:]
    rng.shuffle(left)
    rng.shuffle(right)
    share = bentuk.tenths_of(shared, len(words))
    target = rng.choice([t for t in (20, 30, 40, 50, 60) if t * 10 != share])
    return Case({"left": left, "right": right, "target": target}, {"ok": share > target * 10, "percent": share, "count": shared},
                {"flipped_decision": share < target * 10, "swapped_share": 1000 - share, "share_slip": bentuk.tenths_of(shared, len(left)), "miscount": _miss(rng, shared),
                 "counted_all": len(words)}, FORMS,
                {"ref": _code(rng, "pair"), "left": ", ".join(left), "right": ", ".join(right), "target": f"{target}%"})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"purchase": purchase, "delivery": delivery, "freight": freight, "connection": connection, "tasks": tasks, "ports": ports,
                                          "spending": spending, "posting": posting, "overlap": overlap})
