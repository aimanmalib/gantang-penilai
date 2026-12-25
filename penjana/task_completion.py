"""Finished tasks: a checklist with optional steps, progress against a target, a chain of steps with a deadline, a returned result, and the time spent."""
import datetime as dt

from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"status": "yes_no", "on_target": "yes_no", "open_steps": "number", "progress": "unit", "finished_on": "date", "result": "number", "time_spent": "unit"}
ERRORS = {"flipped_status": "status", "flipped_decision": "on_target", "counted_optional": "open_steps", "miscounted_steps": "open_steps", "share_left": "progress",
          "rounding_slip": "progress", "skipped_step": "finished_on", "day_off": "finished_on", "other_operation": "result", "result_slip": "result",
          "skipped_time": "time_spent", "hour_slip": "time_spent"}
FORMS = {"open_steps": bentuk.count, "progress": bentuk.percent, "finished_on": bentuk.day, "result": bentuk.count, "time_spent": bentuk.duration}
OPERATIONS = {"add up": sum, "find the largest of": max, "find the smallest of": min, "find the average of": lambda n: sum(n) // len(n)}


def _ref(rng):
    return f"task-{rng.randint(1000, 9999)}"


def checklist(rng):
    steps = rng.sample(SPEC["names"]["step"], rng.randint(4, 7))
    optional = rng.sample(steps, rng.randint(1, 2))
    needed = [s for s in steps if s not in optional]
    finished = rng.random() < 0.5
    still = [] if finished else rng.sample(needed, rng.randint(1, min(3, len(needed) - 1)))
    extra = [s for s in optional if rng.random() < 0.6]  # optional steps nobody did
    done = [s for s in steps if s not in still and s not in extra]
    count = len(still)
    return Case({"steps": steps, "optional": optional, "done": done}, {"status": finished, "open_steps": count},
                {"flipped_status": not finished, "counted_optional": count + len(extra),
                 "miscounted_steps": 0 if count and rng.random() < 0.7 else count + 1}, FORMS,
                {"ref": _ref(rng), "steps": ", ".join(steps), "optional": " and ".join(optional), "done": ", ".join(done)})


def counted(rng):
    total = rng.randint(20, 900)
    done = rng.randint(total // 5, total - 1)
    share = bentuk.tenths_of(done, total)
    good = rng.random() < 0.5
    target = share // 10 - rng.randint(0, 9) if good else share // 10 + rng.randint(1, 9)
    target = min(100, max(1, target))
    if target * 10 == share:
        target += -1 if good else 1
    return Case({"total": total, "done_items": done, "target": target}, {"on_target": good, "progress": share},
                {"flipped_decision": not good, "share_left": 1000 - share, "rounding_slip": max(0, share + rng.choice([-20, -10, 10, 20]))}, FORMS,
                {"ref": _ref(rng), "total": total, "done": done, "item": rng.choice(SPEC["names"]["item"]), "target": f"{target}%"})


def chain(rng):
    start, days = bentuk.random_day(rng), [rng.randint(1, 12) for _ in range(rng.randint(3, 4))]
    end, good = start + dt.timedelta(sum(days)), rng.random() < 0.5
    deadline = end + dt.timedelta(rng.randint(0, 5)) if good else end - dt.timedelta(rng.randint(1, min(5, sum(days) - 1)))
    names = rng.sample(SPEC["names"]["step"], len(days))
    return Case({"start": start.isoformat(), "days": days, "deadline": deadline.isoformat()}, {"on_target": good, "finished_on": end},
                {"flipped_decision": not good, "skipped_step": end - dt.timedelta(rng.choice(days)), "day_off": bentuk.near_day(rng, end)}, FORMS,
                {"ref": _ref(rng), "start": bentuk.day(rng, start), "deadline": bentuk.day(rng, deadline),
                 "chain": ", ".join(f"{n} {bentuk.plural(d, 'day')}" for n, d in zip(names, days, strict=True))})


def returned(rng):
    count = rng.choice([4, 5])
    numbers = [rng.randint(15, 200) for _ in range(count)]
    numbers[-1] += -sum(numbers) % count  # the average is a whole number
    operation = rng.choice(sorted(OPERATIONS))
    result, good = OPERATIONS[operation](numbers), rng.random() < 0.5
    others = [v for v in (f(numbers) for f in OPERATIONS.values()) if v != result]
    slip = result + rng.choice([-10, -2, -1, 1, 2, 10])
    given = result if good else rng.choice([slip, rng.choice(others or [slip])])
    return Case({"operation": operation, "numbers": numbers, "given": given}, {"status": good, "result": result},
                {"flipped_status": not good, "other_operation": rng.choice(others or [slip]), "result_slip": result + rng.choice([-10, -1, 1, 10])}, FORMS,
                {"ref": _ref(rng), "operation": operation, "numbers": ", ".join(map(str, numbers)), "given": given})


def hours(rng):
    parts = [rng.randint(2, 40) * 5 for _ in range(rng.randint(3, 4))]
    spent, good = sum(parts), rng.random() < 0.5
    budget = spent + rng.randint(0, 12) * 5 if good else max(5, spent - rng.randint(1, 12) * 5)
    names = rng.sample(SPEC["names"]["step"], len(parts))
    return Case({"parts": parts, "budget": budget}, {"on_target": spent <= budget, "time_spent": spent},
                {"flipped_decision": spent > budget, "skipped_time": spent - rng.choice(parts), "hour_slip": spent + (rng.choice([-60, 60]) if spent > 60 else 60)}, FORMS,
                {"ref": _ref(rng), "parts": ", ".join(f"{n} {p} minutes" for n, p in zip(names, parts, strict=True)), "budget": f"{budget} minutes"})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"checklist": checklist, "counted": counted, "chain": chain, "returned": returned, "hours": hours})
