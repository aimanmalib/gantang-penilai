"""Hotel availability: free rooms night by night, rooms left after bookings, the cheapest bookable rate, and closed periods."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"available": "yes_no", "rooms_left": "number", "price_per_night": "unit", "total": "unit", "check_out": "date"}
ERRORS = {"flipped_decision": "available", "other_night": "rooms_left", "forgot_closed_rooms": "rooms_left", "miscounted_rooms": "rooms_left",
          "sold_out_rate": "price_per_night", "wrong_currency": "price_per_night", "one_night_off": "total", "one_room_only": "total",
          "total_currency": "total", "check_out_off": "check_out"}
FORMS = {"rooms_left": bentuk.count, "price_per_night": bentuk.money, "total": bentuk.money, "check_out": bentuk.day}


def _nights(n):
    return bentuk.plural(n, "night")


def _rooms(n):
    return bentuk.plural(n, "room")


def _hotel(rng):
    return f"{rng.choice(SPEC['names']['first'])} {rng.choice(SPEC['names']['last'])}"


def _stay(rng, longest=9):
    start, nights = bentuk.random_day(rng), rng.randint(2, longest)
    return start, nights, start + dt.timedelta(nights)


def _rate(rng):
    return rng.randint(45, 620) * 100 + rng.choice([0, 0, 50, 95])


def nights(rng):
    start, stay, end = _stay(rng, 6)
    rooms = rng.randint(1, 5)
    fits = rng.random() < 0.5
    left = rng.randint(rooms, rooms + 4) if fits else rng.randint(0, rooms - 1)
    free = [left + rng.randint(0, 7) for _ in range(stay)]
    free[rng.randrange(stay)] = left
    free.append(rng.choice([n for n in range(12) if n != left]))  # the night of check-out, which the guest does not need
    others = [n for n in free if n != left]
    return Case({"start": start.isoformat(), "nights": stay, "rooms": rooms, "free": free},
                {"available": fits, "rooms_left": left, "check_out": end},
                {"flipped_decision": not fits, "other_night": rng.choice(others), "check_out_off": bentuk.near_day(rng, end)}, FORMS,
                {"hotel": _hotel(rng), "check_in": bentuk.day(rng, start), "nights": _nights(stay), "rooms": _rooms(rooms), "free": ", ".join(map(str, free))})


def stock(rng):
    start, stay, end = _stay(rng)
    rooms, closed, booked = rng.randint(1, 6), rng.randint(1, 9), rng.randint(20, 180)
    fits = rng.random() < 0.5
    left = rng.randint(rooms, rooms + 6) if fits else rng.randint(0, rooms - 1)
    code, rate = rng.choice(bentuk.currencies()), _rate(rng)
    total = rate * rooms * stay
    return Case({"all_rooms": left + closed + booked, "booked": booked, "closed": closed, "rooms": rooms, "nights": stay, "rate": bentuk.cash(rate),
                 "currency": code, "start": start.isoformat()},
                {"available": fits, "rooms_left": left, "total": (total, code), "check_out": end},
                {"flipped_decision": not fits, "forgot_closed_rooms": left + closed, "miscounted_rooms": left + rng.choice([-1, 1, 2]) if left else 1,
                 "one_night_off": (rate * rooms * (stay + rng.choice([-1, 1])), code), "one_room_only": (rate * stay, code),
                 "total_currency": (total, bentuk.other_currency(rng, code)), "check_out_off": bentuk.near_day(rng, end)}, FORMS,
                {"hotel": _hotel(rng), "all_rooms": left + closed + booked, "booked": booked, "closed": closed, "rooms": _rooms(rooms), "nights": _nights(stay),
                 "rate": f"{bentuk.cash(rate)} {code}", "check_in": bentuk.day(rng, start)})


def rates(rng):
    start, stay, _ = _stay(rng)
    rooms, code = rng.randint(1, 4), rng.choice(bentuk.currencies())
    kinds = rng.sample(SPEC["names"]["room"], 3)
    prices = sorted(rng.sample(range(45, 480), 3))
    prices = [p * 100 for p in prices]
    best = rng.choice([0, 1, 1, 2])  # cheaper room types than this one do not have enough rooms
    free = [rng.randint(0, rooms - 1) if n < best else rng.randint(rooms, rooms + 6) for n in range(3)]
    offers = list(zip(kinds, prices, free, strict=True))
    rng.shuffle(offers)
    price = prices[best]
    other = prices[rng.randrange(best)] if best else prices[1]
    total = price * rooms * stay
    return Case({"offers": [[k, bentuk.cash(p), f] for k, p, f in offers], "rooms": rooms, "nights": stay, "currency": code},
                {"price_per_night": (price, code), "total": (total, code)},
                {"sold_out_rate": (other, code), "wrong_currency": (price, bentuk.other_currency(rng, code)),
                 "one_night_off": (price * rooms * (stay + rng.choice([-1, 1])), code), "one_room_only": (price * stay, code),
                 "total_currency": (total, bentuk.other_currency(rng, code))}, FORMS,
                {"hotel": _hotel(rng), "rooms": _rooms(rooms), "nights": _nights(stay), "check_in": bentuk.day(rng, start), "currency": code,
                 "offers": "; ".join(f"{k} {bentuk.cash(p)} {code}, {f} free" for k, p, f in offers)})


def closure(rng):
    start, stay, end = _stay(rng, 12)
    fits = rng.random() < 0.5
    length = rng.randint(3, 25)
    if not fits:
        first = start + dt.timedelta(rng.randint(-length + 1, stay - 1))
    elif rng.random() < 0.5:
        first = end + dt.timedelta(rng.randint(0, 4))  # may close on the day of check-out
    else:
        first = start - dt.timedelta(length + rng.randint(0, 4))
    last = first + dt.timedelta(length - 1)
    return Case({"start": start.isoformat(), "nights": stay, "closed_from": first.isoformat(), "closed_to": last.isoformat()},
                {"available": fits, "check_out": end}, {"flipped_decision": not fits, "check_out_off": bentuk.near_day(rng, end)}, FORMS,
                {"hotel": _hotel(rng), "check_in": bentuk.day(rng, start), "nights": _nights(stay), "closed_from": bentuk.day(rng, first), "closed_to": bentuk.day(rng, last)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"nights": nights, "stock": stock, "rates": rates, "closure": closure})
