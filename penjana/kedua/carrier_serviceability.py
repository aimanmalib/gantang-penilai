"""Second path: compares codes by their leading digits, walks the calendar, wraps the tape around the parcel, and drives leg by leg."""
import datetime


def answer(facts):
    if "ranges" in facts:
        fitting = [name for name, low, high in facts["ranges"] if facts["code"] in range(low, high + 1)]
        return {"services": len(fitting), "serviceable": bool(fitting)}
    if "heads" in facts:
        refused = {str(code) for code in facts["excluded"]}
        reached = [code for code in map(str, facts["codes"]) if code.startswith(tuple(facts["heads"])) and code not in refused]
        return {"areas": len(reached), "serviceable": len(reached) == len(facts["codes"])}
    if "length" in facts:
        tape = sum((facts["width"], facts["height"], facts["width"], facts["height"]), facts["length"])
        return {"girth": f"{tape} cm", "serviceable": not tape > facts["limit"]}
    if "days" in facts:
        date = asked = datetime.date.fromisoformat(facts["date"])
        while f"{date:%A}" not in facts["days"]:
            date += datetime.timedelta(days=1)
            if (date - asked).days > 7:
                raise ValueError("no day of service")
        return {"next_day": date.isoformat(), "serviceable": date == asked}
    if "legs" in facts:
        driven = 0
        for leg in facts["legs"]:
            driven += leg
        return {"distance": f"{driven} km", "serviceable": facts["limit"] - driven >= 0}
    there = {name for name, towns in facts["network"] if facts["town"] in towns}
    return {"services": len(there), "serviceable": facts["carrier"] in there}
