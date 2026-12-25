"""Tasks in several steps, as an agent gets them: a trip budget, a log of tool calls, a stock forecast, a conversion, a meeting slot, and the best offer."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"status": "yes_no", "goal_met": "yes_no", "amount": "unit", "count": "number", "due": "date", "overlap": "unit"}
ERRORS = {"flipped_status": "status", "flipped_decision": "goal_met", "one_person_only": "amount", "one_night_off": "amount", "forgot_fee": "amount",
          "added_fee": "amount", "ignored_rating": "amount", "wrong_currency": "amount", "miscount": "count", "counted_good": "count", "counted_all": "count",
          "day_off": "due", "week_off": "due", "hour_slip": "overlap", "minute_slip": "overlap", "one_calendar_only": "overlap"}
FORMS = {"amount": bentuk.money, "count": bentuk.count, "due": bentuk.day, "overlap": bentuk.duration}


def _ref(rng):
    return f"job-{rng.randint(1000, 9999)}"


def _priced(rng, code, values):
    """Errors in an amount, with the currency put next to each."""
    return {name: (value, code) for name, value in values.items()}


def trip(rng):
    code, people, nights = rng.choice(bentuk.currencies()), rng.randint(2, 6), rng.randint(2, 9)
    fare, rate = rng.randint(20, 600), rng.randint(40, 320)
    total, good = people * fare + nights * rate, rng.random() < 0.5
    budget = total + rng.randint(0, 200) if good else total - rng.randint(1, min(200, total // 3))
    return Case({"people": people, "fare": fare, "nights": nights, "rate": rate, "budget": budget, "currency": code},
                {"goal_met": good, "amount": (total * 100, code)},
                {"flipped_decision": not good, "wrong_currency": (total * 100, bentuk.other_currency(rng, code))}
                | _priced(rng, code, {"one_person_only": (fare + nights * rate) * 100, "one_night_off": (total + rng.choice([-1, 1]) * rate) * 100}), FORMS,
                {"ref": _ref(rng), "people": people, "fare": f"{fare} {code}", "nights": nights, "rate": f"{rate} {code}", "budget": f"{budget} {code}",
                 "city": rng.choice(SPEC["names"]["city"])})


def calls(rng):
    tools = rng.sample(SPEC["names"]["tool"], rng.randint(3, 4))
    good, log = rng.random() < 0.5, []
    stuck = None if good else rng.choice(tools)
    for tool in tools:
        tries = rng.choice([1, 1, 2]) if tool == stuck else rng.choice([0, 0, 1, 2])
        log += [[tool, "failed"]] * tries + ([] if tool == stuck else [[tool, "ok"]])
    bad = sum(result == "failed" for _, result in log)
    return Case({"tools": tools, "log": log}, {"status": good, "count": bad},
                {"flipped_status": not good, "miscount": bad + rng.choice([-1, 1] if bad else [1]), "counted_good": len(log) - bad}, FORMS,
                {"ref": _ref(rng), "tools": ", ".join(tools), "log": ", ".join(f"{t} {r}" for t, r in log)})


def stock(rng):
    start, daily, days = bentuk.random_day(rng), rng.randint(3, 60), rng.randint(3, 40)
    end, good = start + dt.timedelta(days), rng.random() < 0.5
    arrives = end - dt.timedelta(rng.randint(0, min(6, days - 1))) if good else end + dt.timedelta(rng.randint(1, 6))
    return Case({"start": start.isoformat(), "stock": daily * days, "daily": daily, "arrives": arrives.isoformat()}, {"goal_met": good, "due": end},
                {"flipped_decision": not good, "day_off": bentuk.near_day(rng, end), "week_off": end + dt.timedelta(rng.choice([-7, 7]))}, FORMS,
                {"ref": _ref(rng), "item": rng.choice(SPEC["names"]["item"]), "start": bentuk.day(rng, start), "stock": daily * days, "daily": daily,
                 "arrives": bentuk.day(rng, arrives)})


def convert(rng):
    code = rng.choice(bentuk.currencies())
    source, amount = bentuk.other_currency(rng, code), rng.randint(50, 3000)
    rate, fee = rng.randint(21, 480), rng.randint(1, 9) * 100
    total, good = amount * rate - fee, rng.random() < 0.5
    needed = total // 100 - rng.randint(0, 40) if good else total // 100 + rng.randint(1, 40)
    needed = max(1, needed)
    good = total >= needed * 100
    return Case({"sum": amount, "exchange": f"{rate / 100:.2f}", "fee": fee // 100, "needed": needed, "currency": code}, {"goal_met": good, "amount": (total, code)},
                {"flipped_decision": not good, "wrong_currency": (total, bentuk.other_currency(rng, code))}
                | _priced(rng, code, {"forgot_fee": total + fee, "added_fee": total + 2 * fee}), FORMS,
                {"ref": _ref(rng), "sum": f"{amount} {source}", "exchange": f"{rate / 100:.2f}", "fee": f"{fee // 100} {code}", "needed": f"{needed} {code}",
                 "source": source, "target": code})


def _clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def meeting(rng):
    begin, shared = rng.randint(32, 60) * 15, rng.randint(1, 10) * 15
    end = begin + shared
    before, after = [0, rng.randint(1, 8) * 15], [0, rng.randint(1, 8) * 15]
    rng.shuffle(before)
    rng.shuffle(after)
    one, two = [begin - before[0], end + after[0]], [begin - before[1], end + after[1]]
    good = rng.random() < 0.5
    length = max(5, shared - rng.randint(0, 6) * 5) if good else shared + rng.randint(1, 6) * 5
    return Case({"one": [_clock(m) for m in one], "two": [_clock(m) for m in two], "length": length}, {"goal_met": good, "overlap": shared},
                {"flipped_decision": not good, "one_calendar_only": one[1] - one[0], "hour_slip": shared + (60 if shared <= 60 else rng.choice([-60, 60])),
                 "minute_slip": shared + (10 if shared < 30 else rng.choice([-10, 10]))}, FORMS,
                {"ref": _ref(rng), "one": " to ".join(map(_clock, one)), "two": " to ".join(map(_clock, two)), "length": f"{length} minutes"})


def offers(rng):
    code, names = rng.choice(bentuk.currencies()), rng.sample(SPEC["names"]["shop"], rng.randint(3, 5))
    prices, minimum = rng.sample(range(20, 480), len(names)), rng.randint(35, 46)
    fit = rng.randint(1, len(names))
    ratings = [rng.randint(minimum, 50) if n < fit else rng.randint(25, minimum - 1) for n in range(len(names))]
    price = min(prices[:fit])
    good = rng.random() < 0.5
    budget = price + rng.randint(0, 40) if good else price - rng.randint(1, min(40, price - 1))
    lines = list(zip(names, prices, ratings, strict=True))
    rng.shuffle(lines)
    return Case({"offers": [[n, p, f"{r / 10:.1f}"] for n, p, r in lines], "minimum": f"{minimum / 10:.1f}", "budget": budget, "currency": code},
                {"goal_met": good, "amount": (price * 100, code), "count": fit},
                {"flipped_decision": not good, "miscount": fit + rng.choice([-1, 1] if fit > 1 else [1]), "counted_all": len(names),
                 "wrong_currency": (price * 100, bentuk.other_currency(rng, code)),
                 "ignored_rating": (rng.choice([p for p in prices if p != price]) * 100, code)}, FORMS,
                {"ref": _ref(rng), "item": rng.choice(SPEC["names"]["item"]), "minimum": f"{minimum / 10:.1f}", "budget": f"{budget} {code}",
                 "offers": "; ".join(f"{n} {p} {code}, rated {r / 10:.1f}" for n, p, r in lines)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"trip": trip, "calls": calls, "stock": stock, "convert": convert, "meeting": meeting, "offers": offers})
