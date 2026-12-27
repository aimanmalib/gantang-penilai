"""Second set: credit checks, fraud checks and purchases."""

import statistics
from fractions import Fraction

from ukur.bebas.alat import agree, case, cents, day, either, family, listed, some_day

PEOPLE = ["Marta Oyelaran", "Jon Feld", "Aisha Rahim", "Pavel Dvorak", "Lucia Bianco", "Tom Ashby", "Ngoc Tran", "Hanne Vik"]
SHOPS = ["Bookshop Pagina", "Velo Corner", "Lamp & Loom", "Kitchen Depot", "Old Harbour Records", "Greenhouse 21"]


def share(part: int, whole: int) -> str:
    """A percentage to one decimal, half up."""
    return f"{int(Fraction(1000 * part, whole) + Fraction(1, 2)) / 10:.1f}"


@family("credit-score-verify")
def rating_band(r):
    who, starts = r.choice(PEOPLE), [300, *sorted(r.sample(range(520, 800, 10), 4))]
    names, score = ["poor", "fair", "good", "very good", "excellent"], r.randint(420, starts[4] - 1)
    i = agree(sum(score >= s for s in starts) - 1, max(k for k in range(5) if starts[k] <= score))
    gap = starts[i + 1] - score
    near = i - 1 if i else 1
    table = ", ".join(f"{n} from {s}" for n, s in zip(names, starts, strict=True))
    return case(
        f"Bands used by the lender: {table}. {who} has {score}. Which band is that, and how many points are missing to the next one?",
        [
            f"{who} is in the band '{{b}}', {{n}} points below the next one.",
            f"A score of {score} counts as '{{b}}'. The next band is {{n}} points away.",
            "Band: {b}. Points to the next band: {n}.",
        ],
        {"b": names[i], "n": gap},
        {"neighbour_band": {"b": names[near]}, "ten_points_off": {"n": gap + 10}, "distance_from_the_start": {"n": score - starts[i]}},
    )


@family("credit-score-verify")
def two_applicants(r):
    a, b = r.sample(PEOPLE, 2)
    x, y, bar = r.randint(560, 800), r.randint(560, 800), r.randrange(600, 760, 10)
    low = agree(min(x, y), x if x < y else y)
    v, other = either(low >= bar, "qualify", "do not qualify")
    return case(
        f"joint application of {a} ({x}) and {b} ({y}). the bank goes by the lower score and wants {bar} or more. ok or not?",
        ["The score that counts is {n}, so they {v}.", f"{a} and {b} {{v}} together, because the lower score is {{n}}.", f"Against {bar} the bank sets {{n}}. The two {{v}}."],
        {"n": low, "v": v},
        {"higher_score": {"n": max(x, y)}, "verdict": {"v": other}, "average": {"n": (x + y) // 2}},
    )


@family("credit-score-verify")
def payment_history(r):
    who, months, late, need = r.choice(PEOPLE), r.randint(18, 72), r.randint(0, 6), r.choice([90, 95, 97])
    on_time = agree(months - late, sum(1 for _ in range(late, months)))
    v, other = either(on_time * 100 >= need * months, "passes the check", "fails the check")
    return case(
        f"The file of {who} covers {months} monthly payments, {late} of them late. The lender wants at least {need}% on time. Please verify, share to one decimal.",
        [f"{who} {{v}} with {{p}}% of payments on time.", f"{{p}}% were paid on time, so {who} {{v}}.", f"On-time share: {{p}}%. Measured against {need}%, the file {{v}}."],
        {"v": v, "p": share(on_time, months)},
        {"verdict": {"v": other}, "share_of_late_ones": {"p": share(late, months)}, "one_payment_off": {"p": share(on_time - 1, months)}},
    )


@family("credit-score-verify")
def age_of_accounts(r):
    who, ages, need = r.choice(PEOPLE), [r.randint(3, 160) for _ in range(4)], r.choice([24, 36, 48, 60])
    ages[-1] += -sum(ages) % 4
    mean = agree(sum(ages) // 4, int(statistics.mean(ages)))
    v, other = either(mean >= need, "old enough", "too young")
    return case(
        f"{who} has four accounts, open for {listed(ages)} months. The rule is an average age of {need} months or more. Does the claim 'long credit history' hold?",
        [
            f"The average age is {{n}} months, which is {{v}} for the rule of {need}.",
            f"On average the accounts of {who} are {{n}} months old: {{v}}.",
            "With a mean of {n} months the history is {v}.",
        ],
        {"n": mean, "v": v},
        {"oldest_account": {"n": max(ages)}, "divided_by_three": {"n": sum(ages) // 3}, "verdict": {"v": other}},
    )


@family("fraud-detection")
def below_the_reporting_line(r):
    who, line, floor, many = r.choice(PEOPLE), 10000, r.choice([8500, 9000, 9500]), r.randint(2, 4)
    sums = [r.randrange(floor, line, 50) if r.random() < 0.55 else r.randrange(1000, floor, 50) for _ in range(6)]
    n = agree(sum(floor <= s < line for s in sums), len([s for s in sums if s >= floor]))
    v, other = either(n >= many, "should be reported as structuring", "need not be reported as structuring")
    return case(
        f"Cash deposits by {who} this month: {listed(sums)}. The reporting line is {line}. Policy: {many} or more deposits from {floor} up to just under the "
        f"line = structuring. What do you see?",
        [
            f"{{n}} deposits lie just under the line, so {who} {{v}}.",
            f"{who} {{v}}. Deposits in the critical zone: {{n}}.",
            f"In the zone from {floor} there are {{n}} deposits. The case {{v}}.",
        ],
        {"n": n, "v": v},
        {"counted_outside": {"n": 6 - n}, "one_more": {"n": n + 1}, "verdict": {"v": other}},
    )


@family("fraud-detection")
def fields_that_differ(r):
    fields = ["name", "street", "city", "phone", "e-mail", "country"]
    differ, most = r.sample(fields, r.randint(0, 5)), r.randint(1, 3)
    n = agree(len(differ), len(fields) - len([f for f in fields if f not in differ]))
    v, other = either(n > most, "goes to manual review", "is released")
    text = "; ".join(f"{f}: {'different' if f in differ else 'same'}" for f in fields)
    order = f"order {r.randint(20000, 99999)}"
    return case(
        f"card holder against recipient, {order}. {text}. we review by hand when more than {most} field(s) differ. what now?",
        [f"{{n}} fields differ, so {order} {{v}}.", f"{order.capitalize()} {{v}}, with {{n}} differing fields.", "Differing fields: {n}. Result: it {v}."],
        {"n": n, "v": v},
        {"counted_the_same": {"n": 6 - n}, "one_off": {"n": n + 1}, "verdict": {"v": other}},
    )


@family("fraud-detection")
def accounts_on_one_device(r):
    devices, accounts = [f"D{r.randint(10, 99)}", "E07", "F31"], [f"u{i}" for i in r.sample(range(100, 999), 5)]
    log = [(r.choice(devices[:1] * 2 + devices), r.choice(accounts)) for _ in range(10)]
    main, most = devices[0], r.randint(2, 4)
    n = agree(len({a for d, a in log if d == main}), sum(any((d, a) == (main, u) for d, a in log) for u in accounts))
    v, other = either(n > most, "looks like account farming", "is within the rule")
    return case(
        f"Logins (device/account): {', '.join(f'{d}/{a}' for d, a in log)}. Not more than {most} different accounts may use one device. Judge device {main}.",
        [
            f"Device {main} was used by {{n}} different accounts and {{v}}.",
            f"{main} {{v}}: {{n}} accounts signed in on it.",
            f"Counting each account once gives {{n}} for {main}, which {{v}}.",
        ],
        {"n": n, "v": v},
        {"counted_logins": {"n": sum(d == main for d, _ in log)}, "one_more": {"n": n + 1}, "verdict": {"v": other}},
    )


@family("fraud-detection")
def refunds_by_cashier(r):
    names = r.sample([p.split()[0] for p in PEOPLE], 4)
    rows = [(n, r.randint(80, 400), r.randint(1, 30)) for n in names]
    ranked = sorted(rows, key=lambda row: Fraction(row[2], row[1]), reverse=True)
    top = agree(ranked[0], max(rows, key=lambda row: row[2] / row[1]))
    if share(*ranked[0][:0:-1]) == share(*ranked[1][:0:-1]):
        return refunds_by_cashier(r)
    return case(
        f"Sales and refunds per cashier: {'; '.join(f'{n} {s} sales, {b} refunds' for n, s, b in rows)}. Who has the highest refund rate, and what is it to one decimal?",
        ["{w} stands out with a refund rate of {p}%.", "The highest rate is {p}%, and it belongs to {w}.", "Look at {w} first: {p}% of the sales were refunded."],
        {"w": top[0], "p": share(top[2], top[1])},
        {"second_place": {"w": ranked[1][0], "p": share(ranked[1][2], ranked[1][1])}, "other_name": {"w": ranked[2][0]}, "one_refund_more": {"p": share(top[2] + 1, top[1])}},
    )


@family("commerce-purchase-verify")
def pay_for_fewer(r):
    shop, take, count, price, cur = r.choice(SHOPS), r.choice([3, 4, 5]), r.randint(3, 17), r.randrange(300, 4000, 5), r.choice(["EUR", "GBP", "USD", "MYR"])
    free = agree(count // take, len(range(take, count + 1, take)))
    total = (count - free) * price
    return case(
        f"{shop}: 'take {take}, pay {take - 1}'. I bought {count} pieces of one item at {cents(price, cur)}. How many were free and what should the receipt say?",
        ["{n} piece(s) were free and the receipt should say {p}.", f"The correct total at {shop} is {{p}}, with {{n}} free.", "You should be charged {p}. Free pieces: {n}."],
        {"n": free, "p": cents(total, cur)},
        {"no_offer": {"n": 0, "p": cents(count * price, cur)}, "one_piece_off": {"p": cents(total + price, cur)}, "one_free_more": {"n": free + 1}},
    )


@family("commerce-purchase-verify")
def loyalty_points(r):
    shop, spent, step, shown = r.choice(SHOPS), r.randint(2000, 40000), r.choice([2, 5, 10]), r.choice([0, 0, 1, -2, 5])
    n = agree(spent // (100 * step), len(range(100 * step, spent + 1, 100 * step)))
    v, other = either(shown == 0, "correct", "not correct")
    return case(
        f"{shop} gives one point for every full {step} EUR. My purchase was {cents(spent, 'EUR')} and the account got {n + shown} points. right?",
        [
            "The purchase earns {n} points, so the booking is {v}.",
            f"The booking by {shop} is {{v}}; it should be {{n}} points.",
            "{n} points are due. What the account shows is {v}.",
        ],
        {"n": n, "v": v},
        {"rounded_up": {"n": n + 1}, "verdict": {"v": other}, "one_for_each_euro": {"n": spent // 100}},
    )


@family("commerce-purchase-verify")
def partial_refund(r):
    shop, cur, items = r.choice(SHOPS), r.choice(["EUR", "GBP", "USD"]), r.sample(["kettle", "lamp", "rug", "clock", "tray", "vase", "stool"], 4)
    prices, back = {i: r.randrange(500, 9000, 5) for i in items}, r.sample(items, 2)
    fee = r.choice([0, 250, 400])
    due = agree(sum(prices[i] for i in back) - fee, sum(prices.values()) - sum(p for i, p in prices.items() if i not in back) - fee)
    paid = due + r.choice([0, 0, 100, -300])
    v, other = either(paid == due, "is right", "is wrong")
    return case(
        f"Order from {shop}: {', '.join(f'{i} {cents(p, cur)}' for i, p in prices.items())}. We sent back the {back[0]} and the {back[1]}. Return postage of "
        f"{cents(fee, cur)} is kept. "
        f"They refunded {cents(paid, cur)}. Is this right?",
        ["The refund {v}; {p} is due.", f"{{p}} is what {shop} owes for the two returns, so the refund {{v}}.", "Due: {p}. The amount that was refunded {v}."],
        {"v": v, "p": cents(due, cur)},
        {"verdict": {"v": other}, "one_item_only": {"p": cents(prices[back[0]] - fee, cur)}, "whole_order": {"p": cents(sum(prices.values()) - fee, cur)}},
    )


@family("commerce-purchase-verify")
def gift_card(r):
    shop, start, cur = r.choice(SHOPS), r.randrange(5000, 20000, 500), r.choice(["EUR", "GBP", "USD"])
    spent, want, when = [r.randrange(400, 4000, 10) for _ in range(3)], r.randrange(1000, 9000, 10), some_day(r)
    left = agree(start - sum(spent), start - spent[0] - spent[1] - spent[2])
    if left < 0:
        return gift_card(r)
    v, other = either(left >= want, "covers the new order", "does not cover the new order")
    return case(
        f"gift card of {shop}, loaded with {cents(start, cur)}. used so far: {listed(cents(s, cur) for s in spent)}. on {day(when)} an order of "
        f"{cents(want, cur)} was paid with it, says the buyer. possible?",
        ["The card still held {p}, which {v}.", f"With {{p}} left, the card {{v}} of {cents(want, cur)}.", f"Balance before the order at {shop}: {{p}}. It {{v}}."],
        {"p": cents(left, cur), "v": v},
        {"forgot_one_use": {"p": cents(left + spent[-1], cur)}, "verdict": {"v": other}, "sum_of_uses": {"p": cents(sum(spent), cur)}},
    )
