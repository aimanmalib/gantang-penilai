"""Similarity of meaning: vectors, word lists, statements that differ in details or in who did what, equal amounts of time, and a set of scores."""
import calendar
from decimal import Decimal

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"match": "yes_no", "similarity": "number", "count": "number", "differences": "number", "gap": "unit"}
ERRORS = {"flipped_decision": "match", "score_slip": "similarity", "distance_for_similarity": "similarity", "other_measure": "similarity", "skipped_score": "similarity",
          "miscount": "count", "missed_detail": "differences", "gap_slip": "gap"}
FORMS = {"similarity": lambda rng, v: rng.choice([f"{v / 100:.2f}", f"{v / 100:g}"]), "count": bentuk.count, "differences": bentuk.count, "gap": bentuk.duration}


def _ref(rng):
    return f"pair-{rng.randint(1000, 9999)}"


def _line(rng, value):
    """A threshold near the value but never equal to it."""
    return min(99, value + rng.randint(1, 15)) if rng.random() < 0.5 and value < 99 else max(1, value - rng.randint(1, 15))


def _slip(rng, value):
    return max(0, value + rng.choice([-20, -10, 10, 20])) if value < 80 else value - rng.choice([10, 20])


def _missed(rng, right, most):
    """Another number; often 0, because the right number is often 0 too."""
    return 0 if right and rng.random() < 0.7 else rng.choice([n for n in range(most + 1) if n != right])


def vectors(rng):
    while True:
        a, b = ([rng.randint(0, 9) for _ in range(3)] for _ in range(2))
        dot, sizes = sum(x * y for x, y in zip(a, b, strict=True)), (sum(x * x for x in a), sum(x * x for x in b))
        if not dot or a == b:
            continue
        exact = 100 * Decimal(dot) / Decimal(sizes[0] * sizes[1]).sqrt()
        if 15 <= exact <= 98 and abs(exact % 1 - Decimal("0.5")) > Decimal("0.05"):  # clear of a rounding tie
            break
    value = int(exact.to_integral_value())
    line = _line(rng, value)
    return Case({"a": a, "b": b, "line": f"{line / 100:.2f}"}, {"match": value > line, "similarity": value},
                {"flipped_decision": value < line, "other_measure": 100 * dot // max(sizes), "distance_for_similarity": 100 - value, "score_slip": _slip(rng, value)}, FORMS,
                {"ref": _ref(rng), "a": f"({', '.join(map(str, a))})", "b": f"({', '.join(map(str, b))})", "line": f"{line / 100:.2f}"})


def words(rng):
    pool = rng.sample(SPEC["names"]["word"], rng.randint(6, 11))
    shared = rng.randint(1, len(pool) - 2)
    cut = rng.randint(shared + 1, len(pool) - 1)
    a, b = pool[:cut], pool[:shared] + pool[cut:]
    rng.shuffle(a)
    rng.shuffle(b)
    value = (200 * shared + len(pool)) // (2 * len(pool))
    line = _line(rng, value)
    return Case({"left": a, "right": b, "line": f"{line / 100:.2f}"}, {"match": value > line, "similarity": value, "count": shared},
                {"flipped_decision": value < line, "other_measure": 200 * shared // (len(a) + len(b)), "distance_for_similarity": 100 - value,
                 "score_slip": _slip(rng, value), "miscount": shared + rng.choice([-1, 1] if shared > 1 else [1])}, FORMS,
                {"ref": _ref(rng), "left": ", ".join(a), "right": ", ".join(b), "line": f"{line / 100:.2f}"})


def _two(rng, shape, parts, change):
    """Two statements about the same event in different words; `change` makes the facts of the second from those of the first."""
    first = [part(rng, None) for part in parts]
    second = first if rng.random() < 0.5 else change(rng, first, parts)
    rule = SPEC["shapes"][shape]
    said = [s.format(**dict(zip(rule["details"], v, strict=True))) for s, v in zip(rng.sample(rule["statements"], 2), (first, second), strict=True)]
    differ = sum(a != b for a, b in zip(first, second, strict=True))
    return Case({"first": first, "second": second}, {"match": not differ, "differences": differ},
                {"flipped_decision": bool(differ), "missed_detail": _missed(rng, differ, 3)}, FORMS, {"ref": _ref(rng), "one": said[0], "two": said[1]})


def _other_details(rng, first, parts):
    changed = rng.sample(range(len(first)), rng.choice([1, 1, 2]))
    return [parts[n](rng, v) if n in changed else v for n, v in enumerate(first)]


def _other_deal(rng, first, parts):
    """Half of the time only the two sides change places: the same words say something else."""
    return [first[1], first[0], *first[2:]] if rng.random() < 0.5 else _other_details(rng, first, parts)


def _pick(name):
    return lambda rng, old: rng.choice([v for v in SPEC["names"][name] if v != old])


def _number(rng, old):
    return rng.choice([n for n in range(max(2, (old or 40) - 9), (old or 40) + 20) if n != old])


def _weekday(rng, old):
    return rng.choice([d for d in calendar.day_name if d != old])


def details(rng):
    return _two(rng, "details", [_pick("person"), _number, _pick("item"), _pick("place"), _weekday], _other_details)


def trade(rng):
    return _two(rng, "trade", [_pick("person"), _pick("company"), _number, _pick("item")], _other_deal)


def spans(rng):
    a, same = rng.randint(61, 600), rng.random() < 0.5
    b = a if same else a + rng.choice([-60, -30, -10, -5, 5, 10, 30, 60])
    one = two = bentuk.duration(rng, a)
    while two == one:
        two = bentuk.duration(rng, b)
    said = rng.sample(SPEC["shapes"]["spans"]["statements"], 2)
    gap = abs(a - b)
    return Case({"time_one": one, "time_two": two}, {"match": same, "gap": gap},
                {"flipped_decision": not same, "gap_slip": 0 if gap and rng.random() < 0.7 else rng.choice([g for g in (5, 10, 30, 60) if g != gap])}, FORMS,
                {"ref": _ref(rng), "one": said[0].format(time=one), "two": said[1].format(time=two)})


def scores(rng):
    count = rng.choice([4, 5])
    while True:
        values = [rng.randint(30, 98) for _ in range(count)]
        if sum(values) % count == 0:
            break
    mean = sum(values) // count
    line = _line(rng, mean)
    above = sum(v >= line for v in values)
    return Case({"scores": [f"{v / 100:.2f}" for v in values], "line": f"{line / 100:.2f}"}, {"match": mean > line, "similarity": mean, "count": above},
                {"flipped_decision": mean < line, "skipped_score": (sum(values) - rng.choice(values)) // (count - 1), "score_slip": _slip(rng, mean),
                 "miscount": above + rng.choice([-1, 1] if above > 1 else [1])}, FORMS,
                {"ref": _ref(rng), "scores": ", ".join(f"{v / 100:.2f}" for v in values), "line": f"{line / 100:.2f}"})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"vectors": vectors, "words": words, "details": details, "trade": trade, "spans": spans, "scores": scores})
