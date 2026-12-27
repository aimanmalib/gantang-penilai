"""Second set: cloud usage, port scans, bots, similarity, finished work and tasks of agents."""

import datetime as dt
import statistics
from fractions import Fraction

from ukur.bebas.alat import agree, case, cents, clock, day, either, family, listed, some_day
from ukur.bebas.wang import share

HOSTS = ["mail-gw", "build-02", "shop-db", "vpn-edge", "camera-hub", "intranet", "print-srv"]
PEOPLE = ["Ola", "Bram", "Suri", "Kenji", "Dalia", "Piet", "Noor", "Ewa"]
MEANINGS = [  # (first text, second text, do they say the same, what differs)
    ("The bakery opens at seven.", "You can buy bread there from 7 a.m.", True, "nothing"),
    ("The bakery opens at seven.", "The bakery closes at seven.", False, "opening or closing"),
    ("Rain is expected in the north.", "The north should prepare for rain.", True, "nothing"),
    ("Rain is expected in the north.", "The south should prepare for rain.", False, "the region"),
    ("Every ticket was sold.", "The show is sold out.", True, "nothing"),
    ("Every ticket was sold.", "Hardly any ticket was sold.", False, "the amount sold"),
    ("She lent him her bicycle.", "He borrowed the bicycle from her.", True, "nothing"),
    ("She lent him her bicycle.", "She borrowed the bicycle from him.", False, "who lent it"),
    ("The bridge is closed to lorries.", "Lorries may not use the bridge.", True, "nothing"),
    ("The bridge is closed to lorries.", "Only lorries may use the bridge.", False, "who may use it"),
    ("Two of the five pumps work.", "Three of the five pumps are broken.", True, "nothing"),
    ("Two of the five pumps work.", "Two of the five pumps are broken.", False, "the number that work"),
    ("The meeting was put off by a week.", "The meeting takes place seven days later than planned.", True, "nothing"),
    ("The meeting was put off by a week.", "The meeting was brought forward by a week.", False, "the direction in time"),
    ("Nobody was hurt in the fire.", "The fire caused no injuries.", True, "nothing"),
    ("Nobody was hurt in the fire.", "Nobody escaped the fire unhurt.", False, "the injuries"),
    ("The price rose from 10 to 12.", "It now costs 12 instead of 10.", True, "nothing"),
    ("The price rose from 10 to 12.", "It now costs 10 instead of 12.", False, "the direction of the change"),
    ("Children under six travel free.", "A five-year-old does not need a ticket.", True, "nothing"),
    ("Children under six travel free.", "A seven-year-old does not need a ticket.", False, "the age limit"),
]


@family("cloud-resource-usage")
def traffic_tiers(r):
    project, first, used, low, high = f"project {r.choice(HOSTS)}", r.choice([100, 200, 500]), r.randint(120, 1500), r.randint(2, 6), r.randint(7, 12)
    cost = agree(min(used, first) * high + max(0, used - first) * low, sum(high if gb < first else low for gb in range(used)))
    flat = used * high
    return case(
        f"Outgoing traffic of {project}: {used} GB. The first {first} GB cost {high} cents each, everything beyond that {low} cents each. What is the bill in dollars?",
        [f"The traffic of {project} costs {{p}}.", "The bill is {p}.", f"For {used} GB you are charged {{p}}."],
        {"p": cents(cost, "USD")},
        {
            "first_price_for_all": {"p": cents(flat, "USD")},
            "second_price_for_all": {"p": cents(used * low, "USD")},
            "ten_gigabytes_more": {"p": cents(cost + 10 * (low if used > first else high), "USD")},
        },
    )


@family("cloud-resource-usage")
def kept_snapshots(r):
    volume, size, keep, ran, room = r.choice(HOSTS), r.randint(4, 60), r.randint(5, 14), r.randint(3, 40), r.randrange(100, 700, 50)
    n = agree(min(keep, ran), len(list(range(ran))[-keep:]))
    v, other = either(n * size <= room, "fits", "does not fit")
    return case(
        f"backup of {volume}: one snapshot of {size} GB each night, only the newest {keep} are kept, {ran} nights so far. we reserved {room} GB. does it fit?",
        ["It takes {n} GB and {v}.", f"The snapshots of {volume} use {{n}} GB, so the backup {{v}}.", f"The backup {{v}} in {room} GB: usage is {{n}} GB."],
        {"n": n * size, "v": v},
        {"never_deleted": {"n": max(keep, ran) * size}, "one_snapshot_more": {"n": (n + 1) * size}, "verdict": {"v": other}},
    )


@family("cloud-resource-usage")
def instances_for_load(r):
    service, load, each, most = r.choice(HOSTS), r.randrange(300, 6000, 10), r.choice([120, 150, 250, 400]), r.randint(4, 20)
    n = agree(-(-load // each), len(range(0, load, each)))
    v, other = either(n <= most, "stays within the limit", "goes over the limit")
    return case(
        f"{service} gets {load} requests per second at the peak and one instance handles {each}. The autoscaler may start {most} at most. How many are needed, "
        f"and is that allowed?",
        [f"{service} needs {{n}} instances and {{v}}.", f"{{n}} instances are needed. That {{v}} of {most}.", f"With {{n}} instances at the peak, {service} {{v}}."],
        {"n": n, "v": v},
        {"rounded_down": {"n": load // each}, "one_more": {"n": n + 1}, "verdict": {"v": other}},
    )


@family("cloud-resource-usage")
def idle_machines(r):
    use, price, line = {h: r.randint(1, 40) for h in r.sample(HOSTS, 5)}, r.randint(12, 90), r.choice([5, 10, 15])
    n = agree(sum(u < line for u in use.values()), 5 - sum(u >= line for u in use.values()))
    return case(
        f"Average CPU last month: {', '.join(f'{h} {u}%' for h, u in use.items())}. Machines under {line}% count as idle; each costs {price} USD a month. How "
        f"many are idle and what would switching them off save?",
        [
            "{n} machine(s) are idle, a saving of {p} USD a month.",
            "You would save {p} USD a month by switching off {n} idle machine(s).",
            f"Idle under the {line}% rule: {{n}}. Monthly saving: {{p}} USD.",
        ],
        {"n": n, "p": n * price},
        {"counted_the_busy": {"n": 5 - n, "p": (5 - n) * price}, "saving_of_one_more": {"p": (n + 1) * price}, "one_machine_more": {"n": n + 1}},
    )


@family("port-scan-audit")
def unusual_ports(r):
    usual, host = {"ssh": 22, "smtp": 25, "dns": 53, "http": 80, "https": 443, "mysql": 3306}, r.choice(HOSTS)
    found = {s: usual[s] if r.random() < 0.5 else usual[s] + r.choice([2000, 8000, 10000]) for s in r.sample(sorted(usual), 5)}
    odd = agree([s for s, p in found.items() if p != usual[s]], [s for s, p in found.items() if (s, p) not in usual.items()])
    v, other = either(not odd, "follows the convention", "does not follow the convention")
    return case(
        f"scan of {host}: {', '.join(f'{s} on {p}' for s, p in found.items())}. defaults: {', '.join(f'{s} {p}' for s, p in usual.items())}. how many services "
        f"sit on a port that is not their default?",
        [
            f"{{n}} service(s) use another port, so {host} {{v}}.",
            f"{host} {{v}}. Services away from their default: {{n}}.",
            f"Counted {{n}} service(s) off their default port; {host} {{v}}.",
        ],
        {"n": len(odd), "v": v},
        {"counted_the_usual": {"n": 5 - len(odd)}, "one_more": {"n": len(odd) + 1}, "verdict": {"v": other}},
    )


@family("port-scan-audit")
def certificate_dates(r):
    host, today, ports = r.choice(HOSTS), some_day(r), r.sample([443, 465, 636, 993, 8443, 9443], 3)
    ends = {p: today + dt.timedelta(d) for p, d in zip(ports, r.sample(range(3, 120), 3), strict=True)}
    port = agree(min(ends, key=ends.get), sorted((d, p) for p, d in ends.items())[0][1])
    left, second = (ends[port] - today).days, sorted(ends, key=ends.get)[1]
    return case(
        f"Certificates seen on {host}: {'; '.join(f'port {p} until {day(d)}' for p, d in ends.items())}. Today is {day(today)}. Which one runs out first and "
        f"how many days are left?",
        [
            "Port {p} is first, with {n} days left.",
            f"In {{n}} days the certificate on port {{p}} of {host} runs out, before the others.",
            "{n} days remain for port {p}, the most urgent one.",
        ],
        {"p": port, "n": left},
        {"second_in_line": {"p": second, "n": (ends[second] - today).days}, "other_port": {"p": second}, "a_week_off": {"n": left + 7}},
    )


@family("port-scan-audit")
def covered_ports(r):
    host, a, b, wide = r.choice(HOSTS), r.choice([100, 512, 1024]), r.randrange(3000, 9000, 100), r.choice([50, 99, 200])
    asked = r.choice([r.randint(1, a), r.randint(b, b + wide), r.randint(a + 1, b - 1)])
    n = agree(a + wide + 1, len(set(range(1, a + 1)) | set(range(b, b + wide + 1))))
    v, other = either(asked <= a or b <= asked <= b + wide, "was covered", "was not covered")
    return case(
        f"The scan of {host} went over ports 1-{a} and {b}-{b + wide}, both ends included. Was port {asked} looked at? How many ports were scanned?",
        [
            f"Port {asked} {{v}}. The scan took in {{n}} ports.",
            f"{{n}} ports were scanned on {host}, and port {asked} {{v}}.",
            f"Ports scanned: {{n}}. As for {asked}, it {{v}}.",
        ],
        {"v": v, "n": n},
        {"verdict": {"v": other}, "end_left_out": {"n": n - 1}, "first_range_only": {"n": a}},
    )


@family("port-scan-audit")
def host_with_most(r):
    hosts, pool = r.sample(HOSTS, 4), [21, 22, 23, 25, 53, 80, 110, 139, 443, 445, 3306, 3389, 5432, 8080]
    seen = {h: sorted(r.sample(pool, r.randint(1, 7))) for h in hosts}
    ranked = sorted(hosts, key=lambda h: -len(seen[h]))
    if len(seen[ranked[0]]) == len(seen[ranked[1]]):
        return host_with_most(r)
    top = agree(ranked[0], max(seen, key=lambda h: len(seen[h])))
    n = len(seen[top])
    return case(
        f"Open ports: {'; '.join(f'{h}: {listed(p)}' for h, p in seen.items())}. Which machine exposes the most, and how many ports is that?",
        ["{h} exposes the most, {n} open ports.", "With {n} open ports, {h} is at the top.", "The machine to look at is {h}: {n} ports are open."],
        {"h": top, "n": n},
        {"second_machine": {"h": ranked[1], "n": len(seen[ranked[1]])}, "other_name": {"h": ranked[1]}, "one_port_off": {"n": n + 1}},
    )


@family("social-bot-detection")
def follow_ratio(r):
    who, followers, times, line = f"@{r.choice(PEOPLE).lower()}{r.randint(10, 999)}", r.randint(4, 300), r.randint(1, 30), r.choice([5, 10, 15, 20])
    follows = followers * times
    n = agree(follows // followers, len(range(followers, follows + 1, followers)))
    v, other = either(n > line, "an automated account", "a normal account")
    return case(
        f"{who} follows {follows} people and has {followers} followers. rule of thumb: follows / followers over {line} = bot. verdict?",
        [
            "The ratio is {n}, which points to {v}.",
            f"{who} is {{v}} by this rule, with a ratio of {{n}}.",
            f"{follows} to {followers} makes {{n}}. So we treat {who} as {{v}}.",
        ],
        {"n": n, "v": v},
        {"ratio_off": {"n": n + 3}, "verdict": {"v": other}, "ten_times": {"n": 10 * n}},
    )


@family("social-bot-detection")
def created_together(r):
    first, names = some_day(r), r.sample(PEOPLE, 7)
    made = {f"@{n.lower()}{r.randint(10, 99)}": first + dt.timedelta(r.choice([0, 0, 0, 1, 2, 9, 30])) for n in names}
    days, need = list(made.values()), r.randint(3, 5)
    n = agree(max(days.count(d) for d in days), sorted(days.count(d) for d in days)[-1])
    v, other = either(n >= need, "a coordinated group", "no sign of a coordinated group")
    return case(
        f"Accounts that pushed the same link, with the day they were made: {'; '.join(f'{a} {day(d)}' for a, d in made.items())}. "
        f"{need} or more made on one day = coordinated. How big is the largest same-day set?",
        [
            "The largest same-day set has {n} accounts: {v}.",
            "We see {v}, since {n} accounts at most share a day.",
            f"{{n}} accounts were made on one day. Against the rule of {need} this is {{v}}.",
        ],
        {"n": n, "v": v},
        {"one_more": {"n": n + 1}, "all_accounts": {"n": 7}, "verdict": {"v": other}},
    )


@family("social-bot-detection")
def reply_speed(r):
    who, delays, line = f"@{r.choice(PEOPLE).lower()}_{r.randint(10, 99)}", [r.choice([r.randint(1, 9), r.randint(10, 400)]) for _ in range(5)], r.choice([5, 10, 20])
    n = agree(int(statistics.median(delays)), sorted(delays)[2])
    v, other = either(n < line, "too fast for a person", "possible for a person")
    return case(
        f"{who} answered five posts after {listed(delays)} seconds. We call a median under {line} seconds inhuman. What is the median and what does it say?",
        ["The median is {n} seconds, {v}.", f"{who} replies with a median of {{n}} seconds. That is {{v}}.", "Sorted, the middle value is {n} seconds, which is {v}."],
        {"n": n, "v": v},
        {"average": {"n": sum(delays) // 5}, "unsorted_middle": {"n": delays[2]}, "verdict": {"v": other}},
    )


@family("social-bot-detection")
def posting_client(r):
    who, web, phone, script, line = f"@{r.choice(PEOPLE).lower()}{r.randint(100, 999)}", r.randint(0, 60), r.randint(0, 90), r.randint(5, 200), r.choice([30, 50, 70])
    total = agree(web + phone + script, sum([script, phone, web]))
    v, other = either(script * 100 > line * total, "probably a bot", "probably a human")
    return case(
        f"Posts of {who} by client: web {web}, phone {phone}, script {script}. More than {line}% from a script means bot. Share to one decimal, please, and your verdict.",
        [f"{{p}}% came from a script, so {who} is {{v}}.", f"{who} is {{v}}: the script share is {{p}}%.", f"Script share {{p}}%, limit {line}%. This is {{v}}."],
        {"p": share(script, total), "v": v},
        {"share_of_the_rest": {"p": share(total - script, total)}, "forgot_the_web": {"p": share(script, phone + script)}, "verdict": {"v": other}},
    )


@family("semantic-similarity")
def letters_that_differ(r):
    word = r.choice(["planet", "garden", "silver", "bridge", "market", "winter", "castle", "marble", "pocket", "lantern"])
    places, line = r.sample(range(len(word)), r.randint(1, 4)), r.randint(1, 3)
    other_word = "".join(r.choice([c for c in "aeioulnrst" if c != letter]) if i in places else letter for i, letter in enumerate(word))
    n = agree(sum(a != b for a, b in zip(word, other_word, strict=True)), len(places))
    v, other = either(n <= line, "a match", "no match")
    return case(
        f"compare the strings '{word}' and '{other_word}' position by position. up to {line} difference(s) still count as a match. how many differ?",
        ["{n} position(s) differ: {v}.", f"The two strings are {{v}}, as {{n}} position(s) differ and {line} may.", "Differences: {n}. That makes them {v}."],
        {"n": n, "v": v},
        {"counted_the_same": {"n": len(word) - n}, "one_more": {"n": n + 1}, "verdict": {"v": other}},
    )


@family("semantic-similarity")
def same_meaning(r):
    one, two, same, what = r.choice(MEANINGS)
    if r.random() < 0.5:
        one, two = two, one
    v, other = either(same, "mean the same", "do not mean the same")
    wrong = r.choice(sorted({m[3] for m in MEANINGS if not m[2]} - {what}))
    ask = r.choice(["Do these two say the same thing?", "Same meaning or not?", "Could one replace the other in a report?"])
    return case(
        f"{ask} (a) {one} (b) {two} If not, what is different?",
        ["The sentences {v}. Difference: {w}.", "What differs is {w}; the two {v}.", "They {v}. Between (a) and (b), {w} changed."],
        {"v": v, "w": what},
        {"verdict": {"v": other}} if same else {"verdict": {"v": other, "w": "nothing"}, "other_detail": {"w": wrong}},
    )


@family("semantic-similarity")
def human_ratings(r):
    marks, line = [r.randint(0, 5) for _ in range(5)], r.choice([0.5, 0.6, 0.7, 0.8])
    total = agree(sum(marks), 5 * statistics.mean(marks))
    score = Fraction(int(total), 25)
    v, other = either(score >= Fraction(str(line)), "similar enough", "not similar enough")
    return case(
        f"Five people rated how close two headlines are, from 0 to 5: {listed(marks)}. Turn the average into a value from 0 to 1 and compare it with {line}.",
        [
            "The value is {n}, so the headlines are {v}.",
            f"The headlines are {{v}}: {{n}} against a limit of {line}.",
            "Averaged and scaled, the ratings give {n}. That is {v}.",
        ],
        {"n": f"{float(score):.2f}", "v": v},
        {"not_scaled": {"n": f"{sum(marks) / 5:.2f}"}, "divided_by_ten": {"n": f"{sum(marks) / 50:.2f}"}, "verdict": {"v": other}},
    )


@family("semantic-similarity")
def groups_of_texts(r):
    texts, line = "ABCDEF", r.choice([0.7, 0.75, 0.8])
    links = {p: r.randint(40, 98) / 100 for p in r.sample([a + b for i, a in enumerate(texts) for b in texts[i + 1 :]], 6)}
    strong = [p for p, s in links.items() if s >= line]
    groups = {t: t for t in texts}
    for a, b in strong:
        groups = {t: groups[a] if g == groups[b] else g for t, g in groups.items()}
    reach = {t: {t} for t in texts}
    for _ in texts:
        for a, b in strong:
            reach[a] = reach[b] = reach[a] | reach[b]
    n = agree(len(set(groups.values())), len({min(s) for s in (set.union(*(reach[u] for u in reach[t])) for t in texts)}))
    return case(
        f"Six texts A to F. Similarity: {', '.join(f'{a}-{b} {s:.2f}' for (a, b), s in links.items())}; all other pairs are far apart. Pairs at {line} or above "
        f"are linked, and linked texts form a group. "
        "How many links and how many groups, single texts included?",
        ["There are {k} links and {n} groups.", "The six texts fall into {n} groups, held together by {k} links.", f"Links at {line} or above: {{k}}. Groups: {{n}}."],
        {"k": len(strong), "n": n},
        {"one_group_more": {"n": n + 1}, "weak_links": {"k": 6 - len(strong)}, "one_link_more": {"k": len(strong) + 1}},
    )


@family("task-completion")
def test_report(r):
    ticket, total, failed, skipped, may = f"ticket {r.randint(200, 999)}", r.randint(20, 90), r.choice([0, 0, 0, 1, 3]), r.randint(0, 6), r.randint(1, 4)
    n = agree(total - failed - skipped, len(range(failed + skipped, total)))
    v, other = either(failed == 0 and skipped <= may, "can be closed", "has to stay open")
    return case(
        f"{ticket} may be closed when no test fails and at most {may} are skipped. the report: {total} tests, {failed} failed, {skipped} skipped. close it? how many passed?",
        [f"{ticket.capitalize()} {{v}}; {{n}} tests passed.", f"{{n}} tests passed, and {ticket} {{v}}.", "Passed: {n}. By the rule, the ticket {v}."],
        {"v": v, "n": n},
        {"verdict": {"v": other}, "forgot_the_skipped": {"n": total - failed, "v": v}, "one_off": {"n": n - 1}},
    )


@family("task-completion")
def missing_files(r):
    wanted = r.sample(["plan.pdf", "budget.xlsx", "photos.zip", "readme.txt", "contract.docx", "map.png", "minutes.docx"], 5)
    gone = r.sample(wanted, r.choice([1, 1, 2]))
    sent = [f for f in wanted if f not in gone]
    r.shuffle(sent)
    left = agree([f for f in wanted if f in gone], [f for f in wanted if f not in sent])
    swap = r.choice(sent)
    return case(
        f"The client asked for {listed(wanted)}. The folder we handed over contains {listed(sent)}. Is the delivery complete? Name what is missing.",
        ["The delivery is not complete. Missing: {f} ({n} in total).", "{n} file(s) are missing: {f}.", "Not yet. The client still needs {f}, that is {n} file(s)."],
        {"f": listed(left), "n": len(left)},
        {"file_that_was_sent": {"f": listed([*left[:-1], swap])}, "one_more": {"n": len(left) + 1}},
    )


@family("task-completion")
def who_is_open(r):
    people, states = r.sample(PEOPLE, 5), ["done", "done", "in progress", "not started"]
    board = {p: r.choice(states) for p in people}
    still = agree([p for p in people if board[p] != "done"], [p for p in people if board[p] in states[2:]])
    if not 0 < len(still) < 5:
        return who_is_open(r)
    v = "is not finished"
    return case(
        f"Standup notes. {'. '.join(f'{p}: {s}' for p, s in board.items())}. Is the sprint goal (everyone done) reached, and who is still open?",
        ["The sprint goal {v}. Still open: {w}.", "Work remains for {w}, so the goal {v}.", "It {v}, because {w} did not report done."],
        {"v": v, "w": listed(still)},
        {
            "verdict": {"v": "is finished"},
            "one_name_missing": {"w": listed(still[1:]) if len(still) > 1 else next(p for p in people if board[p] == "done")},
            "one_name_too_many": {"w": listed([*still, next(p for p in people if board[p] == "done")])},
        },
    )


@family("task-completion")
def length_of_text(r):
    parts, low = {s: r.randint(80, 700) for s in ["introduction", "method", "results", "conclusion"]}, r.randrange(1000, 1800, 100)
    high = low + r.choice([200, 400])
    n = agree(sum(parts.values()), parts["introduction"] + parts["method"] + parts["results"] + parts["conclusion"])
    v, other = either(low <= n <= high, "meets the length", "misses the length")
    return case(
        f"assignment: {low} to {high} words. my essay: {', '.join(f'{s} {w}' for s, w in parts.items())} words. am i done?",
        ["The essay has {n} words and {v}.", "It {v}: the parts add up to {n} words.", f"{{n}} words in all. For a range of {low} to {high} the essay {{v}}."],
        {"n": n, "v": v},
        {"left_out_a_part": {"n": n - parts["conclusion"]}, "a_hundred_off": {"n": n + 100}, "verdict": {"v": other}},
    )


@family("agent-task")
def budget_of_steps(r):
    steps, budget = {s: r.randrange(200, 3000, 50) for s in ["plan", "search", "read", "draft", "review"]}, r.randrange(1500, 9000, 100)
    used, finished = 0, 0
    for cost in steps.values():
        if used + cost > budget:
            break
        used, finished = used + cost, finished + 1
    costs = list(steps.values())
    agree(finished, max(k for k in range(6) if sum(costs[:k]) <= budget))
    v, other = either(finished == 5, "finishes the job", "does not finish the job")
    return case(
        f"An agent may spend {budget} tokens. Its steps in order: {', '.join(f'{s} {c}' for s, c in steps.items())}. It stops before a step it cannot pay in "
        f"full. How many steps get done?",
        ["{n} step(s) get done, so the agent {v}.", "The agent {v}; steps completed: {n}.", f"With {budget} tokens it completes {{n}} step(s) and {{v}}."],
        {"n": finished, "v": v},
        {"one_step_more": {"n": finished + 1 if finished < 5 else 4}, "steps_left": {"n": 5 - finished}, "verdict": {"v": other}},
    )


@family("agent-task")
def split_the_bill(r):
    people, tip, cur = r.choice([2, 4, 5, 8]), r.choice([10, 15, 20]), r.choice(["EUR", "GBP", "USD"])
    each = r.randrange(900, 5000, 5)
    bill = Fraction(each * people * 100, 100 + tip)
    if bill.denominator != 1:
        return split_the_bill(r)
    bill = int(bill)
    agree(each * people, bill + bill * tip // 100)
    return case(
        f"Please settle dinner: the bill is {cents(bill, cur)}, we add a {tip}% tip and share equally between {people}. What does each of us pay?",
        ["Each person pays {p}.", f"Split between {people}, tip included, that is {{p}} each.", "Your share is {p}, and so is everyone else's."],
        {"p": cents(each, cur)},
        {
            "forgot_the_tip": {"p": cents(bill // people, cur)},
            "one_person_more": {"p": cents(each * people // (people + 1), cur)},
            "tip_twice": {"p": cents(each * (100 + tip) // 100, cur)},
        },
    )


@family("agent-task")
def scale_the_recipe(r):
    serves, guests, grams, item = r.choice([2, 4, 5]), r.randint(3, 24), r.randrange(100, 900, 20), r.choice(["flour", "rice", "lentils", "sugar", "oats"])
    have = r.randrange(300, 4000, 50)
    need = agree(Fraction(grams, serves) * guests, sum(Fraction(grams, serves) for _ in range(guests)))
    if need.denominator != 1:
        return scale_the_recipe(r)
    v, other = either(have >= need, "no shopping is needed", "you have to buy more")
    return case(
        f"the recipe uses {grams} g of {item} for {serves} people. cook for {guests}. the cupboard holds {have} g. do i need to shop?",
        [f"You need {{n}} g of {item}: {{v}}.", f"For {guests} people it takes {{n}} g, so {{v}}.", f"{{v}}. The amount for {guests} is {{n}} g of {item}."],
        {"n": need, "v": v},
        {"not_scaled": {"n": grams}, "one_guest_off": {"n": int(need + Fraction(grams, serves))}, "verdict": {"v": other}},
    )


@family("agent-task")
def reminder_time(r):
    when, minutes, travel, early = some_day(r), r.randrange(480, 1200, 5), r.randrange(15, 95, 5), r.choice([10, 15, 30])
    at = agree(minutes - travel - early, minutes - (travel + early))
    return case(
        f"Set a reminder. Dentist on {day(when)} at {clock(minutes)}. The way takes {travel} minutes, I want to be there {early} minutes early. When must I leave?",
        ["Leave at {t} on {d}.", "The reminder is set for {t} on {d}.", "On {d} you have to be out of the door at {t}."],
        {"t": clock(at), "d": day(when)},
        {"forgot_to_be_early": {"t": clock(minutes - travel)}, "added_instead": {"t": clock(minutes + travel)}, "a_day_late": {"d": day(when + dt.timedelta(1))}},
    )
