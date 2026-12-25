"""Bot checks on made-up accounts: several detectors, copied posts, a list of rules, hours of rest, posts at a fixed pace, and the age of an account."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"verdict": "yes_no", "bot_score": "number", "signals": "number", "repeats": "number", "share": "unit", "rest": "unit", "age": "unit"}
ERRORS = {"flipped_verdict": "verdict", "highest_score": "bot_score", "skipped_detector": "bot_score", "miscounted_signals": "signals", "counted_clear": "signals",
          "miscounted_repeats": "repeats", "counted_posts": "repeats", "own_share": "share", "share_slip": "share", "hour_slip": "rest", "counted_silent": "rest",
          "day_slip": "age", "month_slip": "age"}
FORMS = {"bot_score": lambda rng, v: rng.choice([f"{v / 100:.2f}", f"{v / 100:g}"]), "signals": lambda rng, v: str(v), "repeats": lambda rng, v: str(v),
         "share": lambda rng, v: bentuk.percent(rng, v * 10), "rest": lambda rng, v: bentuk.duration(rng, v * 60),
         "age": lambda rng, v: rng.choice([bentuk.plural(v, "day"), f"{v * 24:,} hours"])}


def _account(rng):
    return f"@{rng.choice(SPEC['names']['handle'])}{rng.randint(1000, 9999)}"


def _shift(rng, number, *steps):
    return max(0, number + rng.choice([sign * step for step in steps for sign in (-1, 1)]))


def panel(rng):
    number = rng.randint(3, 5)
    while True:
        scores = [rng.randint(3, 98) for _ in range(number)]
        if sum(scores) % number == 0 and len(set(scores)) > 1:
            break
    mean, bad = sum(scores) // number, rng.random() < 0.5
    limit = max(1, mean - rng.randint(0, 12)) if bad else min(99, mean + rng.randint(1, 12))
    return Case({"scores": [f"{s / 100:.2f}" for s in scores], "limit": f"{limit / 100:.2f}"}, {"verdict": bad, "bot_score": mean},
                {"flipped_verdict": not bad, "highest_score": max(scores), "skipped_detector": (sum(scores) - rng.choice(scores)) // number}, FORMS,
                {"account": _account(rng), "scores": ", ".join(f"{s / 100:.2f}" for s in scores), "limit": f"{limit / 100:.2f}"})


def copies(rng):
    posts, share, bad = rng.choice([20, 25, 50, 100, 200, 300, 400]), 0, rng.random() < 0.5
    share = rng.choice([s for s in range(5, 96) if posts * s % 100 == 0])
    limit = share - rng.randint(1, min(15, share - 1)) if bad else min(99, share + rng.randint(0, 15))
    return Case({"posts": posts, "copied": posts * share // 100, "limit": limit}, {"verdict": bad, "share": share},
                {"flipped_verdict": not bad, "own_share": 100 - share, "share_slip": min(100, _shift(rng, share, 2, 3, 5, 10))}, FORMS,
                {"account": _account(rng), "posts": posts, "copied": posts * share // 100, "limit": f"{limit}%"})


def rules(rng):
    fired, bad = rng.randint(1, 3), rng.random() < 0.5
    needed = rng.randint(1, fired) if bad else rng.randint(fired + 1, 4)
    hits = rng.sample([True] * fired + [False] * (4 - fired), 4)
    young, busy, alone, linked = rng.randint(20, 90), rng.randint(20, 80), rng.randint(10, 60), rng.randint(40, 80)
    age = young - rng.randint(1, 15) if hits[0] else young + rng.randint(0, 200)
    pace = busy + rng.randint(1, 60) if hits[1] else busy - rng.randint(0, 19)
    followers = alone - rng.randint(1, 9) if hits[2] else alone + rng.randint(0, 300)
    links = linked + rng.randint(1, 20) if hits[3] else linked - rng.randint(0, 30)
    return Case({"age": age, "young": young, "pace": pace, "busy": busy, "followers": followers, "alone": alone, "links": links, "linked": linked, "needed": needed},
                {"verdict": bad, "signals": fired},
                {"flipped_verdict": not bad, "miscounted_signals": fired + rng.choice([-1, 1]), "counted_clear": 4 - fired}, FORMS,
                {"account": _account(rng), "age": age, "young": young, "pace": pace, "busy": busy, "followers": followers, "alone": alone, "links": links, "linked": linked,
                 "needed": needed})


def sleep(rng):
    rest, start, bad = rng.randint(2, 11), rng.randrange(24), rng.random() < 0.5
    limit = rest + rng.randint(1, 4) if bad else rest - rng.randint(0, min(4, rest - 1))
    at, active = rest + 1, [0]
    while at < 24:
        active.append(at)
        at += 1 + rng.randint(0, min(rest - 1, 3))
    hours = sorted((start + h) % 24 for h in active)
    return Case({"hours": hours, "limit": limit}, {"verdict": bad, "rest": rest},
                {"flipped_verdict": not bad, "hour_slip": max(1, rest + rng.choice([-2, -1, 1, 2])), "counted_silent": 24 - len(hours)}, FORMS,
                {"account": _account(rng), "hours": ", ".join(map(str, hours)), "limit": bentuk.plural(limit, "hour")})


def rhythm(rng):
    gap, same, other = rng.randint(4, 30), rng.randint(1, 5), rng.randint(1, 3)
    gaps = [gap] * same + [gap + rng.choice([-3, -2, -1, 1, 2, 3, 7, 12]) for _ in range(other)]
    rng.shuffle(gaps)
    times = [0]
    for step in gaps:
        times.append(times[-1] + step)
    bad = rng.random() < 0.5
    needed = rng.randint(1, same) if bad else same + rng.randint(1, 2)
    return Case({"times": times, "gap": gap, "needed": needed}, {"verdict": bad, "repeats": same},
                {"flipped_verdict": not bad, "miscounted_repeats": same + rng.choice([-1, 1]), "counted_posts": len(times)}, FORMS,
                {"account": _account(rng), "times": ", ".join(map(str, times)), "gap": f"{gap} minutes", "needed": needed})


def age(rng):
    seen, days, bad = bentuk.random_day(rng), rng.randint(3, 180), rng.random() < 0.5
    limit = days + rng.randint(1, 20) if bad else days - rng.randint(0, min(20, days - 1))
    return Case({"created": (seen - dt.timedelta(days)).isoformat(), "seen": seen.isoformat(), "limit": limit}, {"verdict": bad, "age": days},
                {"flipped_verdict": not bad, "day_slip": max(1, _shift(rng, days, 1, 2)), "month_slip": days + (30 if days <= 30 else rng.choice([-30, 30]))}, FORMS,
                {"account": _account(rng), "created": bentuk.day(rng, seen - dt.timedelta(days)), "seen": bentuk.day(rng, seen), "limit": bentuk.plural(limit, "day")})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"panel": panel, "copies": copies, "rules": rules, "sleep": sleep, "rhythm": rhythm, "age": age})
