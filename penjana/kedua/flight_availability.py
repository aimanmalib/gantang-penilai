"""Second path: takes seats away one group at a time, walks the calendar, and works in minutes since a fixed day."""
import calendar
import datetime
from fractions import Fraction


def _minutes(stamp):
    day, clock = stamp.split("T")
    hour, minute = clock.split(":")
    return datetime.date.fromisoformat(day).toordinal() * 1440 + int(hour) * 60 + int(minute)


def answer(facts):
    if "sold" in facts:
        left = facts["seats"]
        for group in ("sold", "held"):
            left -= facts[group]
        return {"available": not left < facts["party"], "seats_left": left}
    if "offers" in facts:
        fits = {Fraction(fare): fare for _, fare, seats in facts["offers"] if seats - facts["party"] >= 0}
        fare = fits[min(fits)]
        bill = sum(Fraction(fare) for _ in range(facts["party"]))
        return {"price": f"{fare} {facts['currency']}", "total": f"{float(bill):.2f} {facts['currency']}"}
    if "days" in facts:
        year, month, day = map(int, facts["date"].split("-"))
        first = datetime.date(year, month, day)
        found = first
        while calendar.day_name[calendar.weekday(found.year, found.month, found.day)] not in facts["days"]:
            found = datetime.date.fromordinal(found.toordinal() + 1)
        return {"available": found == first, "next_date": found.isoformat()}
    closes = _minutes(facts["leaves"]) - 60 * facts["hours"]
    day, minute = divmod(closes, 1440)
    stamp = f"{datetime.date.fromordinal(day).isoformat()}T{minute // 60:02d}:{minute % 60:02d}"
    return {"available": _minutes(facts["asked"]) < closes, "closes": stamp}
