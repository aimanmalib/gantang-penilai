"""Purchase checks: the total of an order, its line in a shop ledger, a list of orders, instalments, a return period, and parcels that make up a delivery."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"verified": "yes_no", "amount": "unit", "orders": "number", "items": "number", "last_day": "date"}
ERRORS = {"flipped_decision": "verified", "wrong_currency": "amount", "forgot_shipping": "amount", "forgot_discount": "amount", "skipped_line": "amount",
          "other_order": "amount", "skipped_payment": "amount", "miscounted_orders": "orders", "counted_all": "orders", "miscounted_items": "items",
          "skipped_parcel": "items", "day_off": "last_day", "week_off": "last_day"}
FORMS = {"amount": bentuk.money, "orders": lambda rng, v: str(v), "items": lambda rng, v: str(v), "last_day": bentuk.day}


def _order(rng):
    return f"{rng.choice('ABCDEFGHKMNPRSTW')}-{rng.randint(10_000, 99_999)}"


def _start(rng):
    """A currency, and the order and the shop every question names."""
    return rng.choice(bentuk.currencies()), {"order": _order(rng), "shop": rng.choice(SPEC["names"]["shop"])}


def _amounts(rng, code, right, **wrong):
    """Errors in an amount, each with its currency."""
    return {"wrong_currency": (right * 100, bentuk.other_currency(rng, code))} | {name: (value * 100, code) for name, value in wrong.items()}


def total(rng):
    code, words = _start(rng)
    lines = [[item, rng.randint(1, 5), rng.randint(4, 180)] for item in rng.sample(SPEC["names"]["item"], rng.randint(2, 3))]
    shipping, discount = rng.randint(3, 25), rng.randint(2, 20)
    goods = sum(number * price for _, number, price in lines)
    due, good = goods + shipping - discount, rng.random() < 0.5
    _, number, price = rng.choice(lines)
    charged = due if good else rng.choice([goods + shipping, due - shipping, due + rng.randint(1, 9), due + 10])
    return Case({"lines": lines, "shipping": shipping, "discount": discount, "charged": charged, "currency": code}, {"verified": good, "amount": (due * 100, code)},
                {"flipped_decision": not good}
                | _amounts(rng, code, due, forgot_shipping=due - shipping, forgot_discount=due + discount, skipped_line=due - number * price), FORMS,
                words | {"lines": ", ".join(f"{n} {item} at {p} {code}" for item, n, p in lines), "shipping": f"{shipping} {code}", "discount": f"{discount} {code}",
                         "charged": f"{charged} {code}"})


def ledger(rng):
    code, words = _start(rng)
    good, number = rng.random() < 0.5, rng.randint(3, 4)
    amounts = rng.sample(range(8, 900), number)
    states = [rng.choice(["paid", "paid", "pending", "cancelled"]) for _ in range(number)]
    states[0] = "paid" if good else rng.choice(["pending", "cancelled"])
    lines = [[name, state, amount] for name, state, amount in zip([words["order"], *(_order(rng) for _ in amounts[1:])], states, amounts, strict=True)]
    rng.shuffle(lines)
    return Case({"ledger": lines, "order": words["order"], "currency": code}, {"verified": good, "amount": (amounts[0] * 100, code)},
                {"flipped_decision": not good} | _amounts(rng, code, amounts[0], other_order=rng.choice(amounts[1:])), FORMS,
                words | {"ledger": "; ".join(f"{name} {state} {amount} {code}" for name, state, amount in lines)})


def _near(rng, order):
    """Another order number that differs in one digit."""
    at = rng.randint(3, len(order) - 1)
    return f"{order[:at]}{(int(order[at]) + rng.randint(1, 9)) % 10}{order[at + 1:]}"


def history(rng):
    _, words = _start(rng)
    good, shops = rng.random() < 0.5, rng.sample([s for s in SPEC["names"]["shop"] if s != words["shop"]], 2)
    own, others = rng.randint(1, 4), rng.randint(1, 3)
    lines = [[_order(rng), words["shop"]] for _ in range(own)] + [[_order(rng), rng.choice(shops)] for _ in range(others)]
    if good:
        lines[0][0] = words["order"]
    elif rng.random() < 0.5:
        lines[own][0] = words["order"]  # the number exists, at another shop
    else:
        lines[0][0] = _near(rng, words["order"])
    rng.shuffle(lines)
    return Case({"history": lines, "order": words["order"], "shop": words["shop"]}, {"verified": good, "orders": own},
                {"flipped_decision": not good, "miscounted_orders": own + rng.choice([-1, 1]), "counted_all": own + others}, FORMS,
                words | {"history": ", ".join(f"{name} {shop}" for name, shop in lines)})


def instalments(rng):
    code, words = _start(rng)
    parts, good = [rng.randint(10, 300) for _ in range(rng.randint(2, 4))], rng.random() < 0.5
    paid = sum(parts)
    price = paid if good else paid + rng.choice([rng.randint(1, 20), rng.randint(20, 200)])
    return Case({"payments": parts, "price": price, "currency": code}, {"verified": good, "amount": (paid * 100, code)},
                {"flipped_decision": not good} | _amounts(rng, code, paid, skipped_payment=paid - rng.choice(parts)), FORMS,
                words | {"payments": bentuk.listed(f"{part} {code}" for part in parts), "price": f"{price} {code}"})


def period(rng):
    _, words = _start(rng)
    bought, days, good = bentuk.random_day(rng), rng.choice([10, 14, 21, 28, 30, 45, 60, 90, 100]), rng.random() < 0.5
    last = bought + dt.timedelta(days)
    sent = last - dt.timedelta(rng.randint(0, min(9, days - 1))) if good else last + dt.timedelta(rng.randint(1, 9))
    return Case({"bought": bought.isoformat(), "days": days, "returned": sent.isoformat()}, {"verified": good, "last_day": last},
                {"flipped_decision": not good, "day_off": bentuk.near_day(rng, last), "week_off": last + dt.timedelta(rng.choice([-7, 7]))}, FORMS,
                words | {"bought": bentuk.day(rng, bought), "days": f"{days} days", "returned": bentuk.day(rng, sent)})


def parcels(rng):
    _, words = _start(rng)
    parts, good = [rng.randint(2, 30) for _ in range(rng.randint(2, 4))], rng.random() < 0.5
    number = sum(parts)
    wanted = number if good else number + rng.randint(1, 12)
    return Case({"parcels": parts, "wanted": wanted}, {"verified": good, "items": number},
                {"flipped_decision": not good, "miscounted_items": number + rng.choice([-2, -1, 1, 2]), "skipped_parcel": number - rng.choice(parts)}, FORMS,
                words | {"item": rng.choice(SPEC["names"]["item"]), "parcels": bentuk.listed(parts), "wanted": wanted})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"total": total, "ledger": ledger, "history": history, "instalments": instalments, "period": period, "parcels": parcels})
