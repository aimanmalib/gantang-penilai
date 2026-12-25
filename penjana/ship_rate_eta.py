"""Shipping rates and arrival dates: weight steps, business days, the cheapest quote in time, volume weight, surcharges, and a route in legs."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"rate": "unit", "weight": "unit", "transit_days": "unit", "eta": "date", "in_time": "yes_no", "in_budget": "yes_no"}
ERRORS = {"wrong_currency": "rate", "forgot_first": "rate", "rounded_down": "rate", "ignored_deadline": "rate", "smaller_weight": "rate", "forgot_fuel": "rate",
          "forgot_fee": "rate", "weight_slip": "weight", "wrong_quote": "transit_days", "skipped_leg": "transit_days", "leg_twice": "transit_days",
          "counted_weekend": "eta", "day_off": "eta", "flipped_arrival": "in_time", "flipped_budget": "in_budget"}
FORMS = {"rate": bentuk.money, "weight": lambda rng, v: rng.choice([f"{v} kg", f"{v} kilograms", f"{v * 1000:,} g"]),
         "transit_days": lambda rng, v: rng.choice([bentuk.plural(v, "day"), f"{v * 24} hours"]), "eta": bentuk.day}


def _start(rng):
    """The places and the reference every question names, and the currency."""
    origin, destination = rng.sample(SPEC["names"]["city"], 2)
    return rng.choice(bentuk.currencies()), {"ref": f"parcel-{rng.randint(1000, 9999)}", "origin": origin, "destination": destination}


def _rates(rng, code, right, **wrong):
    """Errors in a rate, each amount with its currency."""
    return {"wrong_currency": (right, bentuk.other_currency(rng, code))} | {name: (cents, code) for name, cents in wrong.items()}


def steps(rng):
    code, words = _start(rng)
    grams, first, more = rng.randint(11, 290) * 100, rng.randint(4, 60), rng.randint(2, 15)
    begun = -(-grams // 1000)
    rate = (first + (begun - 1) * more) * 100
    weight = f"{grams / 1000:.1f}"
    return Case({"weight": weight, "first": first, "more": more, "currency": code}, {"rate": (rate, code), "weight": begun},
                _rates(rng, code, rate, forgot_first=(begun - 1) * more * 100, rounded_down=(first + (grams // 1000 - 1) * more) * 100)
                | {"weight_slip": begun + rng.choice([-1, 1])}, FORMS,
                words | {"kilos": f"{weight} kg", "first": f"{first} {code}", "more": f"{more} {code}"})


def arrival(rng):
    _, words = _start(rng)
    sent, number = bentuk.random_day(rng), rng.randint(2, 12)
    sent -= dt.timedelta(max(0, sent.weekday() - 4))
    weeks, rest = divmod(number, 5)
    eta = sent + dt.timedelta(weeks * 7 + rest + (2 if sent.weekday() + rest > 4 else 0))
    good = rng.random() < 0.5
    needed = eta + dt.timedelta(rng.randint(0, 4)) if good else eta - dt.timedelta(rng.randint(1, 4))
    return Case({"sent": sent.isoformat(), "days": number, "needed": needed.isoformat()}, {"eta": eta, "in_time": good},
                {"flipped_arrival": not good, "counted_weekend": sent + dt.timedelta(number), "day_off": bentuk.near_day(rng, eta)}, FORMS,
                words | {"sent": bentuk.day(rng, sent), "weekday": f"{sent:%A}", "days": number, "needed": bentuk.day(rng, needed)})


def quotes(rng):
    code, words = _start(rng)
    names, limit = rng.sample(SPEC["names"]["carrier"], rng.randint(3, 5)), rng.randint(3, 9)
    prices, fit = rng.sample(range(8, 240), len(names)), rng.randint(1, len(names) - 1)
    times = [rng.randint(1, limit) if n < fit else rng.randint(limit + 1, limit + 8) for n in range(len(names))]
    price, time = min(zip(prices[:fit], times[:fit], strict=True))
    lines = list(zip(names, prices, times, strict=True))
    rng.shuffle(lines)
    return Case({"quotes": [list(line) for line in lines], "limit": limit, "currency": code}, {"rate": (price * 100, code), "transit_days": time},
                _rates(rng, code, price * 100, ignored_deadline=min(prices) * 100) | {"wrong_quote": rng.choice([t for t in times if t != time])}, FORMS,
                words | {"limit": f"{limit} days", "quotes": "; ".join(f"{n} {p} {code}, {bentuk.plural(t, 'day')}" for n, p, t in lines)})


def volume(rng):
    code, words = _start(rng)
    while True:
        sides = [rng.randint(2, 12) * 10 for _ in range(3)]
        space = sides[0] * sides[1] * sides[2]
        if space % 5000 == 0 and 1 < space // 5000 <= 120:
            break
    bulk, price = space // 5000, rng.randint(2, 14)
    scale = max(1, bulk + rng.choice([-1, 1]) * rng.randint(1, max(2, bulk // 2)))
    if scale == bulk:
        scale += 1
    billed = max(bulk, scale)
    return Case({"sides": sides, "divisor": 5000, "scale": scale, "price": price, "currency": code}, {"rate": (billed * price * 100, code), "weight": billed},
                _rates(rng, code, billed * price * 100, smaller_weight=min(bulk, scale) * price * 100) | {"weight_slip": min(bulk, scale)}, FORMS,
                words | {"sides": " x ".join(map(str, sides)), "scale": f"{scale} kg", "price": f"{price} {code}"})


def surcharge(rng):
    code, words = _start(rng)
    base, fuel, fee = rng.randint(15, 400), rng.randint(3, 25), rng.randint(2, 30)
    rate, good = base * (100 + fuel) + fee * 100, rng.random() < 0.5
    budget = -(-rate // 100) + rng.randint(0, 25) if good else (rate - 1) // 100 - rng.randint(0, min(25, base // 2))
    return Case({"base": base, "fuel": fuel, "fee": fee, "budget": budget, "currency": code}, {"rate": (rate, code), "in_budget": good},
                _rates(rng, code, rate, forgot_fuel=(base + fee) * 100, forgot_fee=rate - fee * 100) | {"flipped_budget": not good}, FORMS,
                words | {"base": f"{base} {code}", "fuel": f"{fuel}%", "fee": f"{fee} {code}", "budget": f"{budget} {code}"})


def route(rng):
    _, words = _start(rng)
    legs = [[name, rng.randint(1, 14)] for name in rng.sample(SPEC["names"]["leg"], rng.randint(3, 4))]
    sent, total, leg = bentuk.random_day(rng), sum(days for _, days in legs), rng.choice(legs)[1]
    eta = sent + dt.timedelta(total)
    return Case({"legs": legs, "sent": sent.isoformat()}, {"transit_days": total, "eta": eta},
                {"skipped_leg": total - leg, "leg_twice": total + leg, "day_off": bentuk.near_day(rng, eta)}, FORMS,
                words | {"sent": bentuk.day(rng, sent), "legs": ", ".join(f"{name} {bentuk.plural(days, 'day')}" for name, days in legs)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"steps": steps, "arrival": arrival, "quotes": quotes, "volume": volume, "surcharge": surcharge, "route": route})
