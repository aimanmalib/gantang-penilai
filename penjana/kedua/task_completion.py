"""Second path: strikes steps off the list, walks the calendar, and works a returned result out again by sorting and carrying."""
import datetime
from decimal import ROUND_HALF_UP, Decimal


def _again(operation, numbers):
    order = sorted(numbers)
    total = 0
    for number in order:
        total += number
    return {"add up": total, "find the largest of": order[-1], "find the smallest of": order[0], "find the average of": Decimal(total) / len(order)}[operation]


def answer(facts):
    if "steps" in facts:
        left = list(facts["steps"])
        for step in facts["optional"] + facts["done"]:
            if step in left:
                left.remove(step)
        return {"open_steps": len(left), "status": left == []}
    if "total" in facts:
        share = Decimal(100 * facts["done_items"]) / facts["total"]
        return {"progress": f"{share.quantize(Decimal('0.1'), ROUND_HALF_UP)}%", "on_target": share >= facts["target"]}
    if "deadline" in facts:
        day = datetime.date.fromisoformat(facts["start"])
        for days in facts["days"]:
            for _ in range(days):
                day += datetime.timedelta(days=1)
        return {"finished_on": day.isoformat(), "on_target": not day > datetime.date.fromisoformat(facts["deadline"])}
    if "operation" in facts:
        result = _again(facts["operation"], facts["numbers"])
        return {"result": str(result), "status": result == facts["given"]}
    left = facts["budget"]
    for part in facts["parts"]:
        left -= part
    return {"time_spent": f"{facts['budget'] - left} minutes", "on_target": left >= 0}
