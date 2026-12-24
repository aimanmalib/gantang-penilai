"""Flight availability: seats left after sales and holds, the lowest fare with enough seats, operating days, and the close of booking."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"available": "yes_no", "seats_left": "number", "price": "unit", "total": "unit", "next_date": "date", "closes": "date"}
ERRORS = {"flipped_decision": "available", "forgot_held_seats": "seats_left", "miscounted_seats": "seats_left", "full_cabin_fare": "price",
          "wrong_currency": "price", "one_passenger_off": "total", "single_fare": "total", "total_currency": "total",
          "neighbour_day": "next_date", "week_off": "next_date", "hour_off": "closes", "closing_day_off": "closes", "departure_time": "closes"}
FORMS = {"seats_left": bentuk.count, "price": bentuk.money, "total": bentuk.money, "next_date": bentuk.day, "closes": bentuk.moment}
WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _flight(rng):
    here, there = rng.sample(SPEC["names"]["city"], 2)
    number = f"{rng.choice(SPEC['names']['carrier'])}{rng.randint(100, 989)}"
    return {"flight": number, "route": f"{here} to {there}"}


def _party(n):
    return bentuk.plural(n, "passenger")


def seats(rng):
    party, held, sold = rng.randint(1, 7), rng.randint(1, 9), rng.randint(60, 290)
    fits = rng.random() < 0.5
    left = rng.randint(party, party + 8) if fits else rng.randint(0, party - 1)
    return Case({"seats": left + held + sold, "sold": sold, "held": held, "party": party},
                {"available": fits, "seats_left": left},
                {"flipped_decision": not fits, "forgot_held_seats": left + held, "miscounted_seats": left + rng.choice([-1, 1, 2]) if left else 1}, FORMS,
                _flight(rng) | {"date": bentuk.day(rng, bentuk.random_day(rng)), "seats": left + held + sold, "sold": sold, "held": held, "party": _party(party)})


def cabins(rng):
    party, code = rng.randint(1, 5), rng.choice(bentuk.currencies())
    fares = sorted(rng.sample(range(39, 1400), 3))
    fares = [f * 100 + (50 if rng.random() < 0.2 else 0) for f in fares]
    best = rng.choice([0, 1, 1, 2])  # the cheaper fares have too few seats
    left = [rng.randint(0, party - 1) if n < best else rng.randint(party, party + 7) for n in range(3)]
    offers = list(zip(rng.sample(SPEC["names"]["fare"], 3), fares, left, strict=True))
    rng.shuffle(offers)
    fare, other = fares[best], fares[rng.randrange(best)] if best else fares[1]
    return Case({"offers": [[k, bentuk.cash(f), n] for k, f, n in offers], "party": party, "currency": code},
                {"price": (fare, code), "total": (fare * party, code)},
                {"full_cabin_fare": (other, code), "wrong_currency": (fare, bentuk.other_currency(rng, code)),
                 "one_passenger_off": (fare * (party + rng.choice([-1, 1]) if party > 1 else 2 * fare), code), "single_fare": (fare, code),
                 "total_currency": (fare * party, bentuk.other_currency(rng, code))}, FORMS,
                _flight(rng) | {"date": bentuk.day(rng, bentuk.random_day(rng)), "party": _party(party), "currency": code,
                                "offers": "; ".join(f"{k} {bentuk.cash(f)} {code}, {bentuk.plural(n, 'seat')}" for k, f, n in offers)})


def weekdays(rng):
    wanted = bentuk.random_day(rng)
    runs = rng.random() < 0.5
    today = wanted.weekday()
    others = rng.sample([d for d in range(7) if d != today], rng.randint(1, 3))
    days = sorted([today, *others] if runs else others)
    ahead = min((d - today) % 7 for d in days)
    following = wanted + dt.timedelta(ahead)
    return Case({"date": wanted.isoformat(), "days": [WEEK[d] for d in days]},
                {"available": runs, "next_date": following},
                {"flipped_decision": not runs, "neighbour_day": following + dt.timedelta(rng.choice([1, 2] if runs else [-1, 1])),
                 "week_off": following + dt.timedelta(7)}, FORMS,
                _flight(rng) | {"date": bentuk.day(rng, wanted), "days": bentuk.listed(WEEK[d] for d in days) if len(days) > 1 else WEEK[days[0]]})


def closing(rng):
    leaves = dt.datetime.combine(bentuk.random_day(rng), dt.time(rng.randrange(24), rng.choice(range(0, 60, 5))))
    hours = rng.choice([1, 2, 3, 4, 6, 8, 12, 24, 36, 48, 72])
    closes = leaves - dt.timedelta(hours=hours)
    still = rng.random() < 0.5
    asked = closes + dt.timedelta(minutes=rng.choice([-1, 1] if rng.random() < 0.2 else [5, 20, 45, 90, 200, 600]) * (1 if not still else -1))
    still = asked < closes
    return Case({"leaves": f"{leaves:%Y-%m-%dT%H:%M}", "hours": hours, "asked": f"{asked:%Y-%m-%dT%H:%M}"},
                {"available": still, "closes": closes},
                {"flipped_decision": not still, "hour_off": closes + dt.timedelta(hours=rng.choice([-2, -1, 1, 2])),
                 "closing_day_off": closes + dt.timedelta(rng.choice([-1, 1])), "departure_time": leaves}, FORMS,
                _flight(rng) | {"leaves": bentuk.moment(rng, leaves), "hours": bentuk.plural(hours, "hour"), "asked": bentuk.moment(rng, asked)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"seats": seats, "cabins": cabins, "weekdays": weekdays, "closing": closing})
