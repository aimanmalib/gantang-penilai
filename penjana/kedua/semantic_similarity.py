"""Second path: angles in floating point, sets instead of counts, and times read back from their words."""
import math
import re
import statistics
from decimal import ROUND_HALF_UP, Decimal


def _minutes(text):
    parts = re.findall(r"([\d,]+) (h|min)", text)
    return sum(int(n.replace(",", "")) * {"h": 60, "min": 1}[unit] for n, unit in parts)


def answer(facts):
    if "time_one" in facts:
        gap = abs(_minutes(facts["time_one"]) - _minutes(facts["time_two"]))
        return {"gap": f"{gap} minutes", "match": gap == 0}
    if "first" in facts:
        differ = [a for a, b in zip(facts["first"], facts["second"], strict=True) if a != b]
        return {"differences": len(differ), "match": not differ}
    line = Decimal(facts["line"])
    if "scores" in facts:
        numbers = [Decimal(s) for s in facts["scores"]]
        mean = statistics.mean(numbers)
        return {"similarity": str(mean), "count": len([n for n in numbers if not n < line]), "match": mean >= line}
    if "left" in facts:
        both, either = set(facts["left"]) & set(facts["right"]), set(facts["left"]) | set(facts["right"])
        share = (Decimal(len(both)) / len(either)).quantize(Decimal("0.01"), ROUND_HALF_UP)
        return {"similarity": str(share), "count": len(both), "match": share >= line}
    cosine = sum(x / math.hypot(*facts["a"]) * y / math.hypot(*facts["b"]) for x, y in zip(facts["a"], facts["b"], strict=True))
    return {"similarity": f"{cosine:.2f}", "match": cosine >= float(line)}
