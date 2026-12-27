"""Second set: hotels, flights, fare locks, carriers and shipping."""

import datetime as dt
import math

from ukur.bebas.alat import agree, case, cents, clock, day, either, family, listed, some_day

HOTELS = ["Hotel Miramar", "the Kestrel", "Casa Lumen", "Pension Adler", "the Old Customs House", "Villa Oriel", "Hotel Tarn", "the Lantern"]
TOWNS = ["Ghent", "Porto", "Ipoh", "Leeds", "Turin", "Hue", "Cork", "Graz", "Bergen", "Izmir", "Kuching", "Tartu"]
CARRIERS = ["Swiftpost", "Blue Heron Freight", "Parcelino", "Nordlink", "Tigerline", "Overland Express"]


@family("hotel-availability")
def beds_for_a_party(r):
    hotel, people, sleeps, free = r.choice(HOTELS), r.randint(7, 29), r.choice([2, 3, 4]), r.randint(2, 9)
    needed = agree(math.ceil(people / sleeps), len(range(0, people, sleeps)))
    v, other = either(free >= needed, "can take the whole group", "cannot take the whole group")
    return case(
        f"we're {people} people. rooms at {hotel} sleep {sleeps} each and the front desk says {free} are open that night. can they put all of us up, and how "
        f"many rooms is that?",
        [
            f"{hotel} {{v}}: you need {{n}} rooms.",
            f"A group of {people} takes {{n}} rooms at {sleeps} per room, so {hotel} {{v}}.",
            f"You would need {{n}} rooms. That means {hotel} {{v}}.",
        ],
        {"v": v, "n": needed},
        {"verdict": {"v": other}, "rounded_down": {"n": people // sleeps}, "one_room_more": {"n": needed + 1}},
    )


@family("hotel-availability")
def shortest_stay_rule(r):
    hotel, arrive, nights, week, weekend = r.choice(HOTELS), some_day(r), r.randint(1, 4), r.randint(1, 2), r.randint(3, 4)
    rule = agree(weekend if arrive.weekday() in (4, 5) else week, {4: weekend, 5: weekend}.get(arrive.weekday(), week))
    v, other = either(nights >= rule, "accepts the booking", "refuses the booking")
    return case(
        f"Booking terms of {hotel}: arrivals on a Friday or Saturday must stay at least {weekend} nights, all other arrivals at least {week}. "
        f"Would a stay of {nights} night(s) from {arrive:%A}, {day(arrive)}, go through?",
        [
            f"The minimum for that arrival is {{n}} night(s), so {hotel} {{v}}.",
            f"{hotel} {{v}}. Arriving on that day means staying {{n}} night(s) or more.",
            f"With a minimum of {{n}} night(s) on a {arrive:%A}, {hotel} {{v}}.",
        ],
        {"n": rule, "v": v},
        {"other_rule": {"n": week + weekend - rule}, "verdict": {"v": other}},
    )


@family("hotel-availability")
def first_free_window(r):
    hotel, start, nights, marks = r.choice(HOTELS), some_day(r), r.randint(2, 3), [r.random() < 0.6 for _ in range(9)]
    at = r.randrange(9 - nights + 1)
    marks[at : at + nights] = [True] * nights
    text = "".join("o" if m else "x" for m in marks)
    first = agree(text.index("o" * nights), next(i for i in range(9) if all(marks[i : i + nights]) and i + nights <= 9))
    begin = start + dt.timedelta(first)
    return case(
        f"Calendar of {hotel} from {day(start)}, one letter for each night, o = open, x = full: {' '.join(text)}. "
        f"When is the earliest we can arrive for {nights} nights in a row, and when do we leave?",
        [
            "The earliest arrival is {a}, leaving on {b}.",
            f"You can check in at {hotel} on {{a}} and check out on {{b}}.",
            f"{nights} open nights in a row begin on {{a}}; departure is {{b}}.",
        ],
        {"a": day(begin), "b": day(begin + dt.timedelta(nights))},
        {
            "a_day_late": {"a": day(begin + dt.timedelta(1)), "b": day(begin + dt.timedelta(nights + 1))},
            "last_night_as_departure": {"b": day(begin + dt.timedelta(nights - 1))},
        },
    )


@family("hotel-availability")
def waiting_list(r):
    hotel, ahead, cancelled, rooms = r.choice(HOTELS), r.randint(1, 9), r.randint(1, 10), r.randint(1, 3)
    left = agree(cancelled - ahead, len(range(ahead, cancelled)) if cancelled >= ahead else -len(range(cancelled, ahead)))
    short = max(0, rooms - left)
    v, other = either(short == 0, "gets everything it asked for", "does not get everything it asked for")
    return case(
        f"{hotel} was full, then {cancelled} rooms were cancelled. The waiting list goes in order; the requests before the Moreau party want {ahead} room(s) together. "
        f"The Moreau party wants {rooms}. Is it served in full, and how many more cancellations would it take?",
        [
            "The Moreau party {v}. Further cancellations needed: {n}.",
            "Further cancellations needed: {n}. As it stands, the Moreau party {v}.",
            f"After the {ahead} ahead of it are served, the Moreau party {{v}}, and {{n}} more cancellations are needed.",
        ],
        {"v": v, "n": short},
        {"verdict": {"v": other}, "one_off": {"n": short + 1}, "ignored_the_queue": {"n": max(0, rooms - cancelled)}},
    )


@family("flight-availability")
def connection(r):
    town, land, wait, least = r.choice(TOWNS), r.randint(360, 1200), r.randint(25, 150), r.choice([45, 60, 75, 90])
    gap = agree(land + wait - land, sum(1 for _ in range(land, land + wait)))
    v, other = either(gap >= least, "the connection is bookable", "the connection is not bookable")
    return case(
        f"My flight lands in {town} at {clock(land)} and the next one leaves at {clock(land + wait)}. The airport asks for {least} minutes between flights. Can "
        f"I book this connection? How long is the gap?",
        [
            "The gap is {n} minutes, so {v}.",
            f"There are {{n}} minutes between the flights in {town}: {{v}}.",
            f"Against a minimum of {least} minutes you have {{n}}, which means {{v}}.",
        ],
        {"n": gap, "v": v},
        {"ten_minutes_off": {"n": gap + 10}, "verdict": {"v": other}, "clock_as_decimal": {"n": gap + 40}},
    )


@family("flight-availability")
def booking_classes(r):
    code, letters = f"{r.choice(['KX', 'VO', 'ZL', 'QN'])}{r.randint(100, 999)}", r.sample("YBMHKQLV", 5)
    seats, party = {c: r.randint(0, 9) for c in letters}, r.randint(2, 5)
    asked = r.choice(letters)
    n = agree(seats[asked], int(" ".join(f"{c}{s}" for c, s in seats.items()).split(asked)[1][0]))
    v, other = either(n >= party, "enough", "not enough")
    wrong = seats[letters[(letters.index(asked) + 1) % 5]]
    return case(
        f"display for {code}: {' '.join(f'{c}{s}' for c, s in seats.items())}. digit = seats for sale in that class. are there {party} seats in {asked}?",
        [
            f"Class {asked} on {code} has {{n}} seats, {{v}} for {party}.",
            f"{{n}} seats are for sale in {asked}. That is {{v}} for a party of {party}.",
            f"For {party} travellers there is {{v}} space in class {asked}, which shows {{n}} seats.",
        ],
        {"n": n, "v": v},
        {"neighbour_class": {"n": wrong}, "verdict": {"v": other}},
    )


@family("flight-availability")
def seats_side_by_side(r):
    row, plan = r.randint(8, 34), "".join(r.choice("..x") for _ in range(10))
    best = agree(max(len(run) for run in plan.split("x")), max(j - i for i in range(11) for j in range(i, 11) if "x" not in plan[i:j]))
    party = r.randint(2, 5)
    v, other = either(best >= party, "can sit side by side", "cannot sit side by side")
    return case(
        f"Row {row} of the seat plan reads {' '.join(plan)} (a dot is free, x is taken, there is no aisle). What is the longest run of free seats, and can "
        f"{party} friends sit together there?",
        [
            f"The longest free run in row {row} is {{n}}, so {party} friends {{v}}.",
            f"{party} friends {{v}}: at most {{n}} free seats are next to each other.",
            f"Row {row} offers {{n}} neighbouring seats at best. Your party of {party} {{v}}.",
        ],
        {"n": best, "v": v},
        {"counted_all_free": {"n": plan.count(".")}, "one_short": {"n": best - 1}, "verdict": {"v": other}},
    )


@family("flight-availability")
def next_departure(r):
    a, b = r.sample(TOWNS, 2)
    flights = sorted((r.randrange(360, 1320, 5), r.randint(0, 6)) for _ in range(5))
    codes, after, party = [f"RB{r.randint(10, 99)}{i}" for i in range(5)], r.randrange(360, 900, 15), r.randint(1, 4)
    fits = [i for i, (t, s) in enumerate(flights) if t >= after and s >= party]
    if not fits or len({t for t, _ in flights}) < 5:
        return next_departure(r)
    i = agree(fits[0], min(fits, key=lambda k: flights[k][0]))
    early = next(k for k, (t, _) in enumerate(flights) if t >= after)
    table = "; ".join(f"{c} at {clock(t)}, {s} left" for c, (t, s) in zip(codes, flights, strict=True))
    return case(
        f"{a} to {b} today: {table}. Which is the first one at or after {clock(after)} with room for {party}?",
        ["Take {c}, which leaves at {t}.", f"The first flight to {b} that fits is {{c}} at {{t}}.", "At {t} there is {c}, the earliest with enough seats."],
        {"c": codes[i], "t": clock(flights[i][0])},
        {"too_few_seats": {"c": codes[early], "t": clock(flights[early][0])}, "later_flight": {"c": codes[fits[-1]], "t": clock(flights[fits[-1]][0])}},
    )


@family("travel-transit-lock")
def earlier_of_two_limits(r):
    town, booked, hours, before = r.choice(TOWNS), some_day(r), r.choice([24, 48, 72]), r.choice([24, 48])
    start = dt.datetime.combine(booked, dt.time(r.randint(7, 20), r.choice([0, 15, 30, 45])))
    leaves = start + dt.timedelta(hours=r.randint(50, 130))
    ends = {"hold": start + dt.timedelta(hours=hours), "ticketing": leaves - dt.timedelta(hours=before)}
    if ends["hold"] == ends["ticketing"]:
        return earlier_of_two_limits(r)
    which = agree(min(ends, key=ends.get), "hold" if ends["hold"] < ends["ticketing"] else "ticketing")
    other = "hold" if which == "ticketing" else "ticketing"
    names, say = {"hold": "the end of the hold", "ticketing": "the ticketing limit"}, lambda t: f"{day(t.date())}, {t:%H:%M}"
    return case(
        f"Seats to {town} were put on hold on {say(start)} for {hours} hours. Tickets must also be issued {before} hours before departure, which is on "
        f"{say(leaves)}. When do the seats go?",
        ["The seats go on {t}. What counts is {w}.", "Because {w} comes first, you lose the seats on {t}.", f"Your seats to {town} are safe until {{t}}, which is {{w}}."],
        {"t": say(ends[which]), "w": names[which]},
        {"later_limit": {"t": say(ends[other]), "w": names[other]}, "a_day_late": {"t": say(ends[which] + dt.timedelta(1))}},
    )


@family("travel-transit-lock")
def fee_counts_towards_fare(r):
    town, fare, fee, seats, cur = r.choice(TOWNS), r.randrange(8000, 60000, 50), r.randrange(500, 3000, 50), r.randint(1, 5), r.choice(["EUR", "GBP", "SGD", "MYR"])
    left = agree(seats * (fare - fee), sum(fare for _ in range(seats)) - seats * fee)
    return case(
        f"we locked {seats} seat(s) to {town} at {cents(fare, cur)} each and paid a lock fee of {cents(fee, cur)} per seat, which comes off the fare. what is still due?",
        ["Still due: {n}.", f"You have {{n}} left to pay for the {seats} seat(s).", "The remaining payment, with the lock fees taken off, is {n}."],
        {"n": cents(left, cur)},
        {"forgot_the_fee": {"n": cents(seats * fare, cur)}, "added_the_fee": {"n": cents(seats * (fare + fee), cur)}, "one_fee_only": {"n": cents(seats * fare - fee, cur)}},
    )


@family("travel-transit-lock")
def extensions(r):
    start, base, step, most, asked = some_day(r), r.randint(2, 5), r.randint(1, 4), r.randint(1, 3), r.randint(1, 5)
    used = agree(min(most, asked), sorted([most, asked])[0])
    end = start + dt.timedelta(base + used * step)
    return case(
        f"A price lock runs {base} days from {day(start)}. It can be extended by {step} day(s) at a time, at most {most} time(s). The customer pressed 'extend' "
        f"{asked} time(s). "
        "How many extensions count and on which date does the lock end?",
        ["{n} extension(s) count and the lock ends on {d}.", "The lock ends on {d}, after {n} extension(s).", "End of the lock: {d}. Extensions granted: {n}."],
        {"n": used, "d": day(end)},
        {
            "no_extension": {"n": 0, "d": day(start + dt.timedelta(base))},
            "a_day_off": {"d": day(end - dt.timedelta(1))},
            "one_too_many": {"n": used + 1, "d": day(end + dt.timedelta(step))},
        },
    )


@family("travel-transit-lock")
def minutes_across_borders(r):
    a, b = r.sample(TOWNS, 2)
    ahead, end, now = r.randint(1, 7), r.randrange(600, 1000, 5), r.randrange(300, 560, 5)
    local = agree(end + 60 * ahead, end + sum(60 for _ in range(ahead)))
    left = end - now
    return case(
        f"The rail pass is locked until {clock(end)} {a} time. I'm in {b}, where clocks are {ahead} hour(s) ahead of {a}. In {a} it is {clock(now)} now. "
        "Until when is that on my watch, and how many minutes do I have?",
        ["On your watch the lock ends at {t}. You have {n} minutes.", f"You have {{n}} minutes, until {{t}} in {b}.", f"{{t}} {b} time, which is {{n}} minutes from now."],
        {"t": clock(local), "n": left},
        {"wrong_direction": {"t": clock(end - 60 * ahead)}, "forgot_the_zone": {"t": clock(end)}, "an_hour_off": {"n": left + 60}},
    )


@family("carrier-serviceability")
def services_by_weight(r):
    carrier, kilos = r.choice(CARRIERS), r.randint(3, 60)
    limits = dict(zip(["Letterbox", "Standard", "Heavy", "Pallet"], sorted(r.sample(range(2, 80), 4)), strict=True))
    n = agree(sum(kilos <= limit for limit in limits.values()), 4 - sum(kilos > limit for limit in limits.values()))
    v, other = either(n > 0, "takes the parcel", "does not take the parcel")
    return case(
        f"{carrier} has these services and weight limits: {', '.join(f'{k} {x} kg' for k, x in limits.items())}. Mine weighs {kilos} kg. How many services are open to me?",
        [
            f"{carrier} {{v}}; services that fit {kilos} kg: {{n}}.",
            f"Number of services for {kilos} kg: {{n}}. So {carrier} {{v}}.",
            f"With {{n}} suitable services, {carrier} {{v}}.",
        ],
        {"v": v, "n": n},
        {"miscounted": {"n": n + 1 if n < 4 else 3}, "opposite_side": {"n": 4 - n}, "verdict": {"v": other}},
    )


@family("carrier-serviceability")
def pickup_cutoff(r):
    carrier, town, on, cutoff, now = r.choice(CARRIERS), r.choice(TOWNS), some_day(r), r.randrange(660, 1080, 30), r.randrange(480, 1260, 5)
    if on.weekday() > 4:
        return pickup_cutoff(r)
    late = now > cutoff
    pick = on + dt.timedelta(late)
    while pick.weekday() > 4:
        pick += dt.timedelta(1)
    agree(pick, on if not late else on + dt.timedelta(3 if on.weekday() == 4 else 1))
    v, other = either(not late, "made the cut-off", "missed the cut-off")
    return case(
        f"{carrier} collects in {town} Monday to Friday. Orders up to {clock(cutoff)} are collected the same day, later ones on the next collection day. "
        f"I ordered on {on:%A}, {day(on)}, at {clock(now)}. When do they come?",
        [f"Your order {{v}}, so {carrier} comes on {{d}}.", f"Collection in {town} is on {{d}}: the order {{v}}.", "They come on {d}, because you {v}."],
        {"v": v, "d": day(pick)},
        {"verdict": {"v": other}, "a_day_late": {"d": day(pick + dt.timedelta(1))}, "a_day_early": {"d": day(pick - dt.timedelta(1))}},
    )


@family("carrier-serviceability")
def zones(r):
    carrier, town = r.choice(CARRIERS), r.choice(TOWNS)
    places = r.sample([t for t in TOWNS if t != town], 5) + [town]
    r.shuffle(places)
    zone = {p: i // 2 + 1 for i, p in enumerate(places)}
    days = dict(zip([1, 2, 3], sorted(r.sample(range(1, 9), 3)), strict=True))
    z = agree(zone[town], places.index(town) // 2 + 1)
    text = "; ".join(f"zone {i} is {listed(p for p in places if zone[p] == i)}" for i in days)
    off = z % 3 + 1
    return case(
        f"In the {carrier} guide {text}. Delivery takes {days[1]}, {days[2]} and {days[3]} days for zones 1, 2 and 3. Do they go to {town}, and how fast?",
        [f"Yes, {town} is in zone {{z}} and takes {{n}} days.", f"{carrier} delivers to {town} in {{n}} days (zone {{z}}).", f"{town}: zone {{z}}, {{n}} days."],
        {"z": z, "n": days[z]},
        {"other_zone": {"z": off, "n": days[off]}, "time_of_another_zone": {"n": days[off]}},
    )


@family("carrier-serviceability")
def forbidden_goods(r):
    carrier = r.choice(CARRIERS)
    goods = ["perfume", "lithium batteries", "fresh fish", "live plants", "fireworks", "paint", "seeds", "candles", "wine", "cosmetics"]
    banned, box = r.sample(goods, 4), r.sample(goods, 4)
    hits = agree([g for g in box if g in banned], [g for g in box if not set(banned).isdisjoint({g})])
    v, other = either(not hits, "accepts the box", "refuses the box")
    allowed = [g for g in box if g not in hits]
    return case(
        f"{carrier} does not carry {listed(banned)}. The box to be sent holds {listed(box)}. Will they take it, and how many of the things inside are a problem?",
        [
            f"{carrier} {{v}}. Forbidden things inside: {{n}}.",
            f"{{n}} of the four things are on the forbidden list, so {carrier} {{v}}.",
            f"The count of forbidden contents is {{n}}; {carrier} {{v}}.",
        ],
        {"v": v, "n": len(hits)},
        {"verdict": {"v": other}, "one_more": {"n": len(hits) + 1}, "counted_the_allowed": {"n": len(allowed)}},
    )


@family("ship-rate-eta")
def price_bands(r):
    carrier, cur = r.choice(CARRIERS), r.choice(["EUR", "GBP", "USD", "SGD"])
    tops, prices = sorted(r.sample(range(1, 31), 4)), sorted(r.sample(range(400, 6000, 10), 4))
    kilos = r.randint(1, tops[-1])
    i = agree(next(k for k, top in enumerate(tops) if kilos <= top), sum(kilos > top for top in tops))
    near = i + 1 if i < 3 else i - 1
    return case(
        f"price list of {carrier}: {', '.join(f'up to {t} kg {cents(p, cur)}' for t, p in zip(tops, prices, strict=True))}. what do i pay for {kilos} kg?",
        [
            f"You pay {{p}}, the price up to {{t}} kg, with {carrier}.",
            f"A parcel of {kilos} kg falls in the band up to {{t}} kg and costs {{p}}.",
            "{p}. The band that applies ends at {t} kg.",
        ],
        {"p": cents(prices[i], cur), "t": tops[i]},
        {"neighbour_band": {"p": cents(prices[near], cur), "t": tops[near]}, "price_of_another_band": {"p": cents(prices[near], cur)}},
    )


@family("ship-rate-eta")
def customs_duty(r):
    town, value, free, rate, handling, cur = (
        r.choice(TOWNS),
        r.randrange(60, 900, 10),
        r.choice([50, 150, 200]),
        r.choice([5, 10, 15, 20]),
        r.randint(3, 15),
        r.choice(["EUR", "GBP", "USD"]),
    )
    over = value > free
    duty = agree(value * rate if over else 0, sum(rate for _ in range(value)) * over)
    total = duty + handling * 100
    return case(
        f"A parcel worth {value} {cur} goes to {town}. Up to {free} {cur} there is no duty; above that, duty is {rate}% of the full value. The courier always "
        f"adds {handling} {cur} for handling. "
        "What are the charges on arrival?",
        [f"The charges in {town} are {{p}}.", "Expect to pay {p} on arrival.", f"Duty and handling together come to {{p}} for the parcel to {town}."],
        {"p": cents(total, cur)},
        {
            "forgot_handling": {"p": cents(duty, cur)},
            "duty_on_the_excess": {"p": cents(max(0, value - free) * rate + handling * 100, cur)},
            "duty_below_the_line": {"p": cents(value * rate + handling * 100, cur)},
        },
    )


@family("ship-rate-eta")
def lorry_arrival(r):
    a, b = r.sample(TOWNS, 2)
    leave, drive, rest = dt.datetime.combine(some_day(r), dt.time(r.randint(4, 22), r.choice([0, 20, 40]))), r.randint(9, 40), r.choice([8, 9, 11])
    stops = agree((drive - 1) // 9, len(range(9, drive, 9)))
    reach = leave + dt.timedelta(hours=drive + stops * rest)
    say = lambda t: f"{t:%H:%M} on {day(t.date())}"  # noqa: E731
    return case(
        f"The lorry leaves {a} at {say(leave)}. The way to {b} is {drive} hours of driving, and after every 9 hours at the wheel the driver rests {rest} hours, "
        f"unless he has arrived. When is he there?",
        [f"He reaches {b} at {{t}}, after {{n}} rest(s).", "There are {n} rest(s) on the way, and arrival is at {t}.", f"Arrival in {b}: {{t}}. Rests taken: {{n}}."],
        {"t": say(reach), "n": stops},
        {
            "no_rest": {"t": say(leave + dt.timedelta(hours=drive))},
            "one_rest_more": {"t": say(reach + dt.timedelta(hours=rest)), "n": stops + 1},
            "a_day_off": {"t": say(reach + dt.timedelta(1))},
        },
    )


@family("ship-rate-eta")
def parcels_or_pallet(r):
    town, count, each, pallet, cur = r.choice(TOWNS), r.randint(4, 24), r.randrange(500, 1500, 25), r.randrange(6000, 16000, 50), r.choice(["EUR", "GBP", "USD"])
    loose = agree(count * each, sum(each for _ in range(count)))
    if loose == pallet:
        return parcels_or_pallet(r)
    v, other = either(loose < pallet, "single parcels", "the pallet")
    return case(
        f"{count} boxes have to go to {town}. As single parcels they cost {cents(each, cur)} each, on one pallet {cents(pallet, cur)} for everything. What is "
        f"cheaper and by how much?",
        ["Choose {v}: it saves {p}.", f"For {count} boxes, {{v}} is cheaper by {{p}}.", f"The difference is {{p}} in favour of {{v}} on the way to {town}."],
        {"v": v, "p": cents(abs(loose - pallet), cur)},
        {"verdict": {"v": other}, "one_box_off": {"p": cents(abs(loose - each - pallet), cur)}, "whole_price": {"p": cents(min(loose, pallet), cur)}},
    )
