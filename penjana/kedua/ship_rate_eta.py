"""Second path: puts kilograms on the scale one by one, turns calendar pages, sorts the quotes, and adds surcharges as decimals."""
import datetime
from decimal import Decimal

DAY = datetime.timedelta(days=1)


def answer(facts):
    if "first" in facts:
        price, billed = facts["first"], 1
        while Decimal(billed) < Decimal(facts["weight"]):
            price, billed = price + facts["more"], billed + 1
        return {"rate": f"{price} {facts['currency']}", "weight": f"{billed} kg"}
    if "needed" in facts:
        day, left = datetime.date.fromisoformat(facts["sent"]), facts["days"]
        while left:
            day += DAY
            left -= f"{day:%A}" not in ("Saturday", "Sunday")
        return {"eta": day.isoformat(), "in_time": not day > datetime.date.fromisoformat(facts["needed"])}
    if "quotes" in facts:
        for _, price, days in sorted(facts["quotes"], key=lambda quote: quote[1]):
            if days <= facts["limit"]:
                return {"rate": f"{price} {facts['currency']}", "transit_days": f"{days} days"}
        raise ValueError("no quote is fast enough")
    if "sides" in facts:
        length, width, height = facts["sides"]
        bulk = Decimal(length * width * height) / facts["divisor"]
        billed = bulk if bulk > facts["scale"] else Decimal(facts["scale"])
        return {"weight": f"{billed} kg", "rate": f"{billed * facts['price']:f} {facts['currency']}"}
    if "fuel" in facts:
        total = facts["base"] + Decimal(facts["base"]) * facts["fuel"] / 100 + facts["fee"]
        return {"rate": f"{total:f} {facts['currency']}", "in_budget": total <= facts["budget"]}
    day = start = datetime.date.fromisoformat(facts["sent"])
    for _, days in facts["legs"]:
        for _ in range(days):
            day += DAY
    return {"eta": day.isoformat(), "transit_days": f"{(day - start).days} days"}
