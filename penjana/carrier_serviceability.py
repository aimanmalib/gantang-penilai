"""Does a carrier serve a place: code ranges, prefixes with exceptions, parcel size, service days, road distance, and a table of carriers and towns."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"serviceable": "yes_no", "services": "number", "areas": "number", "girth": "unit", "next_day": "date", "distance": "unit"}
ERRORS = {"flipped_decision": "serviceable", "miscounted_services": "services", "overlooked": "services", "miscounted_areas": "areas", "ignored_exception": "areas",
          "counted_once": "girth", "forgot_length": "girth", "day_off": "next_day", "week_off": "next_day", "skipped_leg": "distance", "leg_twice": "distance"}
FORMS = {"services": lambda rng, v: str(v), "areas": lambda rng, v: str(v), "girth": lambda rng, v: rng.choice([f"{v} cm", f"{v} centimetres"]), "next_day": bentuk.day,
         "distance": lambda rng, v: rng.choice([f"{v} km", f"{v} kilometres"])}
WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _miss(rng, number):
    return number + rng.choice([-1, 1]) if number else 1


def _asked(rng):
    """The request and the carrier every question names."""
    return {"ref": f"case-{rng.randint(1000, 9999)}", "carrier": rng.choice(SPEC["names"]["carrier"])}


def ranges(rng):
    served = rng.random() < 0.5
    while True:
        names = rng.sample(SPEC["names"]["service"], rng.randint(3, 4))
        lines = [(name, low * 1000, (low + rng.randint(4, 30)) * 1000 + 999) for name, low in ((n, rng.randint(10, 65)) for n in names)]
        code = rng.randint(10_000, 98_999)
        number = sum(low <= code <= high for _, low, high in lines)
        if served == (number > 0):
            break
    return Case({"ranges": [list(line) for line in lines], "code": code}, {"serviceable": served, "services": number},
                {"flipped_decision": not served, "miscounted_services": _miss(rng, number), "overlooked": 0}, FORMS,
                _asked(rng) | {"code": code, "ranges": ", ".join(f"{name} {low} to {high}" for name, low, high in lines)})


def prefixes(rng):
    heads = rng.sample(range(10, 99), 5)
    served, outside = heads[:3], heads[3:]
    excluded = [rng.choice(served) * 1000 + rng.randint(100, 999) for _ in range(3)]
    good, number = rng.random() < 0.5, rng.randint(3, 5)
    bad = 0 if good else rng.randint(1, 2)
    codes = [rng.choice([rng.choice(outside) * 1000 + rng.randint(100, 999), excluded[n]]) for n in range(bad)]
    while len(codes) < number:
        code = rng.choice(served) * 1000 + rng.randint(100, 999)
        if code not in excluded and code not in codes:
            codes.append(code)
    rng.shuffle(codes)
    by_head = sum(code // 1000 in served for code in codes)
    return Case({"heads": [str(h) for h in served], "excluded": excluded, "codes": codes}, {"serviceable": good, "areas": number - bad},
                {"flipped_decision": not good, "miscounted_areas": number - bad + rng.choice([-1, 1]), "ignored_exception": by_head}, FORMS,
                _asked(rng) | {"heads": ", ".join(map(str, served)), "excluded": ", ".join(map(str, excluded)), "codes": ", ".join(map(str, codes))})


def size(rng):
    length, width, height = rng.randint(40, 170), rng.randint(10, 60), rng.randint(10, 60)
    total, good = length + 2 * (width + height), rng.random() < 0.5
    limit = total + rng.randint(0, 40) if good else total - rng.randint(1, 40)
    return Case({"length": length, "width": width, "height": height, "limit": limit}, {"serviceable": good, "girth": total},
                {"flipped_decision": not good, "counted_once": length + width + height, "forgot_length": 2 * (width + height)}, FORMS,
                _asked(rng) | {"town": rng.choice(SPEC["names"]["town"]), "length": f"{length} cm", "width": f"{width} cm", "height": f"{height} cm",
                 "limit": f"{limit} cm"})


def days(rng):
    date, good = bentuk.random_day(rng), rng.random() < 0.5
    others = [n for n in range(7) if n != date.weekday()]
    served = sorted(rng.sample(others, rng.randint(1, 2)) + ([date.weekday()] if good else []))
    ahead = min((n - date.weekday()) % 7 for n in served)
    first = date + dt.timedelta(ahead)
    return Case({"days": [WEEK[n] for n in served], "date": date.isoformat()}, {"serviceable": good, "next_day": first},
                {"flipped_decision": not good, "day_off": bentuk.near_day(rng, first), "week_off": first + dt.timedelta(7)}, FORMS,
                _asked(rng) | {"town": rng.choice(SPEC["names"]["town"]), "days": " and ".join(WEEK[n] for n in served) if len(served) < 3
                 else bentuk.listed(WEEK[n] for n in served), "date": bentuk.day(rng, date), "weekday": WEEK[date.weekday()]})


def road(rng):
    legs = [rng.randint(4, 70) for _ in range(rng.randint(2, 4))]
    total, good = sum(legs), rng.random() < 0.5
    limit = total + rng.randint(0, 25) if good else total - rng.randint(1, min(25, total // 2))
    leg = rng.choice(legs)
    return Case({"legs": legs, "limit": limit}, {"serviceable": good, "distance": total},
                {"flipped_decision": not good, "skipped_leg": total - leg, "leg_twice": total + leg}, FORMS,
                _asked(rng) | {"town": rng.choice(SPEC["names"]["town"]), "legs": bentuk.listed(f"{leg} km" for leg in legs), "limit": f"{limit} km"})


def network(rng):
    carriers, towns = rng.sample(SPEC["names"]["carrier"], rng.randint(3, 4)), rng.sample(SPEC["names"]["town"], 5)
    town, served = towns[0], rng.random() < 0.5
    number = rng.randint(1, len(carriers)) if served else rng.randint(0, len(carriers) - 1)
    lines = []
    for n, carrier in enumerate(carriers):
        places = rng.sample(towns[1:], rng.randint(1, 3)) + ([town] if n < number else [])
        lines.append([carrier, rng.sample(places, len(places))])
    asked = rng.choice(carriers[:number] if served else carriers[number:])
    rng.shuffle(lines)
    return Case({"network": lines, "carrier": asked, "town": town}, {"serviceable": served, "services": number},
                {"flipped_decision": not served, "miscounted_services": _miss(rng, number), "overlooked": 0}, FORMS,
                _asked(rng) | {"carrier": asked, "town": town, "network": "; ".join(f"{name}: {', '.join(places)}" for name, places in lines)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"ranges": ranges, "prefixes": prefixes, "size": size, "days": days, "road": road, "network": network})
