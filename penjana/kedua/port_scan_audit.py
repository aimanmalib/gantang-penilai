"""Second path: strikes ports off a list one by one, sends the probes minute by minute, and sorts the findings."""
from decimal import Decimal


def answer(facts):
    if "allowed" in facts:
        left = list(facts["seen"])
        for port in facts["allowed"]:
            if port in left:
                left.remove(port)
        return {"count": len(left), "passed": not left}
    if "asked" in facts:
        reached = {port for port, state in facts["table"] if state == "open"}
        return {"count": len(reached), "exposed": facts["asked"] in reached}
    if "before" in facts:
        new = sorted(set(facts["after"]) - set(facts["before"]))
        return {"count": len(new), "port": new[-1], "passed": not len(new) > facts["limit"]}
    if "services" in facts:
        ranked = sorted((Decimal(version), port) for port, version in facts["services"])
        old = [port for version, port in ranked if version < Decimal(facts["least"])]
        return {"count": len(old), "port": ranked[0][1], "passed": len(old) == 0}
    if "speed" in facts:
        left, minutes = facts["hosts"] * facts["ports"], 0
        while left > 0:
            left, minutes = left - 60 * facts["speed"], minutes + 1
        return {"duration": f"{minutes} minutes", "passed": facts["limit"] >= minutes}
    top = sorted(Decimal(score) for _, state, score in facts["findings"] if state != "closed")[-1]
    return {"score": str(top), "passed": not top >= Decimal(facts["limit"])}
