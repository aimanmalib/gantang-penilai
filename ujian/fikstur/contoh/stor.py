"""Small example generator for the tests: does a backup fit on a disk, and when does it end?"""
import datetime as dt

from penilai.pasangan import Row, write

KINDS = {"total": "unit", "end": "date", "copies": "number", "fits": "yes_no"}
ERRORS = {"dropped_copy": "total", "wrong_unit": "total", "day_off": "end", "miscounted_copies": "copies", "flipped_decision": "fits"}


def long_date(day):
    return f"{day.day} {day:%B} {day.year}"


def make(rng, template):
    each, copies, days = rng.randint(12, 480), rng.randint(3, 29), rng.randint(2, 40)
    total = each * copies
    disk = total + rng.choice([-1, 1]) * rng.randint(1, max(1, total // 4))
    start = dt.date(2027, 1, 1) + dt.timedelta(rng.randrange(700))
    end = start + dt.timedelta(days)
    fits = total <= disk
    facts = {"each_gb": each, "copies": copies, "disk_gb": disk, "start": start.isoformat(), "days": days}
    say = {True: "it fits", False: "it does not fit"}

    def size(gb):  # every form also appears in right answers, so the form gives nothing away
        return rng.choice([f"{gb} GB", f"{gb:,} gigabytes", f"{gb / 1000} TB"])

    def day(value):
        return rng.choice([long_date(value), value.isoformat()])

    def words():
        return {"total": size(total), "end": day(end), "copies": str(copies), "fits": say[fits]}

    right, chosen = words(), words()
    error = rng.choice(list(ERRORS))
    change = {
        "dropped_copy": {"total": size(total + rng.choice([-1, 1]) * each)},
        "wrong_unit": {"total": rng.choice([f"{total / 1000} GB", f"{total} TB"])},
        "day_off": {"end": day(end + dt.timedelta(rng.choice([-1, 1])))},
        "miscounted_copies": {"copies": str(copies + rng.choice([-1, 1]))},
        "flipped_decision": {"fits": say[not fits]},
    }[error]
    full = "For {copies} copies the total is {total}, so {fits}; the job ends on {end}."
    # The right and the wrong answer draw their sentence from the same list, or the sentence would give the answer away.
    sentences = ["{total} in {copies} copies: {fits}. Last day {end}.", "The last day is {end}. With {copies} copies of the backup, {fits}, at {total}.", full]
    return Row(template["id"], facts, {"total": f"{total} GB", "end": end.isoformat(), "copies": copies, "fits": fits}, error,
               template["prompt"].format(**facts | {"start": long_date(start)}),
               write(full, right, KINDS), write(rng.choice(sentences), chosen, KINDS), write(rng.choice(sentences), words() | change, KINDS))
