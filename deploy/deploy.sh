#!/usr/bin/env bash
# Release the scoring server on the shared host.
#
#   bash deploy/deploy.sh            build the current commit, start it, score two texts through the public address; a failure returns to the last release
#   bash deploy/deploy.sh --status   what is running, what --undur would return to, and what the public address says
#   bash deploy/deploy.sh --undur    return to the previous release (its image is kept by the stopped container gantang-skor-undur)
#
# The foundation comes from deploy/model.sh, adapters from deploy/terbit.sh; neither needs a release. Settings: deploy/deploy.conf. State: state/deploy/.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
STATE="$ROOT/state/deploy"
APP=gantang-skor
HELD=$APP-undur
# shellcheck disable=SC1091
. "$ROOT/deploy/deploy.conf"
# shellcheck disable=SC1091
if [ -r "$STATE/host.conf" ]; then . "$STATE/host.conf"; fi
export MODEL_DIR ADAPTERS_DIR

say() { printf '[deploy] %s\n' "$*"; }
die() { printf '[deploy] FAILED: %s\n' "$*" >&2; exit 1; }
recorded() { cat "$STATE/$1" 2>/dev/null || true; }
has_image() { [ -n "$1" ] && docker image inspect "$APP:$1" >/dev/null 2>&1; }

start() {  # $1 = commit
  say "starting $APP:$1"
  IMAGE_TAG="$1" docker compose -f "$ROOT/deploy/compose.yml" up -d --force-recreate >/dev/null 2>&1 || return 1
  local i health=none
  for ((i = 0; i < HEALTH_TRIES; i++)); do
    health=$(docker inspect -f '{{.State.Health.Status}}' "$APP" 2>/dev/null || echo none)
    [ "$health" != healthy ] || return 0
    [ "$health" != unhealthy ] || break
    sleep "$HEALTH_WAIT_S"
  done
  say "the container is $health"
  docker logs --tail 20 "$APP" >&2 || true
  return 1
}

route() {
  if [ "$(docker exec "$PROXY" cat "$ROUTE_FILE" 2>/dev/null || true)" != "$(cat "$ROOT/deploy/traefik.yaml")" ]; then
    docker cp "$ROOT/deploy/traefik.yaml" "$PROXY:$ROUTE_FILE" >/dev/null && say "route installed"
  fi
}

public() {  # A new route takes a while, so one failure proves nothing.
  local i
  for ((i = 1; i <= TRIES; i++)); do
    if python3 "$ROOT/ukur/skor_sama.py" live "https://$HOST"; then say "https://$HOST scores (try $i)"; return 0; fi
    [ "$i" = "$TRIES" ] || sleep "$WAIT_S"
  done
  say "https://$HOST did not score in $TRIES tries"
  return 1
}

drain() {  # Wait for running batches: a restart would cut them, and the node may be checking an adapter.
  local i queue
  [ "$(docker inspect -f '{{.State.Health.Status}}' "$APP" 2>/dev/null || true)" = healthy ] || return 0
  for ((i = 0; i < QUEUE_TRIES; i++)); do
    queue=$(curl -fsS --max-time 25 "https://$HOST/skor/healthz" 2>/dev/null | grep -oE '"queue":[0-9]+' || true)
    if [ -z "$queue" ] || [ "$queue" = '"queue":0' ]; then return 0; fi
    [ "$i" != 0 ] || say "waiting for running batches"
    sleep "$QUEUE_WAIT_S"
  done
  say "batches still run, going on"
}

hold() {  # A stopped container keeps the image from being pruned.
  docker rm -f "$HELD" >/dev/null 2>&1 || true
  if has_image "$1"; then docker create --name "$HELD" --network none --label "entri=2027-telegraph-season-ii-hackathon-part-2" "$APP:$1" >/dev/null; fi
}

record() {  # $1 = running, $2 = previous, $3 = what happened
  printf '%s\n' "$1" >"$STATE/CURRENT"
  printf '%s\n' "$2" >"$STATE/PREVIOUS"
  printf '%s %s %s\n' "$(date -u +%FT%TZ)" "$3" "$1" >>"$STATE/HISTORY.log"
  hold "$2"
}

undo() {
  local now before
  now=$(recorded CURRENT) before=$(recorded PREVIOUS)
  has_image "$before" || die "there is no previous release to return to"
  if ! start "$before" || ! public; then die "$before does not answer either"; fi
  record "$before" "$now" undo
  say "returned from $now to $before"
}

release() {
  local commit now free
  cd "$ROOT"
  [ -z "$(git status --porcelain)" ] || die "the working tree has changes"
  commit=$(git rev-parse --short=12 HEAD)
  free=$(df -BG --output=avail / | tail -1 | tr -dc 0-9)
  [ "$free" -ge "$MIN_FREE_GB" ] || die "$free GB free, $MIN_FREE_GB needed"
  [ -s "$MODEL_DIR/foundation.json" ] || die "no foundation in $MODEL_DIR: bash deploy/model.sh $MODEL_DIR"
  mkdir -p "$ADAPTERS_DIR"
  # A certificate request for a name that does not resolve fails and counts against the rate limit.
  [ -n "$(dig +short "$HOST" "@$RESOLVER")" ] || die "$HOST does not resolve"
  if [ ${#ALIAS_CHECK[@]} -gt 0 ]; then "${ALIAS_CHECK[@]}" >/dev/null || die "a container name on the shared network is in use"; fi

  context=$(mktemp -d)
  trap 'rm -rf "$context"' EXIT
  git archive HEAD | tar -x -C "$context"
  say "building $APP:$commit ($free GB free)"
  "${BUILD[@]}" -q -t "$APP:$commit" --label "git.sha=$commit" "$context" >/dev/null || die "the image was not built"

  now=$(recorded CURRENT)
  drain
  if start "$commit" && route && public; then
    if [ "$now" = "$commit" ]; then now=$(recorded PREVIOUS); fi
    record "$commit" "$now" release
    say "live: $APP@$commit"
    return
  fi
  printf '%s failed %s\n' "$(date -u +%FT%TZ)" "$commit" >>"$STATE/HISTORY.log"
  local outcome="nothing earlier to return to"
  if [ "$now" != "$commit" ] && has_image "$now"; then
    outcome="$now does not answer either"
    if start "$now" && public; then outcome="$now is back"; fi
  fi
  if [ ${#NOTIFY[@]} -gt 0 ]; then "${NOTIFY[@]}" "$APP: release $commit failed, $outcome" || true; fi
  die "release $commit: $outcome"
}

status() {
  echo "running : $(recorded CURRENT)"
  echo "previous: $(recorded PREVIOUS)"
  echo "container: $(docker inspect -f '{{.Config.Image}} {{.State.Status}} {{.State.Health.Status}}' "$APP" 2>/dev/null || echo none)"
  echo "public  : $(curl -sS --max-time 25 "https://$HOST/skor/healthz" 2>&1 | head -c 1200)"
}

mkdir -p "$STATE"
case "${1:-}" in
  "") release ;;
  --status) status ;;
  --undur) undo ;;
  *) echo "usage: $0 [--status | --undur]" >&2; exit 2 ;;
esac
