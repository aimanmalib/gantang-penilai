"""Second path: averages decimals, ticks off the rules, goes twice around the clock, and compares every post with the one before."""
import datetime
from decimal import Decimal


def answer(facts):
    if "scores" in facts:
        mean = sum(map(Decimal, facts["scores"])) / len(facts["scores"])
        return {"bot_score": str(mean), "verdict": not mean < Decimal(facts["limit"])}
    if "copied" in facts:
        share = Decimal(facts["copied"] * 100) / facts["posts"]
        return {"share": f"{share:f}%", "verdict": facts["copied"] * 100 > facts["limit"] * facts["posts"]}
    if "young" in facts:
        ticks = [facts["age"] < facts["young"], facts["pace"] > facts["busy"], facts["followers"] < facts["alone"], facts["links"] > facts["linked"]]
        return {"signals": ticks.count(True), "verdict": ticks.count(True) >= facts["needed"]}
    if "hours" in facts:
        longest = silent = 0
        for hour in [*range(24), *range(24)]:
            silent = 0 if hour in facts["hours"] else silent + 1
            longest = max(longest, silent)
        return {"rest": f"{longest} hours", "verdict": longest < facts["limit"]}
    if "gap" in facts:
        same, before = 0, None
        for time in facts["times"]:
            same += before is not None and time == before + facts["gap"]
            before = time
        return {"repeats": same, "verdict": not same < facts["needed"]}
    day, last, days = datetime.date.fromisoformat(facts["created"]), datetime.date.fromisoformat(facts["seen"]), 0
    while day < last:
        day, days = day + datetime.timedelta(days=1), days + 1
    return {"age": f"{days} days", "verdict": facts["limit"] > days}
