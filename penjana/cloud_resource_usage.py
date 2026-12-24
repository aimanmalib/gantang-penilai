"""Cloud usage: storage against a quota, a compute bill after free hours, average load, the day a volume fills up, and memory requests."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"within_limit": "yes_no", "usage": "unit", "usage_percent": "unit", "cost": "unit", "peak": "unit", "full_on": "date"}
ERRORS = {"flipped_decision": "within_limit", "skipped_part": "usage", "unit_slip": "usage", "share_of_one_part": "usage_percent", "rounding_slip": "usage_percent",
          "peak_for_average": "usage_percent", "skipped_reading": "usage_percent", "forgot_free_hours": "cost", "one_instance_off": "cost", "wrong_currency": "cost",
          "lower_reading": "peak", "day_off": "full_on", "week_off": "full_on"}
FORMS = {"usage": bentuk.storage, "usage_percent": bentuk.percent, "cost": bentuk.money, "peak": bentuk.percent, "full_on": bentuk.day}


def _project(rng):
    return f"{rng.choice(SPEC['names']['first'])}-{rng.choice(SPEC['names']['last'])}-{rng.randint(1, 60)}"


def quota(rng):
    parts = [rng.randint(20, 1900) for _ in range(rng.randint(2, 4))]
    used = sum(parts)
    fits = rng.random() < 0.5
    limit = used + rng.randint(1, max(2, used // 3)) if fits else max(1, used - rng.randint(1, max(2, used // 4)))
    limit = limit if limit % 10 else limit + (1 if fits else -1)
    share, one = bentuk.tenths_of(used, limit), rng.choice(parts)
    kinds = rng.sample(SPEC["names"]["store"], len(parts))
    return Case({"parts": parts, "quota": limit}, {"within_limit": fits, "usage": used, "usage_percent": share},
                {"flipped_decision": not fits, "skipped_part": used - one, "unit_slip": used * 1000, "share_of_one_part": bentuk.tenths_of(max(parts), limit),
                 "rounding_slip": share + rng.choice([-10, 10, -30, 30])}, FORMS,
                {"project": _project(rng), "quota": f"{limit} GB", "parts": ", ".join(f"{k} {p} GB" for k, p in zip(kinds, parts, strict=True))})


def bill(rng):
    machines, hours = rng.randint(2, 24), rng.randint(20, 720)
    free = rng.randint(1, machines * hours // 3)
    cents, code = rng.randint(3, 480), rng.choice(bentuk.currencies())
    cost = (machines * hours - free) * cents
    fits = rng.random() < 0.5
    budget = (cost * rng.randint(101, 130) // 100 if fits else cost * rng.randint(75, 99) // 100) // 100 + (1 if fits else 0)
    return Case({"machines": machines, "hours": hours, "free": free, "price": bentuk.cash(cents), "budget": budget, "currency": code},
                {"within_limit": fits, "cost": (cost, code)},
                {"flipped_decision": not fits, "forgot_free_hours": (cost + free * cents, code),
                 "one_instance_off": (cost + rng.choice([-1, 1] if machines * hours - free > hours else [1]) * hours * cents, code),
                 "wrong_currency": (cost, bentuk.other_currency(rng, code))}, FORMS,
                {"project": _project(rng), "machines": machines, "hours": hours, "free": free, "price": f"{bentuk.cash(cents)} {code}", "budget": f"{budget} {code}"})


def load(rng):
    middle = rng.randint(20, 80)
    readings = [min(99, max(2, middle + rng.randint(-18, 18))) for _ in range(5)]
    average = sum(readings) * 2  # tenths of a percent of five readings
    limit = max(1, average // 10 + rng.choice([-6, -3, -1, 0, 1, 2, 4, 7]))
    fits = average <= limit * 10
    order = sorted(readings)
    rest = [r for r in readings if r != order[0]]
    return Case({"readings": readings, "limit": limit}, {"within_limit": fits, "usage_percent": average, "peak": order[-1] * 10},
                {"flipped_decision": not fits, "peak_for_average": order[-1] * 10, "skipped_reading": bentuk.tenths_of(sum(order[1:]), 400),
                 "lower_reading": rng.choice(rest) * 10 if rest else order[-1] * 10}, FORMS,
                {"project": _project(rng), "readings": ", ".join(f"{r}%" for r in readings), "limit": f"{limit}%"})


def growth(rng):
    start, daily = bentuk.random_day(rng), rng.randint(2, 60)
    used, days = rng.randint(100, 2500), rng.randint(3, 60)
    size = used + daily * days - rng.randrange(daily)
    full = start + dt.timedelta(days)
    fits = rng.random() < 0.5
    asked = full - dt.timedelta(rng.randint(1, min(days, 9))) if fits else full + dt.timedelta(rng.randint(0, 9))
    return Case({"start": start.isoformat(), "used": used, "daily": daily, "size": size, "asked": asked.isoformat()},
                {"within_limit": fits, "full_on": full},
                {"flipped_decision": not fits, "day_off": bentuk.near_day(rng, full), "week_off": full + dt.timedelta(rng.choice([-7, 7]))}, FORMS,
                {"project": _project(rng), "start": bentuk.day(rng, start), "used": f"{used} GB", "daily": f"{daily} GB", "size": f"{size} GB",
                 "asked": bentuk.day(rng, asked)})


def pods(rng):
    counts = [rng.randint(2, 30) for _ in range(2)]
    each = [rng.choice([128, 256, 512, 768, 1024, 1536, 2048]) for _ in range(2)]
    used = sum(n * m for n, m in zip(counts, each, strict=True))
    fits = rng.random() < 0.5
    node = max(1, -(-used // 1024) + rng.randint(0, 6) if fits else (used - 1) // 1024 - rng.randint(0, 3))
    fits = used <= node * 1024
    names = rng.sample(SPEC["names"]["service"], 2)
    return Case({"counts": counts, "each_mib": each, "node_gib": node}, {"within_limit": fits, "usage": used},
                {"flipped_decision": not fits, "skipped_part": counts[0] * each[0], "unit_slip": used * 1024}, FORMS | {"usage": bentuk.memory},
                {"project": _project(rng), "node": f"{node} GiB",
                 "pods": " and ".join(f"{n} pods of {s} at {m} MiB each" for n, s, m in zip(counts, names, each, strict=True))})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"quota": quota, "bill": bill, "load": load, "growth": growth, "pods": pods})
