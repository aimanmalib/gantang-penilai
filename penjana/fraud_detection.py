"""Fraud checks: a risk score from weighted signals, payments in a short span, an unusual amount, impossible travel, and a chargeback rate."""
from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"verdict": "yes_no", "risk_score": "number", "signals": "number", "payments": "number", "average": "unit", "speed": "number", "rate": "unit"}
ERRORS = {"flipped_decision": "verdict", "skipped_signal": "risk_score", "extra_signal": "risk_score", "miscounted_signals": "signals",
          "miscounted_payments": "payments", "counted_all": "payments", "skipped_payment": "average", "included_new": "average", "wrong_currency": "average",
          "hour_off": "speed", "ignored_minutes": "speed", "rate_slip": "rate", "rounding_slip": "rate"}
FORMS = {"risk_score": lambda rng, v: rng.choice([f"{v / 100:.2f}", f"{v / 100:g}"]), "signals": bentuk.count, "payments": bentuk.count, "average": bentuk.money,
         "speed": bentuk.count, "rate": bentuk.percent}


def _ref(rng, sort):
    return f"{sort}-{rng.randint(1000, 9999)}"


def _miss(rng, number):
    return max(0, number + rng.choice([-1, 1])) if number else 1


def score(rng):
    names = rng.sample(SPEC["names"]["signal"], rng.randint(4, 6))
    weights = [rng.randint(1, 100 // len(names)) for _ in names]
    fired = sorted(rng.sample(range(len(names)), rng.randint(2, len(names) - 1)))
    total, bad = sum(weights[n] for n in fired), rng.random() < 0.5
    threshold = max(1, total - rng.randint(0, 12)) if bad else total + rng.randint(1, 12)
    silent = [w for n, w in enumerate(weights) if n not in fired]
    return Case({"weights": [[n, f"{w / 100:.2f}"] for n, w in zip(names, weights, strict=True)], "seen": [names[n] for n in fired], "threshold": f"{threshold / 100:.2f}"},
                {"verdict": bad, "risk_score": total, "signals": len(fired)},
                {"flipped_decision": not bad, "skipped_signal": total - weights[rng.choice(fired)], "extra_signal": total + rng.choice(silent),
                 "miscounted_signals": _miss(rng, len(fired))}, FORMS,
                {"ref": _ref(rng, "payment"), "threshold": f"{threshold / 100:.2f}", "seen": ", ".join(names[n] for n in fired),
                 "weights": ", ".join(f"{n} {w / 100:.2f}" for n, w in zip(names, weights, strict=True))})


def burst(rng):
    span, close = rng.randint(5, 20), rng.randint(3, 6)
    start = rng.choice([0, rng.randint(span + 1, 90)])
    inside = sorted(rng.sample(range(1, span), min(close - 1, span - 1)))
    minutes = {start, *(start + n for n in inside), *(start + span + 1 + n for n in rng.sample(range(60, 200), rng.randint(1, 3))), 0}
    minutes = sorted(minutes)
    most = max(sum(first <= m < first + span for m in minutes) for first in minutes)
    if any(b - a == span for a in minutes for b in minutes):  # "within ten minutes" must not depend on the last minute
        return burst(rng)
    bad = rng.random() < 0.5
    limit = most - rng.randint(1, min(2, most - 1)) if bad else most + rng.randint(0, 2)
    return Case({"minutes": minutes, "span": span, "limit": limit}, {"verdict": bad, "payments": most},
                {"flipped_decision": not bad, "miscounted_payments": _miss(rng, most), "counted_all": len(minutes)}, FORMS,
                {"ref": _ref(rng, "card"), "minutes": ", ".join(map(str, minutes)), "span": span, "limit": limit})


def amount(rng):
    code, usual, count = rng.choice(bentuk.currencies()), rng.randint(20, 400), rng.choice([4, 5])
    past = [max(5, usual + rng.randint(-usual // 3, usual // 3)) for _ in range(count)]
    mean, factor, bad = sum(past) * 100 // count, rng.randint(2, 6), rng.random() < 0.5
    edge = factor * mean // 100
    new = edge + rng.randint(1, max(2, edge // 2)) if bad else edge - rng.randint(0, edge // 3)
    rest = sum(past) - rng.choice(past)
    return Case({"past": past, "new": new, "factor": factor, "currency": code}, {"verdict": bad, "average": (mean, code)},
                {"flipped_decision": not bad, "skipped_payment": (rest * 100 // (count - 1), code), "included_new": ((sum(past) + new) * 100 // (count + 1), code),
                 "wrong_currency": (mean, bentuk.other_currency(rng, code))}, FORMS,
                {"ref": _ref(rng, "account"), "past": ", ".join(map(str, past)), "new": f"{new} {code}", "factor": factor, "currency": code})


def travel(rng):
    halves, limit, bad = rng.randint(1, 16), rng.randint(10, 20) * 50, rng.random() < 0.5
    speed = 2 * ((limit + rng.randint(2, 900)) // 2 if bad else (limit - rng.randint(0, limit * 2 // 3)) // 2)
    distance = speed * halves // 2
    wrong = {"flipped_decision": not bad, "hour_off": round(distance / (halves / 2 + 1))}
    if halves > 1 and halves % 2:
        wrong["ignored_minutes"] = round(distance / (halves // 2))
    first, second = rng.sample(SPEC["names"]["city"], 2)
    return Case({"distance": distance, "minutes": halves * 30, "limit": limit}, {"verdict": bad, "speed": speed}, wrong, FORMS,
                {"ref": _ref(rng, "card"), "first": first, "second": second, "distance": f"{distance} km", "minutes": f"{halves * 30} minutes", "limit": f"{limit} km/h"})


def chargebacks(rng):
    orders = rng.randint(200, 6000)
    disputed = rng.randint(max(2, orders // 200), orders // 12)
    share, bad = bentuk.tenths_of(disputed, orders), rng.random() < 0.5
    limit = max(1, share - rng.randint(1, 9)) if bad else share + rng.randint(1, 9)
    bad = share > limit
    return Case({"orders": orders, "disputed": disputed, "limit": bentuk.cash(limit * 10)}, {"verdict": bad, "rate": share},
                {"flipped_decision": not bad, "rate_slip": bentuk.tenths_of(disputed, orders + disputed * rng.choice([5, 10])),
                 "rounding_slip": max(0, share + rng.choice([-10, -3, 3, 10]))}, FORMS,
                {"ref": _ref(rng, "shop"), "orders": orders, "disputed": disputed, "limit": f"{limit / 10:g}%"})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"score": score, "burst": burst, "amount": amount, "travel": travel, "chargebacks": chargebacks})
