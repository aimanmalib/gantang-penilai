"""Work that outlives one round of the queue: exports on the lab server, started here and collected by a later round.

Every try has a folder of its own under state/kerja/, so what an interrupted export leaves behind never meets the next try:

  job.json   the adapters, their versions and opponents, the process    masuk/    what the machine gets    hasil/   what came back
  rc         exit code, written last    counted.json   the round has read it; which adapters came back and which did not
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import time

from penilai import nilai, tetapan

BUSY = 75  # exit code of the runner when no machine has room


def process_start(pid: int) -> str | None:
    """Start time of a living process. Together with the number it names one process, also after a restart of the machine."""
    try:
        stat = pathlib.Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
    except OSError:
        return None
    return None if stat[0] == "Z" else stat[19]


def committed_code(target: pathlib.Path) -> None:
    """What the machine runs is a commit, never a half-edited folder."""
    archive = subprocess.run(["git", "archive", "HEAD"], cwd=tetapan.ROOT, check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", str(target)], input=archive, check=True)


class Jobs:
    def __init__(self, folder: pathlib.Path, runner: str | None, clock=time.time, code=committed_code):
        self.folder, self.runner, self.clock, self.code = folder, runner, clock, code

    def all(self) -> list[tuple[pathlib.Path, dict]]:
        return [(p.parent, json.loads(p.read_text())) for p in sorted(self.folder.glob("*/job.json"))]

    def uncounted(self) -> tuple[pathlib.Path, dict] | None:
        return next(((f, job) for f, job in self.all() if not (f / "counted.json").exists()), None)

    def failures(self, slug: str, version: int) -> int:
        """Tries of this version that brought nothing back. A machine without room is not a try."""
        counted = [json.loads(p.read_text()) for p in self.folder.glob("*/counted.json")]
        return sum(slug in c["missing"] and c["versions"][slug] == version for c in counted)

    def start(self, run: pathlib.Path, wanted: dict[str, int], opponents: dict[str, dict]) -> pathlib.Path:
        """`wanted`: version for each family. `opponents`: `name`, `url` and `sha256` of the package that holds a family now; the machine fetches it itself."""
        folder = self.folder / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(self.clock()))
        inside = folder / "masuk"
        inside.mkdir(parents=True)
        self.code(inside)
        for slug in [tetapan.SHARED, *wanted]:
            shutil.copytree(run / slug, inside / "run" / slug, ignore=shutil.ignore_patterns("state.pt"))
        words = []
        for slug, version in wanted.items():
            word = f"{slug}:{version}"
            if slug in opponents:
                nilai.write_json(inside / "lawan" / f"{slug}.json", opponents[slug])
                word += f":lawan/{slug}.json"
            words.append(word)
        inner = "bash ukur/eksport.sh run " + " ".join(words)
        command = f"{self.runner} --dari {shlex.quote(str(inside))} --ke {shlex.quote(str(folder / 'hasil'))} -- {shlex.quote(inner)}"
        script = f"{command}; echo $? > rc.new; mv rc.new rc"
        job = {"versions": wanted, "opponents": {s: o["name"] for s, o in opponents.items()}, "at": int(self.clock()), "pid": 0, "process": None}
        nilai.write_json(folder / "job.json", job)  # before the start: a job nobody knows of could never be collected
        with (folder / "log").open("w") as log:  # a session of its own: the round that started it ends long before
            child = subprocess.Popen(["bash", "-c", script], cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        nilai.write_json(folder / "job.json", job | {"pid": child.pid, "process": process_start(child.pid)})
        return folder

    def state(self, folder: pathlib.Path, job: dict) -> int | str:
        """The exit code, `running`, or `lost` when the process went away without one."""
        if not (folder / "rc").exists():
            if job["process"] and process_start(job["pid"]) == job["process"]:
                return "running"
            if not (folder / "rc").exists():  # it may have ended between the two looks
                return "lost"
        return int((folder / "rc").read_text())

    def collect(self, folder: pathlib.Path, job: dict, target: pathlib.Path, code: int | str) -> dict:
        """Moves complete results into `target`, the package before its record. Anything else is `missing`: a technical failure, never a loss."""
        found, missing = [], {}
        for slug, version in job["versions"].items() if code != BUSY else ():
            name = f"{slug}-v{version}"
            package, record = folder / "hasil" / f"{name}.safetensors", folder / "hasil" / f"{name}.json"
            if why := broken(package, record, slug, version):
                missing[slug] = why
                continue
            target.mkdir(parents=True, exist_ok=True)
            for source in (package, record):
                draft = target / (source.name + ".new")
                shutil.copyfile(source, draft)
                os.replace(draft, target / source.name)
            found.append(name)
        result = {"exit": code, "versions": job["versions"], "found": found, "missing": missing}
        nilai.write_json(folder / "counted.json", result)
        shutil.rmtree(folder / "masuk", ignore_errors=True)
        return result


def broken(package: pathlib.Path, record: pathlib.Path, slug: str, version: int) -> str | None:
    if record.is_symlink() or package.is_symlink():
        return "a link instead of a file"
    if not record.exists():
        return "a package without a record: the export was interrupted" if package.exists() else "nothing came back"
    try:
        said = json.loads(record.read_text())
        fine = said["version"] == version and said["url"].endswith(f"/{slug}-v{version}.safetensors")
        same = said["sha256"] == hashlib.sha256(package.read_bytes()).hexdigest()
    except (OSError, ValueError, KeyError, TypeError) as e:
        return f"the record cannot be read: {type(e).__name__}"
    return None if fine and same else "the record is about another package"
