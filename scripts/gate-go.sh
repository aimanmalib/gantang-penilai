#!/usr/bin/env bash
# Checks the scoring server: format, vet and every test with the race detector. Needs a C compiler (the engine runtime uses cgo), curl and the
# network for the Go modules; no foundation model. Uses the Go of /cache or of the PATH when it is the pinned version, or downloads it.
set -euo pipefail
cd "$(dirname "$0")/../pelayan"

GO_SHA256=12e6d6a191091ae27dc31f6efc630e3a3b8ba409baf3573d955b196fdf086005 # go<version of go.mod>.linux-amd64.tar.gz
version=$(awk '$1 == "go" { print $2 }' go.mod)
export GOTOOLCHAIN=local GOFLAGS=-mod=readonly CGO_ENABLED=1

own=$(mktemp -d)
trap 'chmod -R u+w "$own"; rm -rf "$own"' EXIT
[ -w "${HOME:-/}" ] || export HOME="$own"

if [ -x /cache/go/bin/go ]; then PATH=/cache/go/bin:$PATH; fi
if [ "$(go env GOVERSION 2>/dev/null || true)" != "go$version" ]; then
  curl -fsSL --retry 3 -o "$own/go.tar.gz" "https://go.dev/dl/go$version.linux-amd64.tar.gz"
  echo "$GO_SHA256  $own/go.tar.gz" | sha256sum -c --quiet
  tar -xzf "$own/go.tar.gz" -C "$own"
  PATH=$own/go/bin:$PATH
fi

unformatted=$(gofmt -l .)
[ -z "$unformatted" ] || { echo "gate-go: not formatted: $unformatted" >&2; exit 1; }
go vet ./... &
vet=$!
go test -race -count=1 "$@" ./... || { wait "$vet" || true; echo "gate-go: tests failed" >&2; exit 1; }
wait "$vet" || { echo "gate-go: vet failed" >&2; exit 1; }
echo "gate-go: passed"
