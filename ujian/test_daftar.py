"""Registration against a chain and a node in memory. No network, no key, no real transaction."""
import datetime as dt
import hashlib
import json
import pathlib

import pytest
from palsu import ADDRESS, CONFIG, KEY, SETTINGS, World, record

from penilai import daftar, rantai
from penilai.lejar import Journal
from penilai.nod import Node
from penilai.rantai import Refused

HOTEL, CREDIT, CLOUD, FLIGHT = "hotel-availability", "credit-score-verify", "cloud-resource-usage", "flight-availability"


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PERANAN_HENTI", str(tmp_path / "henti"))
    monkeypatch.delenv("PERANAN_KELUAR_PY", raising=False)
    return World(tmp_path)


def test_a_registration_names_the_family_the_package_and_the_scoring_address(world):
    row = world.register(world.add())
    assert row["id"] == 2100 and world.journal.sends()[0]["family"] == "HOTEL_AVAILABILITY"
    made, public = record(raw=b"package of hotel-availability 1"), CONFIG["registration"]["public_url"]
    assert world.chain.sent == [("registerWasm", [made["keccak256"], made["url"], "HOTEL_AVAILABILITY", ADDRESS, f"{public}/skor/{HOTEL}"])]


def test_a_dry_run_sends_and_records_nothing(world):
    world.chain.allowance = 0
    assert world.register(world.add(), live=False) is None
    world.chain.allowance = 10**9
    assert world.register(f"{HOTEL}-v1", live=False) is None
    assert not world.chain.sent and not world.journal.path.exists()


def test_the_dry_call_comes_before_the_transaction(world):
    world.register(world.add())
    verbs = [c[1] for c in world.chain.commands if c[1] == "send" or (c[1] == "call" and str(c[3]).startswith("registerWasm"))]
    assert verbs == ["call", "send"]


def test_nothing_is_registered_twice(world):
    name = world.add()
    world.register(name)
    world.clock.wait(hours=5)
    with pytest.raises(Refused, match="same adapter"):
        world.register(name)
    copy = world.add(version=2, keccak256=record(raw=b"package of hotel-availability 1")["keccak256"])
    with pytest.raises(Refused, match="same adapter"):
        world.register(copy)
    assert world.chain.names() == ["registerWasm"]


def test_a_package_the_node_already_lists_is_not_sent(world):
    name = world.add()
    world.node.listed = {record(raw=b"package of hotel-availability 1")["keccak256"]: 1999}
    with pytest.raises(Refused, match="1999"):
        world.register(name)
    assert not world.chain.sent


def test_a_quiet_chain_still_takes_the_tip(world):
    world.chain.base_fee, world.chain.balance = 302_712, 0  # Sepolia on 25 December 2026; the bond is minted on the way
    assert world.register(world.add())["id"] == 2100 and world.chain.names() == ["mint", "registerWasm"]


def test_no_intent_is_left_when_the_fee_cannot_be_read(world):
    world.chain.base_fee = None
    with pytest.raises(Refused, match="base-fee"):
        world.register(world.add())
    assert not world.chain.sent and world.journal.open() is None


# --- a crash between the intent and the receipt ---

def test_the_intent_is_on_disk_before_the_transaction(world):
    seen = []
    world.chain.watch = lambda signature: seen.append([r["kind"] for r in world.journal.rows()])
    world.register(world.add())
    assert seen == [["intent"]]


def test_a_mined_transaction_without_receipt_is_found_on_the_chain(world):
    name, other = world.add(), world.add(CREDIT)
    world.chain.fault = "after"
    with pytest.raises(Refused):
        world.register(name)
    world.chain.fault = None
    assert world.journal.open()["name"] == name
    with pytest.raises(daftar.NotYet, match="still at the endpoint"):
        world.register(other)  # settles the first one on its way
    world.clock.wait(minutes=30)
    assert world.register(other)["id"] == 2101
    assert [(s["name"], s["id"]) for s in world.journal.sends()] == [(name, 2100), (other, 2101)]
    assert world.chain.names() == ["registerWasm"] * 2


def test_a_lost_transaction_is_repeated_with_the_same_nonce_only(world):
    name, other = world.add(), world.add(CREDIT)
    world.chain.fault = "before"
    with pytest.raises(Refused):
        world.register(name)
    world.chain.fault = None
    with pytest.raises(daftar.NotYet, match="no known result"):
        world.register(name, live=False)
    for one in (name, other):
        with pytest.raises(daftar.NotYet, match="not settled"):
            world.register(one)
    world.clock.wait(minutes=31)
    with pytest.raises(daftar.NotYet, match="has to be sent first"):
        world.register(other)
    assert world.register(name)["id"] == 2100
    assert [r["nonce"] for r in world.journal.rows("intent")] == [7, 7] and len(world.journal.sends()) == 1


def test_a_nonce_used_by_another_transaction_closes_the_intent(world):
    name = world.add()
    world.chain.fault = "before"
    with pytest.raises(Refused):
        world.register(name)
    world.chain.fault, world.chain.nonce = None, 8
    world.clock.wait(minutes=31)
    assert world.register(name)["id"] == 2100
    assert [r["kind"] for r in world.journal.rows()] == ["intent", "failed", "intent", "result"]


def test_a_revert_is_no_registration(world):
    name = world.add()
    world.chain.fault = "revert"
    with pytest.raises(Refused):
        world.register(name)
    assert world.journal.open() is None and world.journal.sends() == []


# --- pairs, gap, last day ---

def test_the_second_of_a_pair_waits_for_the_first_endpoint(world):
    world.register(world.add())
    with pytest.raises(daftar.NotYet, match="still at the endpoint"):
        world.register(world.add(CREDIT))
    world.journal.add("status", name=f"{HOTEL}-v1", id=2100, status="pending", stage="registered_eligible", outcome=None)
    with pytest.raises(daftar.NotYet):
        world.register(f"{CREDIT}-v1")
    world.journal.add("status", name=f"{HOTEL}-v1", id=2100, status="pending", stage="awaiting_compatible_material", outcome=None)
    assert world.register(f"{CREDIT}-v1")


def test_or_goes_after_half_an_hour(world):
    world.register(world.add())
    world.clock.wait(minutes=29)
    with pytest.raises(daftar.NotYet):
        world.register(world.add(CREDIT))
    world.clock.wait(minutes=1)
    assert world.register(f"{CREDIT}-v1")


def test_the_third_waits_three_hours_from_the_second(world):
    world.register(world.add())
    world.clock.wait(minutes=45)
    world.register(world.add(CREDIT))
    world.clock.wait(hours=2, minutes=59)
    with pytest.raises(daftar.NotYet, match="next pair"):
        world.register(world.add(CLOUD))
    world.clock.wait(minutes=1)
    assert world.register(f"{CLOUD}-v1")
    world.clock.wait(minutes=30)
    assert world.register(world.add(FLIGHT))


def test_no_registration_after_the_last_day_or_the_last_attempt(world):
    name, rule = world.add(), CONFIG["registration"]
    world.clock.now = dt.datetime.fromisoformat("2026-12-29T12:01:00+08:00")
    with pytest.raises(Refused, match="closed"):
        world.register(name)
    world.clock.now = dt.datetime.fromisoformat("2026-12-29T11:59:00+08:00")
    assert world.register(name)
    earlier = [{"name": str(n), "at": f"2026-12-{10 + n}T00:00:00+00:00"} for n in range(rule["attempts_max"])]
    with pytest.raises(Refused, match="attempts"):
        daftar.window(earlier, True, world.clock.now, rule)
    daftar.window(earlier[1:], True, world.clock.now, rule)


def test_one_adapter_of_a_family_at_a_time(world):
    world.register(world.add())
    world.clock.wait(hours=4)
    second = world.add(version=2)
    for status, outcome in (("pending", None), ("active", "won")):
        world.journal.add("status", name=f"{HOTEL}-v1", id=2100, status=status, stage="x", outcome=outcome)
        with pytest.raises(Refused, match="same family"):
            world.register(second)
    world.journal.add("status", name=f"{HOTEL}-v1", id=2100, status="rejected", stage="rejected", outcome="technical")
    assert world.register(second)


# --- the record ---

def deep(**change):
    made = record()
    return {k: made[k] | v for k, v in change.items()}


@pytest.mark.parametrize("change, message", [
    ({"family": "HOTEL_AVAILABILITY_GENERAL"}, "not the family name"),
    ({"verdict": "fail: too unlikely to win"}, "local gate"),
    ({"version": 3}, "version 3"),
    ({"url": "https://example.org/hotel-availability-v1.safetensors"}, "public address"),
    (deep(gate={"probability": 0.69}), "below the gate"),
    (deep(gate={"base_accuracy": 0.95}), "good enough"),
    (deep(gate={"pairs": 299}), "299"),
    ({"engine_check": {"same": False}}, "engine"),
    (deep(training={"steps_planned": 20}), "trial"),
    (deep(training={"shared_start": {"steps": 60}}), "trial"),
])
def test_a_record_that_may_not_be_registered(world, change, message):
    name = world.add()
    path = world.desk.records / f"{name}.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | change))
    with pytest.raises(Refused, match=message):
        world.register(name)
    assert not world.chain.commands and not world.journal.path.exists()


def test_a_run_cut_by_the_time_limit_is_not_a_trial():
    assert not daftar.is_trial({"steps": 250, "steps_planned": 300, "shared_start": {"steps": 1500}}, CONFIG)


def test_a_family_outside_set_a_or_switched_off(world):
    made = record() | {"family": "CRYPTO_PRICE"}
    assert daftar.record_problems("crypto-price-v1", made, CONFIG)
    off = CONFIG | {"families": [f | {"active": f["slug"] != HOTEL} for f in CONFIG["families"]]}
    assert daftar.record_problems(f"{HOTEL}-v1", record(), CONFIG) == []
    assert "switched off" in daftar.record_problems(f"{HOTEL}-v1", record(), off)[0]


# --- the outside ---

def test_other_bytes_or_another_adapter_on_the_public_server(world):
    name = world.add()
    url, score = record()["url"], f"{CONFIG['registration']['public_url']}/skor/{HOTEL}"
    good, world.node.files[url] = world.node.files[url], b"other"
    with pytest.raises(Refused, match="other bytes"):
        world.register(name)
    world.node.files[url] = good
    for reply, message in (({"results": [{"score": 1}, {"score": 1}], "adapter_hash": "00"}, "another adapter"), ({"error": "busy"}, "small batch"),
                           ({"results": [{"score": 1}, {"error": "x"}], "adapter_hash": "00"}, "small batch")):
        world.node.scores[score] = reply
        with pytest.raises(Refused, match=message):
            world.register(name)
    assert not world.chain.sent


def test_the_opponent_must_be_the_one_that_was_measured(world):
    name = world.add()
    world.node.champions["HOTEL_AVAILABILITY"] = {"registration_id": 1021}
    with pytest.raises(Refused, match="export it again"):
        world.register(name)
    assert world.register(world.add(version=2, opponent="registration-1021.safetensors"))


@pytest.mark.parametrize("script", [None, "raise SystemExit(1)", "raise SystemExit(2)"])
def test_sets_that_are_not_proven_apart_stop_everything(world, tmp_path, script):
    (tmp_path / "apart.py").write_text(script or "")
    if script is None:
        world.desk.separation = None
    with pytest.raises(Refused, match="intent sets|GANTANG_SEPARATION"):
        world.register(world.add())
    assert not world.chain.sent


def test_another_chain_is_refused(world):
    world.chain.id = 1
    with pytest.raises(Refused, match="chain 1"):
        world.register(world.add())
    assert not world.chain.sent


def test_a_foreign_key_an_empty_wallet_or_no_lock(world):
    name = world.add()
    world.desk.address = "0x" + "cd" * 20
    with pytest.raises(Refused, match="key does not belong"):
        world.register(name)
    world.desk.address, world.chain.gas = ADDRESS, SETTINGS["gas_min_wei"] - 1
    with pytest.raises(Refused, match="wei"):
        world.register(name)
    world.chain.gas, world.desk.lock = 10**17, None
    with pytest.raises(Refused, match="LOCK"):
        world.register(name)
    assert not world.chain.sent


def test_the_bond_is_minted_and_approved_only_when_needed(world):
    world.chain.balance = world.chain.allowance = 0
    world.register(world.add())
    world.clock.wait(minutes=30)
    world.register(world.add(CREDIT))
    assert world.chain.names() == ["mint", "approve", "registerWasm", "registerWasm"]


def test_the_owner_stops_every_transaction(world, tmp_path):
    world.chain.balance = 0
    (tmp_path / "henti").touch()
    with pytest.raises(daftar.Stopped):
        world.register(world.add())
    (tmp_path / "henti").unlink()
    (tmp_path / "apart.py").write_text(f"open({str(tmp_path / 'henti')!r}, 'w')")  # the stop comes during the checks
    with pytest.raises(daftar.Stopped):
        world.register(f"{HOTEL}-v1")
    assert not world.chain.sent
    (tmp_path / "apart.py").write_text("")
    (tmp_path / "henti").unlink()
    world.chain.watch = lambda signature: (tmp_path / "henti").touch()  # the stop comes while the bond is paid
    with pytest.raises(daftar.Stopped):
        world.register(f"{HOTEL}-v1")
    assert world.chain.names() == ["mint"] and not world.journal.path.exists()


def test_the_key_never_leaves(world, capfd):
    world.chain.fault = "before"  # the stand-in repeats its arguments, key included
    with pytest.raises(Refused) as caught:
        world.register(world.add())
    text = str(caught.value) + world.journal.path.read_text() + "".join(capfd.readouterr())
    assert KEY[2:] not in text and "<key>" in str(caught.value)


def test_the_wallet_file(tmp_path):
    path = tmp_path / "w.json"
    path.write_text(json.dumps({"kunci": KEY[2:], "alamat": ADDRESS}))
    assert rantai.wallet(path, SETTINGS) == (ADDRESS, KEY)
    path.write_text(json.dumps({"kunci": "short", "alamat": ADDRESS}))
    with pytest.raises(Refused, match="none of") as caught:
        rantai.wallet(path, SETTINGS)
    assert "short" not in str(caught.value)


def test_a_real_event_is_read():
    """A log of the live contract, with its data cut after the hash."""
    log = {"topics": ["0xb529", "0x0000000000000000000000000000000000000000000000000000000000000836"],
           "data": "0x00000000000000000000000000000000000000000000000000000000000000a0798e59bd9ac3d0ea474a2fcfc1b16528d78e453afaa9ef16fcf31d0bc6ec3783" + "00" * 32}
    assert rantai.read_event(log) == {"id": 2102, "keccak256": "0x798e59bd9ac3d0ea474a2fcfc1b16528d78e453afaa9ef16fcf31d0bc6ec3783"}


# --- reading the node ---

class Reply:
    def __init__(self, raw):
        self.raw = raw

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def read(self, most):
        return self.raw[:most]


def test_only_public_https_hosts_and_limited_sizes():
    def where(address):
        return lambda *a, **k: [(0, 0, 0, "", (address, 443))]

    from penilai import nod
    nod.public("https://example.org/x", where("93.184.216.34"))
    for url, address in (("http://example.org/", "93.184.216.34"), ("https://example.org/", "127.0.0.1"), ("https://example.org/", "10.0.0.8")):
        with pytest.raises(Refused):
            nod.public(url, where(address))
    small = Node(SETTINGS | {"package_bytes_max": 4}, lambda *a, **k: Reply(b"12345"), lambda url: None)
    with pytest.raises(Refused, match="more than 4"):
        small.package("https://example.org/x")
    with pytest.raises(Refused, match="redirect"):
        nod.NoRedirect().redirect_request(type("Request", (), {"full_url": "https://example.org/x"}), None, 302, "", {}, "https://other/")


def test_the_nodes_real_answers():
    folder = pathlib.Path(__file__).parent / "fikstur" / "nod"
    node = Node(SETTINGS, lambda request, timeout: Reply((folder / request.full_url.rpartition("/")[2].replace("?", "-")).with_suffix(".json").read_bytes()), lambda url: None)
    assert node.champion("SOCIAL_BOT_DETECTION")["registration_id"] == 1021
    assert node.champion("HOTEL_AVAILABILITY") is None
    assert node.ours(ADDRESS) == {"0x9bc6d7064c750dbc862c20ee2a4b2ef7c5fa0db32972d82ea7680559ebc27e2e": 80}


def test_an_opponent_is_fetched_only_with_the_right_bytes(world, tmp_path):
    from penilai import nod
    world.node.files["https://example.org/r"] = b"rival"
    wanted = {"name": "registration-9.safetensors", "url": "https://example.org/r", "sha256": hashlib.sha256(b"rival").hexdigest()}
    assert nod.fetch(world.node, wanted, tmp_path / "lawan").read_bytes() == b"rival"
    world.node.files["https://example.org/r"] = b"changed"
    with pytest.raises(Refused, match="other bytes"):
        nod.fetch(world.node, wanted, tmp_path / "lawan")


def test_the_journal_survives_a_restart(tmp_path):
    first = Journal(tmp_path / "j.jsonl")
    first.add("intent", name="a-v1", family="A", keccak256="0x1", nonce=1, block=1)
    assert Journal(tmp_path / "j.jsonl").open()["name"] == "a-v1"
