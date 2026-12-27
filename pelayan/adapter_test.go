package main

import (
	"bytes"
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"github.com/ethereum/go-ethereum/crypto"
	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

func TestOnlyFittingPackagesAreLoaded(t *testing.T) {
	r := newRig(t, testSettings())
	pkg := fixture(t, "tiny_judgment.safetensors")
	for name, c := range map[string]struct {
		pkg  []byte
		want string
	}{
		"tiny-hybrid-v1.safetensors":        {fixture(t, "tiny_hybrid.safetensors"), "class"},
		"hotel-availability-v1.safetensors": {pkg, "built for"},
		"Tiny-Judgment-v1.safetensors":      {pkg, "name"},
		"tiny-judgment.safetensors":         {pkg, "name"},
		"tiny-judgment-v0.safetensors":      {pkg, "name"},
		"tiny-judgment-v9.safetensors":      {pkg[:len(pkg)/2], ""},
	} {
		r.add(t, name, c.pkg)
		if why := r.refused(name); why == "" || !strings.Contains(why, c.want) {
			t.Errorf("%s: refused because %q, want %q", name, why, c.want)
		}
	}
	if all, _ := r.store.list(); len(all) != 0 {
		t.Errorf("%d packages were loaded", len(all))
	}
}

// A package that was half copied loads when the copy is complete, and its bytes then never change.
func TestAPackageIsImmutableOnceLoaded(t *testing.T) {
	r := newRig(t, testSettings())
	const name = "tiny-judgment-v1.safetensors"
	pkg, body := fixture(t, "tiny_judgment.safetensors"), batchBody(t, goldenInputs(t), nil)
	r.add(t, name, pkg[:len(pkg)-100])
	if r.refused(name) == "" {
		t.Fatal("half a package was loaded")
	}
	r.add(t, name, pkg)
	if why := r.refused(name); why != "" {
		t.Fatalf("the complete package is refused: %s", why)
	}
	r.add(t, name, anotherVersion(pkg))
	if why := r.refused(name); !strings.Contains(why, "new version") {
		t.Errorf("changed bytes under the same name: %q", why)
	}
	if got := bitsOf(t, ask(t, r.url+"/skor/tiny-judgment", body)); !slices.Equal(got, readGolden(t).Bits["judgment"]) {
		t.Errorf("the first bytes are no longer scored: %v", got)
	}
}

// A package refused by a passing fault of the engine loads at the next scan, with the file unchanged.
func TestAPassingFaultIsTriedAgain(t *testing.T) {
	r := newRig(t, testSettings())
	const name = "tiny-judgment-v1.safetensors"
	open := r.store.open
	r.store.open = func(context.Context, []byte) (*wasmrt.LoRARuntime, error) {
		return nil, errors.New("the engine is busy")
	}
	r.add(t, name, fixture(t, "tiny_judgment.safetensors"))
	if why := r.refused(name); why != "the engine is busy" {
		t.Fatalf("refused because %q", why)
	}
	r.store.open = open
	r.scan(t)
	if why := r.refused(name); why != "" || r.store.file(name) == nil {
		t.Fatalf("still refused: %q", why)
	}
}

// A registered version keeps answering after a newer one arrives.
func TestTheAskedVersionIsScored(t *testing.T) {
	r := newRig(t, testSettings())
	first := fixture(t, "tiny_judgment.safetensors")
	second := anotherVersion(first)
	r.add(t, "tiny-judgment-v9.safetensors", first)
	r.add(t, "tiny-judgment-v10.safetensors", second)
	want := readGolden(t).Bits["judgment"]
	url, inputs := r.url+"/skor/tiny-judgment", goldenInputs(t)
	hash := func(b []byte) string { return hex.EncodeToString(crypto.Keccak256(b)) }
	for name, c := range map[string]struct{ asked, used string }{
		"the first":  {hash(first), hash(first)},
		"the second": {hash(second), hash(second)},
		"none":       {"", hash(second)},
		"unknown":    {strings.Repeat("1", 64), hash(second)},
	} {
		reply := ask(t, url, batchBody(t, inputs, map[string]string{"adapter_hash": c.asked}))
		if reply.AdapterHash != c.used {
			t.Errorf("%s: scored with %s, want %s", name, reply.AdapterHash, c.used)
		}
		if same := slices.Equal(bitsOf(t, reply), want); same != (c.used == hash(first)) {
			t.Errorf("%s: the scores are not those of the adapter named in the reply", name)
		}
	}
}

func TestTheServedPackageIsTheScoredOne(t *testing.T) {
	r := newRig(t, testSettings())
	pkg := fixture(t, "tiny_judgment.safetensors")
	r.add(t, "tiny-judgment-v1.safetensors", pkg)
	resp, err := http.Get(r.url + "/adapter/tiny-judgment-v1.safetensors")
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	got, err := io.ReadAll(resp.Body)
	if err != nil || resp.StatusCode != http.StatusOK || !bytes.Equal(got, pkg) {
		t.Fatalf("status %d, %d bytes, error %v", resp.StatusCode, len(got), err)
	}
	if tag := resp.Header.Get("ETag"); tag != `"`+hex.EncodeToString(crypto.Keccak256(pkg))+`"` {
		t.Errorf("ETag %s", tag)
	}
	for _, name := range []string{"tiny-judgment-v2.safetensors", "..%2Fpins.json", "%2Fetc%2Fpasswd"} {
		resp, err := http.Get(r.url + "/adapter/" + name)
		if err != nil {
			t.Fatal(err)
		}
		resp.Body.Close()
		if resp.StatusCode != http.StatusNotFound {
			t.Errorf("%s: status %d", name, resp.StatusCode)
		}
	}
}

// The whole program: start, load a package that arrives later without a restart, stop on request.
func TestRunLoadsNewPackagesAndStops(t *testing.T) {
	model, training := tinyModel(t)
	free, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	s, dir := testSettings(), t.TempDir()
	s.Listen = free.Addr().String()
	free.Close()
	t.Setenv(wasmrt.ScoreTimeoutEnv, "") // run sets it; this restores it after the test
	ctx, stop := context.WithCancel(context.Background())
	defer stop()
	ended := make(chan error, 1)
	go func() { ended <- run(ctx, s, training, model, dir) }()
	url := "http://" + s.Listen
	waitFor(t, "the server to start", func() bool { return checkHealth(url+"/skor/healthz") == nil })
	const name = "tiny-judgment-v1.safetensors"
	pkg := fixture(t, "tiny_judgment.safetensors")
	write(t, dir, name, pkg)
	write(t, dir, "bad-v1.safetensors", []byte("no"))
	var health struct {
		Foundation string            `json:"foundation_hash"`
		Adapters   []healthAdapter   `json:"adapters"`
		Refused    map[string]string `json:"refused"`
	}
	waitFor(t, "the package to load", func() bool {
		resp, err := http.Get(url + "/skor/healthz")
		if err != nil {
			return false
		}
		defer resp.Body.Close()
		return json.NewDecoder(resp.Body).Decode(&health) == nil && len(health.Adapters) == 1 && len(health.Refused) == 1
	})
	want := healthAdapter{"TINY_JUDGMENT", 1, "/skor/tiny-judgment", "/adapter/" + name, "0x" + hex.EncodeToString(crypto.Keccak256(pkg))}
	if health.Adapters[0] != want || health.Foundation != readGolden(t).Foundation || health.Refused["bad-v1.safetensors"] == "" {
		t.Errorf("health %+v", health)
	}
	ask(t, url+health.Adapters[0].Score, batchBody(t, [][]int64{{1, 5, 2}}, nil))
	stop()
	if err := <-ended; err != nil {
		t.Errorf("stopped with %v", err)
	}
}

func TestSettings(t *testing.T) {
	good, err := readSettings("../config/pelayan.json")
	if err != nil {
		t.Fatal(err)
	}
	if good.BodyBytesMax != 1<<20 || good.Class != "judgment" {
		t.Errorf("the shipped settings differ from docs/ADAPTER-CONTRACT.md: %+v", good)
	}
	dir := t.TempDir()
	raw, err := json.Marshal(good)
	if err != nil {
		t.Fatal(err)
	}
	for name, change := range map[string][2]string{
		"unknown field": {`"lanes"`, `"lane":1,"lanes"`},
		"zero":          {fmt.Sprintf(`"caller_max":%d`, good.CallerMax), `"caller_max":0`},
		"no class":      {`"class":"judgment"`, `"class":""`},
	} {
		changed := strings.Replace(string(raw), change[0], change[1], 1)
		if changed == string(raw) {
			t.Fatalf("%s: nothing was changed in %s", name, raw)
		}
		write(t, dir, "s.json", []byte(changed))
		if _, err := readSettings(filepath.Join(dir, "s.json")); err == nil {
			t.Errorf("%s: accepted", name)
		}
	}
}

// A model file that is not the pinned one stops the start.
func TestAnotherFoundationIsRefused(t *testing.T) {
	model, _ := tinyModel(t)
	err := run(context.Background(), testSettings(), "../config/latihan.json", model, t.TempDir())
	if err == nil || !strings.Contains(err.Error(), "mismatch") {
		t.Fatalf("started on another foundation: %v", err)
	}
}
