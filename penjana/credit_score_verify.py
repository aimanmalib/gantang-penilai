"""Credit score checks: the middle of three scores, a score after changes, card utilisation, and how long a report stays valid."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"confirmed": "yes_no", "score": "number", "points": "number", "utilisation": "unit", "valid_until": "date"}
ERRORS = {"flipped_decision": "confirmed", "other_bureau": "score", "skipped_change": "score", "sign_slip": "score", "swapped_digits": "score",
          "wrong_gap": "points", "one_card_only": "utilisation", "point_slip": "utilisation", "rounding_slip": "utilisation",
          "day_off": "valid_until", "month_off": "valid_until"}
FORMS = {"score": lambda rng, v: str(v), "points": lambda rng, v: str(v), "utilisation": bentuk.percent, "valid_until": bentuk.day}


def _person(rng):
    return f"{rng.choice(SPEC['names']['first'])} {rng.choice(SPEC['names']['last'])}"


def _swap(rng, score):
    a, b, c = str(score)
    return int(rng.choice([a + c + b, b + a + c]))


def _gap(rng, points):
    return max(0, points + rng.choice([-10, -2, -1, 1, 2, 10]))


def middle(rng):
    score = rng.randint(520, 800)
    low, high = score - rng.randint(3, 60), score + rng.randint(3, 48)
    minimum = score - rng.choice([0, rng.randint(1, 45)]) if rng.random() < 0.5 else score + rng.randint(1, 45)
    scores = [low, score, high]
    rng.shuffle(scores)
    passed = score >= minimum
    return Case({"scores": scores, "minimum": minimum}, {"confirmed": passed, "score": score, "points": abs(score - minimum)},
                {"flipped_decision": not passed, "other_bureau": rng.choice([low, high]), "swapped_digits": _swap(rng, score),
                 "wrong_gap": _gap(rng, abs(score - minimum))}, FORMS,
                {"person": _person(rng), "a": scores[0], "b": scores[1], "c": scores[2], "minimum": minimum})


def changes(rng):
    start = rng.randint(540, 760)
    steps = [rng.choice([-1, 1]) * rng.randint(3, 48) for _ in range(rng.randint(2, 4))]
    score = start + sum(steps)
    slip = rng.randrange(len(steps))
    skipped, turned = score - steps[slip], score - 2 * steps[slip]
    same = rng.random() < 0.5
    claimed = score if same else rng.choice([skipped, turned, score + rng.choice([-10, 10])])
    return Case({"start": start, "up": [s for s in steps if s > 0], "down": [-s for s in steps if s < 0], "claimed": claimed},
                {"confirmed": same, "score": score, "points": abs(claimed - score)},
                {"flipped_decision": not same, "skipped_change": skipped, "sign_slip": turned, "swapped_digits": _swap(rng, score),
                 "wrong_gap": _gap(rng, abs(claimed - score))}, FORMS,
                {"person": _person(rng), "start": start, "claimed": claimed, "steps": ", ".join(f"{s:+d}" for s in steps)})


def cards(rng):
    code = rng.choice(bentuk.currencies())
    limits = [rng.randint(4, 90) * 250 for _ in range(rng.randint(2, 3))]
    balances = [rng.randint(5, limit * 7 // 10) for limit in limits]
    share = bentuk.tenths_of(sum(balances), sum(limits))
    ceiling = rng.choice([p for p in SPEC["names"]["ceiling"] if p * 10 != share])
    if rng.random() < 0.7:  # near the ceiling, where the check is worth something
        ceiling = max(1, share // 10 + rng.choice([-2, -1, 0, 1, 2, 3]))
        ceiling += ceiling * 10 == share
    under = share < ceiling * 10
    one = rng.randrange(len(limits))
    return Case({"balances": balances, "limits": limits, "ceiling": ceiling}, {"confirmed": under, "utilisation": share},
                {"flipped_decision": not under, "one_card_only": bentuk.tenths_of(balances[one], limits[one]), "point_slip": share * 10,
                 "rounding_slip": share + rng.choice([-10, 10, -20, 20]) if share > 20 else share + 10}, FORMS,
                {"person": _person(rng), "ceiling": ceiling,
                 "cards": "; ".join(f"{b} of {limit} {code}" for b, limit in zip(balances, limits, strict=True))})


def validity(rng):
    issued, days = bentuk.random_day(rng), rng.choice([30, 45, 60, 90, 100, 120, 180])
    last = issued + dt.timedelta(days)
    valid = rng.random() < 0.5
    used = last - dt.timedelta(rng.randint(0, min(days, 20) - 1)) if valid else last + dt.timedelta(rng.randint(1, 20))
    month = (last.replace(day=1) + dt.timedelta(32)).replace(day=min(last.day, 28))
    return Case({"issued": issued.isoformat(), "days": days, "used": used.isoformat()}, {"confirmed": valid, "valid_until": last},
                {"flipped_decision": not valid, "day_off": bentuk.near_day(rng, last), "month_off": month}, FORMS,
                {"person": _person(rng), "issued": bentuk.day(rng, issued), "days": days, "used": bentuk.day(rng, used), "listed": rng.randint(520, 830)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"middle": middle, "changes": changes, "cards": cards, "validity": validity})
