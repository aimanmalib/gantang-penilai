"""Second path: rings up every article singly, looks orders up by number, pays off the price, and counts the days of the return period."""
import datetime


def answer(facts):
    if "lines" in facts:
        till = facts["shipping"]
        for _, number, price in facts["lines"]:
            for _ in range(number):
                till += price
        till -= facts["discount"]
        return {"amount": f"{till} {facts['currency']}", "verified": till == facts["charged"]}
    if "ledger" in facts:
        state, amount = {name: (state, amount) for name, state, amount in facts["ledger"]}[facts["order"]]
        return {"amount": f"{amount} {facts['currency']}", "verified": state == "paid"}
    if "history" in facts:
        by_shop = {}
        for name, shop in facts["history"]:
            by_shop.setdefault(shop, set()).add(name)
        own = by_shop.get(facts["shop"], set())
        return {"orders": len(own), "verified": facts["order"] in own}
    if "payments" in facts:
        left = facts["price"]
        for payment in facts["payments"]:
            left -= payment
        return {"amount": f"{facts['price'] - left} {facts['currency']}", "verified": left <= 0}
    if "bought" in facts:
        bought, returned = (datetime.date.fromisoformat(facts[name]) for name in ("bought", "returned"))
        return {"last_day": datetime.date.fromordinal(bought.toordinal() + facts["days"]).isoformat(), "verified": (returned - bought).days <= facts["days"]}
    missing = facts["wanted"]
    for parcel in facts["parcels"]:
        missing -= parcel
    return {"items": facts["wanted"] - missing, "verified": missing <= 0}
