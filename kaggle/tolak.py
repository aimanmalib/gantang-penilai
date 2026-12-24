"""The only door to Kaggle: private GPU kernels named `<prefix>*`, never more than eight hours in total.

  python3 kaggle/tolak.py jam                                       hours used, weekly quota left, GPU kernels running
  python3 kaggle/tolak.py hantar <name> <payload> --jam 0.3 [--dari <earlier name>] [--hidup] [-- args]   without --hidup nothing is pushed
  python3 kaggle/tolak.py tuai <name> --ke <folder>                 status; when finished, download and book the hours

The account is shared with other projects. A push is refused while any other GPU kernel of the account runs or its state
is unknown, and when the weekly quota left is smaller than the request. Hours are reserved in the ledger before the push
and replaced by the measured time afterwards, so an interrupted push still counts.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import fcntl
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from concurrent import futures

ROOT = pathlib.Path(__file__).resolve().parent.parent
HARD_MAX_HOURS = 8.0  # not configurable upwards: min() with the config value
SERVICE = "https://api.kaggle.com/v1/kernels.KernelsApiService/"
FINISHED = {"COMPLETE", "ERROR", "CANCEL_ACKNOWLEDGED"}


class Refused(RuntimeError):
    """The push would break a rule; nothing was sent."""


class ApiError(RuntimeError):
    def __init__(self, method: str, code: int, text: str):
        super().__init__(f"{method}: HTTP {code} {text}")
        self.code = code


def call(method: str, body: dict) -> dict:
    token = (pathlib.Path.home() / ".kaggle" / "access_token").read_text().strip()
    request = urllib.request.Request(SERVICE + method, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": f"Bearer {token}", "User-Agent": "python"})
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as e:
        raise ApiError(method, e.code, e.read()[:300].decode("utf-8", "replace")) from None


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def seconds(value: str | None) -> float:
    return float((value or "0s").rstrip("s"))


class Ledger:
    """Append-only JSONL: `reserve` before a push, then `done` with the measured hours or `void` when Kaggle rejected it."""

    def __init__(self, path: pathlib.Path):
        self.path = path

    def rows(self) -> list[dict]:
        return [json.loads(x) for x in self.path.read_text().splitlines() if x.strip()] if self.path.exists() else []

    def add(self, **row) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps({"at": now().isoformat(timespec="seconds"), **row}) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def runs(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for row in self.rows():
            out.setdefault(row["run"], {}).update(row)
        return out

    def hours(self) -> float:
        return sum(0.0 if r["event"] == "void" else float(r["hours"]) for r in self.runs().values())


class Door:
    def __init__(self, config: dict, state: pathlib.Path, api=call, clock=now):
        self.config, self.kaggle, self.api, self.clock = config, config["kaggle"], api, clock
        self.state, self.ledger = state, Ledger(state / "gpu.jsonl")
        self.max_hours = min(HARD_MAX_HOURS, float(config["training"]["gpu_hours_total_max"]))

    def kernels(self) -> list[dict]:
        listed = self.api("ListKernels", {"group": "PROFILE", "pageSize": self.kaggle["list_size"], "sortBy": "DATE_RUN"}).get("kernels")
        if not listed:
            raise Refused("the account's kernel list is empty, so nothing can be checked")
        return listed

    def running_gpu(self, listed: list[dict]) -> list[str]:
        """GPU kernels that have not finished. A missing status means queued; a kernel that cannot be read counts as running."""
        since = (self.clock() - dt.timedelta(hours=self.kaggle["recent_hours"])).isoformat()[:19]
        recent = [k["ref"] for k in listed if not k.get("lastRunTime") or k["lastRunTime"][:19] >= since]
        with futures.ThreadPoolExecutor(self.kaggle["parallel_reads"]) as pool:
            return [ref for ref, busy in zip(recent, pool.map(self.is_busy, recent), strict=True) if busy]

    def is_busy(self, ref: str) -> bool:
        user, _, slug = ref.partition("/")
        who = {"userName": user, "kernelSlug": slug}
        try:
            if self.api("GetKernelSessionStatus", who).get("status", "QUEUED") in FINISHED:
                return False
            metadata = self.api("GetKernel", who).get("metadata")
            return metadata is None or bool(metadata.get("enableGpu"))
        except ApiError:
            return True

    def quota_left(self) -> float:
        q = self.api("GetAcceleratorQuotaStatistics", {}).get("gpuQuota") or {}
        return (seconds(q.get("totalTimeAllowed")) - seconds(q.get("timeUsed")) - seconds(q.get("timeReserved"))) / 3600

    def check(self, name: str, hours: float, earlier: str | None = None) -> str:
        """Every rule, before anything is sent. Returns the kernel reference."""
        for given in filter(None, (name, earlier)):
            if not re.fullmatch(re.escape(self.kaggle["name_prefix"]) + r"[a-z0-9]+(-[a-z0-9]+)*", given):
                raise Refused(f"{given}: a kernel name starts with {self.kaggle['name_prefix']}")
        if earlier == name:
            raise Refused(f"{name}: a kernel cannot read its own output, choose another name")
        if not hours > 0:
            raise Refused("the time limit must be positive")
        used = self.ledger.hours()
        if used + hours > self.max_hours + 1e-9:
            raise Refused(f"{used:.2f} h used + {hours:.2f} h asked is over the limit of {self.max_hours:g} h")
        listed = self.kernels()
        busy = self.running_gpu(listed)
        if busy:
            raise Refused("a GPU kernel of this account is still running: " + ", ".join(busy))
        left = self.quota_left()
        if left < hours:
            raise Refused(f"the weekly quota has {left:.2f} h left, {hours:.2f} h asked")
        return listed[0]["ref"].partition("/")[0] + "/" + name

    def source(self, payload: pathlib.Path, hours: float, args: list[str], earlier: str | None = None) -> str:
        kit, k = self.config["kit"], self.kaggle
        params = {
            "kit_repo": kit["repo"], "kit_commit": kit["commit"], "foundation_repo": kit["foundation_repo"],
            "foundation_release": kit["foundation_release"], "foundation_sha256": kit["foundation_sha256"],
            "torch": k["torch"], "torch_index": k["torch_index"], "seconds": int(hours * 3600), "closing_seconds": k["closing_seconds"],
            "args": args, "earlier": earlier, "payload_name": payload.name, "payload": base64.b64encode(payload.read_bytes()).decode()}
        template = (ROOT / "kaggle" / "kernel.py").read_text()
        if template.count("\nPARAMS = {}\n") != 1:
            raise Refused("kernel.py has no PARAMS line to fill")
        text = template.replace("\nPARAMS = {}\n", f"\nPARAMS = {params!r}\n")
        if len(text.encode()) >= k["source_bytes_max"]:
            raise Refused(f"the kernel source is {len(text.encode())} bytes, limit {k['source_bytes_max']}")
        return text

    def push(self, name: str, payload: pathlib.Path, hours: float, args: list[str], live: bool, earlier: str | None = None) -> dict:
        self.state.mkdir(parents=True, exist_ok=True)
        with (self.state / "gpu.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            text, ref = self.source(payload, hours, args, earlier), self.check(name, hours, earlier)
            if not live:
                return {"dry": True, "kernel": ref, "hours": hours, "bytes": len(text.encode())}
            run = f"{name}@{self.clock().strftime('%Y%m%dT%H%M%SZ')}"
            self.ledger.add(event="reserve", run=run, kernel=ref, hours=hours, payload=payload.name)
            user = ref.partition("/")[0]
            try:
                reply = self.api("SaveKernel", {
                    "kernelDataSources": [f"{user}/{earlier}"] if earlier else [],
                    "slug": ref, "newTitle": name, "text": text, "language": "python", "kernelType": "script", "isPrivate": True,
                    "enableGpu": True, "enableTpu": False, "enableInternet": True, "machineShape": self.kaggle["accelerator"],
                    "sessionTimeoutSeconds": int(hours * 3600)})
            except ApiError as e:
                if 400 <= e.code < 500 and e.code not in (408, 429):  # rejected outright: no session was created
                    self.ledger.add(event="void", run=run, reason=str(e)[:200])
                raise
            if reply.get("error"):
                self.ledger.add(event="void", run=run, reason=str(reply["error"])[:200])
                raise Refused(f"Kaggle: {reply['error']}")
        user, _, slug = ref.partition("/")
        if self.api("GetKernel", {"userName": user, "kernelSlug": slug})["metadata"].get("isPrivate") is not True:
            raise RuntimeError(f"{ref} is not private after the push")
        return {"run": run, "kernel": ref, "version": reply.get("versionNumber")}

    def collect(self, name: str, folder: pathlib.Path, fetch) -> dict:
        """Status of the last run; when finished, its files in `folder` and its measured hours in the ledger."""
        runs = [(k, r) for k, r in self.ledger.runs().items() if k.startswith(name + "@") and r["event"] != "void"]
        if not runs:
            raise Refused(f"{name}: no run in the ledger")
        run, row = runs[-1]
        user, _, slug = row["kernel"].partition("/")
        who = {"userName": user, "kernelSlug": slug}
        status = self.api("GetKernelSessionStatus", who).get("status", "QUEUED")
        if status not in FINISHED:
            return {"run": run, "status": status}
        out = self.api("ListKernelSessionOutput", who)
        files, page = list(out.get("files") or []), out.get("nextPageToken")
        while page:
            more = self.api("ListKernelSessionOutput", {**who, "pageToken": page})
            files, page = files + list(more.get("files") or []), more.get("nextPageToken")
        folder.mkdir(parents=True, exist_ok=True)
        root = folder.resolve()
        names = []
        for f in files:
            target = (root / f["fileName"]).resolve()
            if not target.is_relative_to(root):
                raise RuntimeError(f"output name leaves the folder: {f['fileName']}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fetch(f["url"]))
            names.append(f["fileName"])
        log = out.get("log") or ""
        (folder / "log.json").write_text(log)
        hours = log_hours(log)
        if row["event"] == "reserve" and hours is not None:
            self.ledger.add(event="done", run=run, hours=hours, status=status)
        return {"run": run, "status": status, "hours": hours if hours is not None else row["hours"], "files": names}


def log_hours(log: str) -> float | None:
    """Session length from the last log line; None when the log cannot be read (the reservation then stays booked)."""
    try:
        return round(max(float(x["time"]) for x in json.loads(log)) / 3600, 4)
    except (ValueError, KeyError, TypeError):
        return None


def fetch_url(url: str) -> bytes:
    if not url.startswith("https://"):
        raise RuntimeError("output address is not https")
    with urllib.request.urlopen(url, timeout=300) as reply:
        return reply.read()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("jam")
    push = sub.add_parser("hantar")
    push.add_argument("name")
    push.add_argument("payload", type=pathlib.Path)
    push.add_argument("--jam", type=float, required=True, help="time limit in hours, reserved in full")
    push.add_argument("--dari", help="earlier kernel of ours whose output the payload reads (env MASUK)")
    push.add_argument("--hidup", action="store_true", help="really push")
    collect = sub.add_parser("tuai")
    collect.add_argument("name")
    collect.add_argument("--ke", type=pathlib.Path, required=True)
    # argparse gives words after `--` to the wrong place when options stand before them, so they are taken off first.
    cut = argv.index("--") if "--" in argv else len(argv)
    ours, for_payload = argv[:cut], argv[cut + 1:]
    a = parser.parse_args(ours)
    door = Door(json.loads((ROOT / "config" / "latihan.json").read_text()), ROOT / "state")
    try:
        if a.action == "jam":
            result = {"used_h": round(door.ledger.hours(), 3), "limit_h": door.max_hours, "weekly_quota_left_h": round(door.quota_left(), 2),
                      "running": door.running_gpu(door.kernels())}
        elif a.action == "hantar":
            result = door.push(a.name, a.payload, a.jam, for_payload, a.hidup, a.dari)
        else:
            result = door.collect(a.name, a.ke, fetch_url)
    except Refused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
