"""Audits of scan results that stand in the question: a port policy, one port, new ports, old versions, the time a scan takes, and the worst finding. Nothing is scanned."""
from penilai import bentuk
from penilai.bentuk import Case

SPEC = bentuk.wording(__file__)
KINDS = {"passed": "yes_no", "exposed": "yes_no", "count": "number", "port": "number", "score": "number", "duration": "unit"}
ERRORS = {"flipped_decision": "passed", "flipped_state": "exposed", "miscounted": "count", "overlooked": "count", "counted_open": "count", "counted_filtered": "count",
          "counted_closed": "count", "wrong_port": "port", "closed_finding": "score", "lower_finding": "score", "hour_slip": "duration", "minute_slip": "duration",
          "half_speed": "duration"}
FORMS = {"count": lambda rng, v: str(v), "port": lambda rng, v: str(v), "score": lambda rng, v: f"{v / 10:.1f}", "duration": bentuk.duration}


def _host(rng):
    return f"host-{rng.randint(1000, 9999)}"


def _miss(rng, number):
    return number + rng.choice([-1, 1]) if number else 1


def _ports(rng, number):
    return rng.sample(SPEC["names"]["port"], number)


def _shown(ports):
    return ", ".join(map(str, ports))


def policy(rng):
    good, ports = rng.random() < 0.5, _ports(rng, 12)
    extra = 0 if good else rng.randint(1, 3)
    seen, allowed = ports[:rng.randint(extra + 1, 6)], ports[extra:rng.randint(7, 9)]
    seen, allowed = sorted(seen), sorted(allowed)
    return Case({"seen": seen, "allowed": allowed}, {"passed": good, "count": extra},
                {"flipped_decision": not good, "miscounted": _miss(rng, extra), "overlooked": 0, "counted_open": len(seen)}, FORMS,
                {"host": _host(rng), "seen": _shown(seen), "allowed": _shown(allowed)})


def state(rng):
    ports = _ports(rng, rng.randint(5, 7))
    states = ["open", "open", "closed", "filtered", *rng.choices(["open", "closed", "filtered"], k=len(ports) - 4)]
    table = sorted(zip(ports, states, strict=True))
    exposed = rng.random() < 0.5
    asked = rng.choice([p for p, s in table if (s == "open") == exposed])
    number = states.count("open")
    return Case({"table": [list(line) for line in table], "asked": asked}, {"exposed": exposed, "count": number},
                {"flipped_state": not exposed, "miscounted": _miss(rng, number), "counted_filtered": number + states.count("filtered")}, FORMS,
                {"host": _host(rng), "asked": asked, "table": ", ".join(f"{p} {s}" for p, s in table)})


def change(rng):
    kept, new, gone, good = rng.randint(1, 3), rng.randint(1, 4), rng.randint(1, 3), rng.random() < 0.5
    ports = _ports(rng, kept + new + gone)
    fresh, before, after = ports[:new], sorted(ports[new:]), sorted(ports[:new + kept])
    limit = new + rng.randint(0, 2) if good else new - rng.randint(1, new)
    return Case({"before": before, "after": after, "limit": limit}, {"passed": good, "count": new, "port": max(fresh)},
                {"flipped_decision": not good, "miscounted": _miss(rng, new), "counted_closed": gone, "wrong_port": rng.choice([p for p in ports if p != max(fresh)])}, FORMS,
                {"host": _host(rng), "before": _shown(before), "after": _shown(after), "limit": limit})


def versions(rng):
    good, number = rng.random() < 0.5, rng.randint(3, 5)
    old = 0 if good else rng.randint(1, number - 1)
    least = rng.randint(25, 80)
    found = rng.sample(range(least - 15, least), old) + rng.sample(range(least, least + 15), number - old)
    lines = list(zip(_ports(rng, number), found, strict=True))
    oldest = min(lines, key=lambda line: line[1])[0]
    rng.shuffle(lines)
    return Case({"services": [[p, f"{v / 10:.1f}"] for p, v in lines], "least": f"{least / 10:.1f}"}, {"passed": good, "count": old, "port": oldest},
                {"flipped_decision": not good, "miscounted": _miss(rng, old), "overlooked": 0, "wrong_port": rng.choice([p for p, _ in lines if p != oldest])}, FORMS,
                {"host": _host(rng), "least": f"{least / 10:.1f}", "program": rng.choice(SPEC["names"]["program"]),
                 "services": ", ".join(f"port {p} version {v / 10:.1f}" for p, v in lines)})


def window(rng):
    hosts, minutes, speed = 0, 0, 0
    while not hosts:
        minutes, speed = rng.randint(5, 240), rng.choice([10, 20, 25, 40, 50, 80, 100])
        probes = minutes * 60 * speed
        hosts = rng.choice([h for h in range(4, 251) if probes % h == 0 and 20 <= probes // h <= 5000] or [0])
    good = rng.random() < 0.5
    limit = minutes + rng.randint(0, 30) if good else minutes - rng.randint(1, min(30, minutes - 1))
    return Case({"hosts": hosts, "ports": minutes * 60 * speed // hosts, "speed": speed, "limit": limit}, {"passed": good, "duration": minutes},
                {"flipped_decision": not good, "half_speed": 2 * minutes, "hour_slip": minutes + (60 if minutes <= 60 else rng.choice([-60, 60])),
                 "minute_slip": minutes + rng.choice([-3, -2, 2, 3])}, FORMS,
                {"net": f"net-{rng.randint(1000, 9999)}", "hosts": hosts, "ports": minutes * 60 * speed // hosts, "speed": speed, "limit": f"{limit} minutes"})


def worst(rng):
    number, good = rng.randint(3, 5), rng.random() < 0.5
    scores = rng.sample(range(20, 99), number)
    closed = rng.randint(1, number - 2)
    lines = [[p, "closed" if n < closed else "open", s] for n, (p, s) in enumerate(zip(_ports(rng, number), scores, strict=True))]
    top = max(scores[closed:])
    limit = min(100, top + rng.randint(1, 15)) if good else top - rng.randint(0, 15)
    rng.shuffle(lines)
    return Case({"findings": [[p, s, f"{v / 10:.1f}"] for p, s, v in lines], "limit": f"{limit / 10:.1f}"}, {"passed": good, "score": top},
                {"flipped_decision": not good, "closed_finding": max(scores[:closed]), "lower_finding": rng.choice([s for s in scores[closed:] if s != top])}, FORMS,
                {"host": _host(rng), "limit": f"{limit / 10:.1f}", "findings": ", ".join(f"{p} {s} {v / 10:.1f}" for p, s, v in lines)})


make = bentuk.maker(KINDS, ERRORS, SPEC, {"policy": policy, "state": state, "change": change, "versions": versions, "window": window, "worst": worst})
