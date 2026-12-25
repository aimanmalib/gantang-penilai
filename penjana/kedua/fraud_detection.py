"""Second path: adds weights as decimals, slides a window over every minute, and compares by multiplying instead of dividing."""
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction


def answer(facts):
    if "weights" in facts:
        table = {name: Decimal(weight) for name, weight in facts["weights"]}
        total = sum((table[name] for name in facts["seen"]), Decimal(0))
        return {"risk_score": str(total), "signals": len(set(facts["seen"])), "verdict": total >= Decimal(facts["threshold"])}
    if "span" in facts:
        most = 0
        for start in range(max(facts["minutes"]) + 1):
            window = range(start, start + facts["span"] + 1)
            most = max(most, len([m for m in facts["minutes"] if m in window]))
        return {"payments": most, "verdict": most > facts["limit"]}
    if "past" in facts:
        total = count = 0
        for paid in facts["past"]:
            total, count = total + paid, count + 1
        return {"average": f"{Decimal(total) / count} {facts['currency']}", "verdict": facts["new"] * count > facts["factor"] * total}
    if "distance" in facts:
        speed = Fraction(facts["distance"] * 60, facts["minutes"])
        return {"speed": str(float(speed)), "verdict": facts["distance"] * 60 > facts["limit"] * facts["minutes"]}
    share = Decimal(facts["disputed"]) / Decimal(facts["orders"]) * 100
    return {"rate": f"{share.quantize(Decimal('0.1'), ROUND_HALF_UP)}%", "verdict": share > Decimal(facts["limit"])}
