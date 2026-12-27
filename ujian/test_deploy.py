"""deploy.sh and terbit.sh with a pretend docker, curl, dig, df and score check: what they start, when they refuse, and that a bad release goes back."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCKER = r'''#!/bin/bash
echo "docker $*" >>"$FAKE/calls"
case "$1" in
  compose) echo "$IMAGE_TAG" >"$FAKE/running"; echo "$MODEL_DIR $ADAPTERS_DIR" >"$FAKE/mounts" ;;
  image) grep -qxF "${3#*:}" "$FAKE/images" ;;
  inspect) [ -s "$FAKE/running" ] || exit 1; if grep -qxF "$(cat "$FAKE/running")" "$FAKE/sick"; then echo unhealthy; else echo healthy; fi ;;
  exec) cat "$FAKE/route" 2>/dev/null ;;
  cp) cp "$2" "$FAKE/route" ;;
  *) : ;;
esac
'''
BUILD = '''#!/bin/bash
echo "build" >>"$FAKE/calls"
ls -A "${!#}" >"$FAKE/context"
echo "${3#*:}" >>"$FAKE/images"
'''
# The queue empties by one at every look.
CURL = r'''#!/bin/bash
echo "curl" >>"$FAKE/calls"
n=$(cat "$FAKE/queue"); [ "$n" = 0 ] || echo $((n - 1)) >"$FAKE/queue"
cat "$FAKE/health" 2>/dev/null || echo "{\"queue\":$n,\"queue_max\":4}"
'''
SCORES = 'import os, pathlib, sys\nfake = pathlib.Path(os.environ["FAKE"])\nsys.exit((fake / "running").read_text().strip() in (fake / "silent").read_text().split())\n'
CONF = ('BUILD=("$FAKE/bin/build")\nWAIT_S=0\nHEALTH_WAIT_S=0\nQUEUE_WAIT_S=0\nQUEUE_TRIES=5\nTRIES=2\nSHOWN_WAIT_S=0\nSHOWN_TRIES=2\n'
        'NOTIFY=("$FAKE/bin/notify")\nALIAS_CHECK=("$FAKE/bin/alias")\n')
NAME = "hotel-availability-v1.safetensors"


class Host:
    def __init__(self, folder):
        self.repo, self.fake = folder / "repo", folder / "fake"
        (self.fake / "bin").mkdir(parents=True)
        for name in ("images", "sick", "silent", "running", "calls"):
            (self.fake / name).touch()
        (self.fake / "queue").write_text("0")
        for name, text in {"docker": DOCKER, "build": BUILD, "curl": CURL}.items():
            self.tool(name, text)
        self.answers("dig", "192.0.2.1")
        self.answers("df", "Avail\n40G")
        self.tool("notify", '#!/bin/bash\necho "$1" >"$FAKE/told"\n')
        self.answers("alias", "ok")
        shutil.copytree(ROOT / "deploy", self.repo / "deploy")
        (self.repo / "ukur").mkdir()
        (self.repo / "ukur" / "skor_sama.py").write_text(SCORES)
        (self.repo / ".gitignore").write_text("state/\n")
        for path, text in {"deploy/host.conf": CONF, "skor/model/foundation.json": "{}"}.items():
            (self.repo / "state" / path).parent.mkdir(parents=True)
            (self.repo / "state" / path).write_text(text)
        self.adapters = self.repo / "state" / "skor" / "adapters"
        # Inside a git hook these variables would point at the real repository.
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env |= {"FAKE": str(self.fake), "PATH": f"{self.fake / 'bin'}:{os.environ['PATH']}"}
        self.git("init", "-q")

    def tool(self, name, text):
        path = self.fake / "bin" / name
        path.write_text(text)
        path.chmod(0o755)

    def answers(self, name, text):
        self.tool(name, f"#!/bin/bash\nprintf '%s\\n' '{text}'\n")

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
        return subprocess.run(["git", *identity, *args], cwd=self.repo, env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text):
        (self.repo / "note").write_text(text)
        self.git("add", "-A")
        self.git("commit", "-qm", text)
        return self.git("rev-parse", "--short=12", "HEAD")

    def run(self, script, *args):
        return subprocess.run(["bash", f"deploy/{script}", *map(str, args)], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)

    def read(self, name):
        path = self.fake / name
        return path.read_text().strip() if path.exists() else ""

    def recorded(self, name):
        return (self.repo / "state" / "deploy" / name).read_text().strip()

    def publish(self, body, name=NAME, **health):
        """Publishes a new package while the server gives this health report."""
        (self.fake / "health").write_text(json.dumps({"adapters": [], "refused": {}} | health, separators=(",", ":")))
        self.adapters.mkdir(exist_ok=True)
        package = self.repo / "state" / name
        package.write_text(body)
        return self.run("terbit.sh", package)


@pytest.fixture
def host(tmp_path):
    return Host(tmp_path)


def test_release_then_undo_and_undo_again(host):
    first = host.commit("one")
    done = host.run("deploy.sh")
    assert done.returncode == 0, done.stderr
    assert host.read("route") == (ROOT / "deploy" / "traefik.yaml").read_text().strip()
    assert host.read("mounts") == f"{host.repo}/state/skor/model {host.adapters}"
    assert "state" not in host.read("context").split()  # built from the commit, not from the folder
    second = host.commit("two")
    assert host.run("deploy.sh").returncode == 0
    assert (host.recorded("CURRENT"), host.recorded("PREVIOUS"), host.read("running")) == (second, first, second)
    assert f"create --name gantang-skor-undur --network none --label entri=2027-telegraph-season-ii-hackathon-part-2 gantang-skor:{first}" in host.read("calls")
    assert host.run("deploy.sh", "--undur").returncode == 0
    assert (host.recorded("CURRENT"), host.recorded("PREVIOUS"), host.read("running")) == (first, second, first)
    assert host.run("deploy.sh", "--undur").returncode == 0
    assert host.read("running") == second


@pytest.mark.parametrize("fault", ["sick", "silent"])
def test_a_bad_release_returns_to_the_last_good_one(host, fault):
    good = host.commit("one")
    assert host.run("deploy.sh").returncode == 0
    bad = host.commit("two")
    (host.fake / fault).write_text(bad + "\n")
    assert host.run("deploy.sh").returncode == 1
    assert (host.read("running"), host.recorded("CURRENT")) == (good, good)
    assert host.read("told") == f"gantang-skor: release {bad} failed, {good} is back"


def test_the_same_commit_twice_keeps_the_earlier_release(host):
    first = host.commit("one")
    host.run("deploy.sh")
    host.commit("two")
    host.run("deploy.sh")
    assert host.run("deploy.sh").returncode == 0
    assert host.recorded("PREVIOUS") == first


@pytest.mark.parametrize("reason", ["disk", "name", "alias", "changes", "model"])
def test_refuses_before_anything_is_built(host, reason):
    host.commit("one")
    if reason == "disk":
        host.answers("df", "Avail\n14G")
    elif reason == "name":
        host.tool("dig", "#!/bin/bash\n")
    elif reason == "alias":
        host.tool("alias", "#!/bin/bash\nexit 1\n")
    elif reason == "model":
        (host.repo / "state/skor/model/foundation.json").unlink()
    else:
        (host.repo / "note").write_text("not committed")
    assert host.run("deploy.sh").returncode == 1
    assert host.read("calls") == ""


def test_undo_without_an_earlier_release_changes_nothing(host):
    commit = host.commit("one")
    host.run("deploy.sh")
    assert host.run("deploy.sh", "--undur").returncode == 1
    assert host.read("running") == commit


@pytest.mark.parametrize("waiting, looks", [(3, 4), (99, 5)])
def test_a_release_waits_for_running_batches_but_not_forever(host, waiting, looks):
    host.commit("one")
    host.run("deploy.sh")
    second = host.commit("two")
    (host.fake / "queue").write_text(str(waiting))
    (host.fake / "calls").write_text("")
    assert host.run("deploy.sh").returncode == 0
    calls = host.read("calls").splitlines()
    up = next(i for i, call in enumerate(calls) if call.startswith("docker compose"))
    assert calls[:up].count("curl") == looks
    assert host.read("running") == second


def test_a_package_is_published_once_the_server_shows_it(host):
    shown = {"adapters": [{"package": f"/adapter/{NAME}"}]}
    done = host.publish("bytes", **shown)
    assert done.returncode == 0, done.stderr
    assert (host.adapters / NAME).read_text() == "bytes"
    assert (host.adapters / NAME).stat().st_mode & 0o777 == 0o644  # the server runs as another user
    assert host.publish("bytes", **shown).returncode == 0  # again is harmless
    assert host.publish("other", **shown).returncode == 1
    assert (host.adapters / NAME).read_text() == "bytes"
    assert [p.name for p in host.adapters.iterdir()] == [NAME]


def test_a_refused_package_is_taken_back_with_its_reason(host):
    done = host.publish("bytes", refused={NAME: 'built for "OTHER"'})
    assert done.returncode == 1 and "OTHER" in done.stderr
    assert not (host.adapters / NAME).exists()


def test_a_package_the_server_has_not_seen_is_not_called_published(host):
    done = host.publish("bytes")
    assert done.returncode == 1 and "does not show" in done.stderr
    assert (host.adapters / NAME).exists()  # the next try finds it


@pytest.mark.parametrize("name", ["Hotel-v1.safetensors", "hotel.safetensors", "hotel-v0.safetensors", "hotel-v1.json"])
def test_a_wrong_name_is_not_published(host, name):
    assert host.publish("bytes", name=name).returncode == 1
    assert list(host.adapters.iterdir()) == []


def test_routes_leave_the_api_alone_and_never_turn_the_node_away():
    http = yaml.safe_load((ROOT / "deploy" / "traefik.yaml").read_text())["http"]
    names = [*http["routers"], *http["middlewares"], *http["services"]]
    assert all(name.startswith("gantang-skor") for name in names)  # one name space for every file of the proxy
    assert all("PathPrefix(`/skor/`) || PathPrefix(`/adapter/`)" in r["rule"] for r in http["routers"].values())
    batch = http["routers"]["gantang-skor-batch"]
    assert "Method(`POST`)" in batch["rule"]
    # A cap here answers 429 to the node, which asks for all adapters from one address. The server keeps that count itself.
    assert not any("inFlightReq" in m for m in http["middlewares"].values())
    settings = json.loads((ROOT / "config" / "pelayan.json").read_text())
    families = len(json.loads((ROOT / "config" / "latihan.json").read_text())["families"])
    assert families < settings["caller_max"] < 1 + settings["waiting_max"]
    assert http["middlewares"]["gantang-skor-rate"]["rateLimit"]["burst"] >= settings["caller_max"]


def test_the_container_has_the_limits_the_memory_settings_need():
    service = yaml.safe_load((ROOT / "deploy" / "compose.yml").read_text())["services"]["gantang-skor"]
    settings = json.loads((ROOT / "config" / "pelayan.json").read_text())
    assert service["cpus"] == settings["lanes"]
    assert int(service["mem_limit"].removesuffix("g")) * 1024 > settings["memory_mib"]
    assert all(volume.endswith(":ro") for volume in service["volumes"]) and "ports" not in service
