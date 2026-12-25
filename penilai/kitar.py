"""One round of the queue: collect, export, publish, register, train. A timer starts it every ten minutes (scripts/kitar.sh).

  python -m penilai.kitar                one round
  python -m penilai.kitar --kering       says what a round would start; starts, sends and records nothing
  python -m penilai.kitar ulang <slug>   allow a new version after the node refused one for a technical reason that is now repaired

Every round reads the state from the disk, does what is due and ends; nothing waits. A step that fails is printed and the next one goes on, so missing gas
never holds up training. Files under state/:

  keluar/<kernel>/     output of a training kernel         kerja/<time>/     one export job (penilai/kerja.py)
  adapter/             packages and records that came back  terbit/<name>     the package is on the public server
  adapter.jsonl        the journal (penilai/lejar.py)       henti-latihan    the first adapters all lost: no new training
  gelombang-<n>-siap   every family of the wave is registered or settled    gelombang-<n>-diputuskan   and the node decided about each

Environment, besides that of penilai/daftar.py: GANTANG_RUNNER (command that runs a job on another machine; gets --dari, --ke and the command),
GANTANG_PUBLISH (gets the path of a package and puts it on the server), GANTANG_NOTIFY (gets a message and a level).
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import math
import os
import pathlib
import shlex
import subprocess
import sys
from collections.abc import Callable

from penilai import daftar, kerja, latih, nilai, pantau, tetapan
from penilai.rantai import Refused

PLAN = tetapan.ROOT / "config" / "barisan.json"
SUFFIXES = ("", "-b", "-c", "-d", "-e")


def load_door():
    """kaggle/tolak.py, which holds every rule about the GPU account. It is a script, not a package."""
    spec = importlib.util.spec_from_file_location("tolak", tetapan.ROOT / "kaggle" / "tolak.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclasses.dataclass
class Round:
    config: dict
    plan: dict
    state: pathlib.Path
    desk: daftar.Desk
    jobs: kerja.Jobs
    kaggle: object  # the module kaggle/tolak.py
    door: object  # its Door
    live: bool = True
    publish: str | None = None
    notify: str | None = None
    out: Callable = print
    generators: pathlib.Path = tetapan.ROOT / "penjana"

    @property
    def journal(self):
        return self.desk.journal

    @property
    def families(self) -> list[dict]:
        return [f for f in self.config["families"] if f["active"]]

    @property
    def stopped(self) -> bool:
        return (self.state / "henti-latihan").exists()

    @property
    def closed(self) -> bool:
        return self.desk.now() >= dt.datetime.fromisoformat(self.desk.rule["closes_at"])

    def tell(self, text: str, level: str = "info") -> None:
        self.out(f"kitar: {text}")
        if self.notify and self.live:
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                subprocess.run([self.notify, f"gantang-penilai: {text}", level], capture_output=True, timeout=60, check=False)

    # --- training ---

    def names(self, entry: dict) -> list[str]:
        return [entry["name"] + s for s in SUFFIXES[:self.plan["continue_max"] + 1]]

    def pushed(self, entry: dict) -> list[str]:
        """Kernels of this entry that were pushed, or may have been."""
        started = {run.partition("@")[0] for run, row in self.door.ledger.runs().items() if row["event"] != "void"}
        return [n for n in self.names(entry) if n in started]

    def collected(self, name: str) -> bool:
        return (self.state / "keluar" / name / "status.json").exists()

    def parts(self, name: str) -> dict[str, str]:
        """What the session said about each of its parts; empty when the kernel left nothing."""
        path = self.state / "keluar" / name / "keluar" / "session.json"
        return json.loads(path.read_text())["parts"] if path.exists() else {}

    def said(self, entry: dict) -> dict[str, str]:
        """The last word about each family of the entry, over the kernels that continued it."""
        words = {}
        for name in self.pushed(entry):
            words |= {s: w for s, w in self.parts(name).items() if s in entry["families"]}
        return words

    def unfinished(self, entry: dict) -> list[str]:
        words = self.said(entry)
        return [s for s in entry["families"] if not words.get(s, "").startswith(("finished", "skipped"))]

    def given_up(self, entry: dict) -> bool:
        pushed = self.pushed(entry)
        return len(pushed) == len(self.names(entry)) and self.collected(pushed[-1]) and bool(self.unfinished(entry))

    def collect_kernels(self) -> None:
        for entry in self.plan["kernels"]:
            for name in self.pushed(entry):
                if self.collected(name):
                    continue
                folder = self.state / "keluar" / name
                try:
                    found = self.door.collect(name, folder, self.kaggle.fetch_url)
                except self.kaggle.ApiError as e:
                    if e.code not in (403, 404) or not self.is_old(name):
                        raise
                    found = {"status": "NEVER STARTED"}  # the push was cut off before Kaggle took it
                self.out(f"kitar: kernel {name}: {found['status']}")
                if found["status"] in self.kaggle.FINISHED or found["status"] == "NEVER STARTED":
                    nilai.write_json(folder / "status.json", found)
                    self.tell(f"kernel {name} ended, {found['status']}: {self.parts(name) or 'no result'}")

    def is_old(self, name: str) -> bool:
        pushed = [row["at"] for run, row in self.door.ledger.runs().items() if run.startswith(name + "@")]
        return self.desk.now() - dt.datetime.fromisoformat(pushed[-1]) > dt.timedelta(minutes=self.desk.settings["settle_minutes"])

    def train(self) -> None:
        """Pushes the next kernel, one at a time."""
        if self.stopped or self.closed:
            return self.out("kitar: no new training: " + ("the first adapters all lost" if self.stopped else "registration is closed"))
        source = None  # the last kernel whose shared start can be used
        for entry in self.plan["kernels"]:
            pushed = self.pushed(entry)
            if pushed and not self.collected(pushed[-1]):
                return self.out(f"kitar: kernel {pushed[-1]} is not finished")
            for name in pushed:
                ended = json.loads((self.state / "keluar" / name / "status.json").read_text())["status"] if self.collected(name) else None
                if ended == "COMPLETE" and latih.checkpoint(self.state / "keluar" / name / "keluar" / tetapan.SHARED):
                    source = name
            left = self.unfinished(entry)
            if not left or self.given_up(entry):
                continue
            if lacking := [s for s in left if not (self.generators / f"{s.replace('-', '_')}.py").exists()]:
                return self.out(f"kitar: {entry['name']} waits for the generators of {', '.join(lacking)}")
            return self.push(self.names(entry)[len(pushed)], left, entry, source, fresh=bool(entry.get("fresh")) and not pushed)
        self.out("kitar: nothing left to train")

    def forecast(self, slugs: list[str], source: str | None) -> dt.timedelta:
        """How long a kernel for these families should take: the shared start alone, then the families side by side, one on each GPU."""
        rule, steps = self.plan["forecast"], self.config["training"]
        shared = 0 if source and self.parts(source).get(tetapan.SHARED) == "finished" else steps["shared_start_steps"]
        rounds = math.ceil(len(slugs) / rule["gpus"])
        family = steps["family_steps"] * rule["seconds_per_step"] + rule["seconds_per_family"]
        return dt.timedelta(seconds=rule["seconds_before"] + shared * rule["seconds_per_step"] + rounds * family)

    def push(self, name: str, slugs: list[str], entry: dict, source: str | None, fresh: bool) -> None:
        free = min(self.door.quota_left(), self.door.max_hours - self.door.ledger.hours())
        hours = min(entry["hours"], int(free * 100) / 100)
        if hours < entry["hours_min"]:
            return self.out(f"kitar: {name} waits: {free:.2f} GPU hours are free, at least {entry['hours_min']} are needed")
        payload = self.state / "latih.pyz"
        if self.live:
            latih.pack(payload)
            pushed = self.door.push(name, payload, hours, ["run", *slugs, *(["--fresh"] if fresh and source else [])], True, source)
            end = (self.desk.now() + self.forecast(slugs, source)).astimezone(dt.UTC)
            return self.tell(f"training started: {pushed['kernel']} for {', '.join(slugs)}, expected end {end:%d %b %H:%M} UTC, at most {hours:g} hours")
        self.out(f"kitar: would push {name} for {', '.join(slugs)}, {hours:g} hours, after {source or 'nothing'}")

    # --- export ---

    def trained(self) -> dict[str, pathlib.Path]:
        """The newest finished training of each family. A shortened trial is not one."""
        found = {}
        for entry in self.plan["kernels"]:
            for name in self.pushed(entry):
                folder = self.state / "keluar" / name / "keluar"
                for slug in (s for s, word in self.parts(name).items() if word == "finished" and s != tetapan.SHARED):
                    run, shared = (json.loads((folder / s / "run.json").read_text()) for s in (slug, tetapan.SHARED))
                    if daftar.is_trial({"steps_planned": run["steps"], "shared_start": {"steps": shared["step"]}}, self.config):
                        self.out(f"kitar: {slug} in {name} is a shortened trial and is not exported")
                    else:
                        found[slug] = folder
        return found

    def records(self, slug: str) -> dict[int, dict]:
        found = {}
        for folder in (tetapan.ROOT / "rekod" / "adapter", self.state / "adapter"):
            for path in folder.glob(f"{slug}-v*.json"):
                found[int(path.stem.rpartition("-v")[2])] = json.loads(path.read_text())
        return found

    def wanted(self, slug: str, folder: pathlib.Path) -> tuple[int, dict | None] | None:
        """(version, adapter that is the opponent) when the training still needs an export."""
        identity = json.loads((folder / slug / "run.json").read_text())["identity"]
        records = self.records(slug)
        same = {n: r for n, r in records.items() if all(r["training"].get(k) == v for k, v in identity.items() if k not in ("slug", "steps"))}
        again = self.state / "ulang" / slug
        newest = same.get(max(same, default=0))
        if newest and (newest["verdict"] != "pass" or self.closed):
            return None
        send = next((s for s in self.journal.sends() if newest and s["name"] == f"{slug}-v{newest['version']}"), None)
        if send and not (again.exists() and (self.journal.last_status(send["id"]) or {}).get("outcome") == "technical"):
            return None
        champion = self.desk.node.champion(tetapan.family_name(self.config, slug))
        if champion and champion["author_address"].lower() == self.desk.address.lower():
            return None
        if newest and not send and newest["opponent"] == daftar.opponent_name(champion):
            return None
        return max(records, default=0) + 1, champion

    def collect_job(self) -> bool:
        """Whether the place for a job is free again."""
        if (one := self.jobs.uncounted()) is None:
            return True
        folder, job = one
        code = self.jobs.state(folder, job)
        if code == "running":
            self.out(f"kitar: export {folder.name} of {', '.join(job['versions'])} is running")
            return False
        result = self.jobs.collect(folder, job, self.state / "adapter", code)
        for name in result["found"]:
            record = json.loads((self.state / "adapter" / f"{name}.json").read_text())
            (self.state / "ulang" / name.rpartition("-v")[0]).unlink(missing_ok=True)
            self.tell(f"{name}: {record['verdict']}; probability {record['gate']['probability']}, accuracy {record['gate']['accuracy']:.3f}, "
                      f"foundation {record['gate']['base_accuracy']:.3f}, against {record['opponent']}")
        for slug, why in result["missing"].items():
            tries = self.jobs.failures(slug, job["versions"][slug])
            text = f"export of {slug} failed for a technical reason, try {tries}: {why} (exit code {code}, {folder.name}/log)"
            if tries >= self.plan["export"]["tries_max"]:
                self.tell(f"{text}; given up")
            else:
                self.out(f"kitar: {text}")
        if code == kerja.BUSY:
            self.out("kitar: no machine had room for the export; it is tried again")
        return True

    def export(self) -> None:
        if not self.collect_job():
            return
        if self.closed:
            return
        versions, opponents, base = {}, {}, None  # one job reads the output of one kernel; the rest goes with the next job
        for slug, folder in self.trained().items():
            if len(versions) == self.plan["export"]["families_max"] or base not in (None, folder):
                continue
            if (need := self.wanted(slug, folder)) is None or self.jobs.failures(slug, need[0]) >= self.plan["export"]["tries_max"]:
                continue
            versions[slug], base = need[0], folder
            if need[1]:
                opponents[slug] = self.rival(need[1])
        if not versions:
            return
        if not self.jobs.runner:
            return self.out(f"kitar: GANTANG_RUNNER is not set; {', '.join(versions)} wait for their export")
        if not self.live:
            return self.out(f"kitar: would export {versions}")
        folder = self.jobs.start(base, versions, opponents)
        self.out(f"kitar: export {folder.name} started for {versions}")

    def rival(self, champion: dict) -> dict:
        """Where the package that holds the family is, and the sha256 of its bytes after their registered hash was checked here."""
        kept = self.state / "lawan" / daftar.opponent_name(champion)
        if not kept.exists():
            raw = self.desk.node.package(champion["wasm_url"])
            if self.desk.cast.keccak(raw) != daftar.hash_text(champion["wasm_hash"]):
                raise Refused(f"the package of registration {champion['registration_id']} has another hash")
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_bytes(raw)
        return {"name": kept.name, "url": champion["wasm_url"], "sha256": hashlib.sha256(kept.read_bytes()).hexdigest()}

    # --- publishing and registering ---

    def ready(self) -> list[str]:
        """Newest version of each family that may be registered and was not, in the order of the configuration."""
        sent, names = {s["name"] for s in self.journal.sends()}, []
        for family in self.families:
            records = self.records(family["slug"])
            if not records or (record := records[max(records)])["verdict"] != "pass":
                continue
            name = f"{family['slug']}-v{max(records)}"
            if name in sent or not (self.state / "adapter" / f"{name}.safetensors").exists():
                continue
            if found := daftar.record_problems(name, record, self.config):
                self.out(f"kitar: {name} is not registered: {'; '.join(found)}")
                continue
            names.append(name)
        return names

    def put_online(self) -> None:
        for name in self.ready():
            mark = self.state / "terbit" / name
            if mark.exists():
                continue
            if not self.publish or not self.live:
                self.out(f"kitar: {name} waits to be published{'' if self.publish else ' (GANTANG_PUBLISH is not set)'}")
                continue
            done = subprocess.run([*shlex.split(self.publish), str(self.state / "adapter" / f"{name}.safetensors")], capture_output=True, text=True, timeout=300)
            if done.returncode:
                self.out(f"kitar: {name} was not published (exit code {done.returncode}): {(done.stderr or done.stdout).strip()[-300:]}")
                continue
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.touch()
            self.out(f"kitar: {name} published")

    def register(self) -> None:
        """At most one registration in a round."""
        if self.live and self.journal.open():
            self.desk.cast.guard(self.desk.address)
            with daftar.wallet_lock(self.desk.lock):
                interrupted = daftar.settle(self.desk)
            if interrupted:
                self.out(f"kitar: {interrupted} was interrupted and is sent again")
                return self.send(interrupted)
        for name in self.ready():
            if (self.state / "terbit" / name).exists() and self.send(name):
                return None
        return None

    def send(self, name: str) -> bool:
        """Whether the round is over for registrations: one was sent, or a rule says later."""
        try:
            row = daftar.register(self.desk, name, self.live, self.out)
        except daftar.NotYet as e:
            self.out(f"kitar: {name} waits: {e}")
            return True
        except daftar.Stopped:
            raise
        except (Refused, OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            self.out(f"kitar: {name} refused: {e if isinstance(e, Refused) else f'{type(e).__name__}: {e}'}")
            return self.journal.open() is not None
        if row:
            self.tell(f"{name} registered as {row['id']}")
        return row is not None

    # --- what others wait for ---

    def stop_rule(self) -> None:
        count = self.desk.rule["stop_after_first_losses"]
        if self.live and not self.stopped and self.journal.lost_from_the_start(count):
            names = [r["name"] for r in self.journal.quality()[:count]]
            (self.state / "henti-latihan").write_text(f"{self.desk.now().isoformat(timespec='seconds')} the first {count} decisions are losses: {', '.join(names)}\n")
            self.tell(f"the first {count} adapters all lost ({', '.join(names)}); no new training starts, everything else stays")

    def settled(self, slug: str) -> bool:
        """Nothing more happens to this family without a change by us: registered, refused by the gate, skipped, or given up."""
        if self.closed or any(s["id"] and s["name"].rpartition("-v")[0] == slug for s in self.journal.sends()):
            return True
        entries = [e for e in self.plan["kernels"] if slug in e["families"]]
        word = self.said(entries[-1]).get(slug, "") if entries else ""
        if word.startswith("skipped"):
            return True
        if word != "finished":
            busy = bool(entries) and any(not self.collected(n) for n in self.pushed(entries[-1]))
            return (self.stopped and not busy) or (bool(entries) and self.given_up(entries[-1]))
        if records := self.records(slug):
            folder = self.trained().get(slug)
            return records[max(records)]["verdict"] != "pass" and folder is not None and self.wanted(slug, folder) is None
        return self.jobs.failures(slug, 1) >= self.plan["export"]["tries_max"]

    def decided(self, slug: str) -> bool:
        sent = [s for s in self.journal.sends() if s["name"].rpartition("-v")[0] == slug]
        return all(s["id"] and (self.journal.last_status(s["id"]) or {}).get("outcome") for s in sent)

    def waves(self) -> None:
        for wave in sorted({f["wave"] for f in self.families}):
            slugs = [f["slug"] for f in self.families if f["wave"] == wave]
            ready = all(map(self.settled, slugs))
            for word, reached in (("siap", ready), ("diputuskan", ready and all(map(self.decided, slugs)))):
                mark = self.state / f"gelombang-{wave}-{word}"
                if reached and self.live and not mark.exists():
                    mark.write_text(self.desk.now().isoformat(timespec="seconds") + "\n")
                    self.tell(f"wave {wave}: {'every family is registered or settled' if word == 'siap' else 'the node decided about every registration'}")

    def poll(self) -> None:
        if self.live:
            pantau.poll(self.journal, self.desk.node, self.out)

    def go(self) -> int:
        """Every step on its own. Exit code 5 when the owner stopped outgoing actions, else 0: a refusal is news, not a fault of the timer."""
        code = 0
        for step in (self.poll, self.stop_rule, *([self.collect_kernels] if self.live else []), self.export, self.put_online, self.register, self.train, self.waves):
            try:
                step()
            except daftar.Stopped as e:
                self.out(f"kitar: {e}")
                code = daftar.STOPPED
            except Exception as e:  # one step never stops the others
                self.out(f"kitar: {step.__name__}: {self.desk.cast.blank(f'{type(e).__name__}: {e}') if self.desk.cast else type(e).__name__}")
        return code


def open_round(live: bool) -> Round:
    desk, plan, kaggle = daftar.open_desk(live), json.loads(PLAN.read_text()), load_door()
    known = {f["slug"] for f in desk.config["families"]}
    if unknown := [s for e in plan["kernels"] for s in e["families"] if s not in known]:
        raise Refused(f"config/barisan.json names families outside set A: {unknown}")
    if plan["continue_max"] >= len(SUFFIXES):
        raise Refused(f"continue_max is at most {len(SUFFIXES) - 1}")
    env = os.environ.get
    return Round(desk.config, plan, pantau.STATE, desk, kerja.Jobs(pantau.STATE / "kerja", env("GANTANG_RUNNER")), kaggle,
                 kaggle.Door(desk.config, pantau.STATE), live, env("GANTANG_PUBLISH"), env("GANTANG_NOTIFY"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kering", action="store_true", help="only say what would be started")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("ulang").add_argument("slug")
    args = parser.parse_args(argv)
    if args.command == "ulang":
        tetapan.family_name(tetapan.load(), args.slug)
        mark = pantau.STATE / "ulang" / args.slug
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.touch()
        return 0
    try:
        now = open_round(not args.kering)
    except Refused as e:
        print(f"kitar: refused: {e}", file=sys.stderr)
        return 3
    code = now.go()
    print(f"kitar: {now.desk.now().isoformat(timespec='seconds')} round done, exit {code}, {len(now.journal.sends())} registrations")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
