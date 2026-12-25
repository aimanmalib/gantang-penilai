"""Fare and seat locks: when a hold ends, the price under it, a route that needs every leg, and the time left to pay."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"locked": "yes_no", "price": "unit", "expires_at": "date", "time_left": "unit"}
ERRORS = {"flipped_decision": "locked", "hour_off": "expires_at", "day_off": "expires_at", "later_leg": "expires_at",
          "forgot_fee": "price", "one_seat_off": "price", "other_fare": "price", "wrong_currency": "price", "hour_slip": "time_left", "minute_slip": "time_left"}
FORMS = {"price": bentuk.money, "expires_at": bentuk.moment, "time_left": bentuk.duration}
STAMP = "%Y-%m-%dT%H:%M"


def _ref(rng):
    return f"{rng.choice(SPEC['names']['prefix'])}-{rng.randint(1000, 9999)}"


def _route(rng):
    return " to ".join(rng.sample(SPEC["names"]["city"], 2))


def _moment(rng):
    return dt.datetime.combine(bentuk.random_day(rng), dt.time(rng.randrange(24), rng.randrange(0, 60, 5)))


def _asked(rng, end, inside):
    """A moment before the end of the hold, or at the end or after it."""
    return end - dt.timedelta(minutes=rng.randint(1, 60) * 5) if inside else end + dt.timedelta(minutes=rng.randint(0, 60) * 5)


def _late(rng, end):
    return {"hour_off": end + dt.timedelta(hours=rng.choice([-12, -2, -1, 1, 2, 12])), "day_off": end + dt.timedelta(rng.choice([-1, 1]))}


def hold(rng):
    placed, hours, inside = _moment(rng), rng.randint(6, 72), rng.random() < 0.5
    end = placed + dt.timedelta(hours=hours)
    asked = _asked(rng, end, inside)
    return Case({"placed": placed.strftime(STAMP), "hours": hours, "asked": asked.strftime(STAMP)}, {"locked": inside, "expires_at": end},
                {"flipped_decision": not inside} | _late(rng, end), FORMS,
                {"ref": _ref(rng), "route": _route(rng), "placed": bentuk.moment(rng, placed), "hours": hours, "asked": bentuk.moment(rng, asked)})


def legs(rng):
    inside, end = rng.random() < 0.5, _moment(rng)
    ends = [end, *(end + dt.timedelta(minutes=5 * rng.randint(6, 400)) for _ in range(rng.randint(1, 2)))]
    cities = rng.sample(SPEC["names"]["city"], len(ends) + 1)
    parts = [(f"{a} to {b}", until) for a, b, until in zip(cities, cities[1:], rng.sample(ends, len(ends)), strict=False)]
    asked = _asked(rng, end, inside)
    return Case({"legs": [[name, until.strftime(STAMP)] for name, until in parts], "asked": asked.strftime(STAMP)}, {"locked": inside, "expires_at": end},
                {"flipped_decision": not inside, "later_leg": rng.choice(ends[1:])} | _late(rng, end), FORMS,
                {"ref": _ref(rng), "route": f"{cities[0]} to {cities[-1]}", "asked": bentuk.moment(rng, asked),
                 "legs": "; ".join(f"{name} until {bentuk.moment(rng, until)}" for name, until in parts)})


def payment(rng):
    code, seats, fare, fee = rng.choice(bentuk.currencies()), rng.randint(1, 6), rng.randint(900, 42000), rng.randint(2, 40) * 50
    price = seats * fare + fee
    slips = {"forgot_fee": price - fee, "one_seat_off": price + rng.choice([-1, 1] if seats > 1 else [1]) * fare}
    inside = rng.random() < 0.5
    paid = price + rng.choice([0, 0, 500, 1250]) if inside else price - rng.choice([fee, fee // 2, *([fare] if seats > 1 else [])])
    return Case({"seats": seats, "fare": bentuk.cash(fare), "fee": bentuk.cash(fee), "paid": bentuk.cash(paid), "currency": code},
                {"locked": inside, "price": (price, code)},
                {"flipped_decision": not inside, "wrong_currency": (price, bentuk.other_currency(rng, code))} | {k: (v, code) for k, v in slips.items()}, FORMS,
                {"ref": _ref(rng), "route": _route(rng), "seats": bentuk.plural(seats, "seat"), "fare": f"{bentuk.cash(fare)} {code}",
                 "fee": f"{bentuk.cash(fee)} {code}", "paid": f"{bentuk.cash(paid)} {code}"})


def change(rng):
    code, seats, until, inside = rng.choice(bentuk.currencies()), rng.randint(1, 6), bentuk.random_day(rng), rng.random() < 0.5
    fare = rng.randint(1500, 42000)
    today = fare + rng.choice([-1, 1, 1, 1]) * rng.randint(100, fare // 2)
    bought = until - dt.timedelta(rng.randint(0, 9)) if inside else until + dt.timedelta(rng.randint(1, 9))
    valid, other = (fare, today) if inside else (today, fare)
    return Case({"seats": seats, "agreed": bentuk.cash(fare), "today": bentuk.cash(today), "until": until.isoformat(), "bought": bought.isoformat(), "currency": code},
                {"locked": inside, "price": (valid * seats, code)},
                {"flipped_decision": not inside, "other_fare": (other * seats, code), "wrong_currency": (valid * seats, bentuk.other_currency(rng, code)),
                 "one_seat_off": (valid * (seats + rng.choice([-1, 1] if seats > 1 else [1])), code)}, FORMS,
                {"ref": _ref(rng), "route": _route(rng), "seats": bentuk.plural(seats, "seat"), "agreed": f"{bentuk.cash(fare)} {code}",
                 "today": f"{bentuk.cash(today)} {code}", "until": bentuk.day(rng, until), "bought": bentuk.day(rng, bought)})


def window(rng):
    now, left, inside = _moment(rng), rng.randint(3, 60) * 5, rng.random() < 0.5
    needed = left - rng.randint(0, min(6, left // 5 - 1)) * 5 if inside else left + rng.randint(1, 6) * 5
    end = now + dt.timedelta(minutes=left)
    return Case({"now": now.strftime(STAMP), "end": end.strftime(STAMP), "needed": needed}, {"locked": inside, "time_left": left},
                {"flipped_decision": not inside, "hour_slip": left + (60 if left <= 60 else rng.choice([-60, 60])), "minute_slip": left + rng.choice([-10, 10])}, FORMS,
                {"ref": _ref(rng), "route": _route(rng), "now": bentuk.moment(rng, now), "end": bentuk.moment(rng, end), "needed": f"{needed} minutes"})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"hold": hold, "legs": legs, "payment": payment, "change": change, "window": window})
