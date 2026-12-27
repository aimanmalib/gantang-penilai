package main

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

// kitFixtures is the kit's small foundation with its recorded score bits, read from the module cache.
var kitFixtures = sync.OnceValues(func() (string, error) {
	out, err := exec.Command("go", "list", "-m", "-f", "{{.Dir}}", "github.com/telegraphprotocol/telegraph-wasm-baseline").Output()
	return filepath.Join(strings.TrimSpace(string(out)), "pkg/wasm/testdata/lora"), err
})

func fixture(t *testing.T, name string) []byte {
	t.Helper()
	dir, err := kitFixtures()
	if err != nil {
		t.Fatal(err)
	}
	b, err := os.ReadFile(filepath.Join(dir, name))
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func write(t *testing.T, dir, name string, b []byte) {
	t.Helper()
	if err := os.WriteFile(filepath.Join(dir, name), b, 0o600); err != nil {
		t.Fatal(err)
	}
}

// tinyModel lays the small foundation out as the server expects it and pins its hashes.
func tinyModel(t *testing.T) (model, training string) {
	t.Helper()
	model = t.TempDir()
	for _, name := range []string{"foundation.json", "foundation.onnx", "foundation.onnx.data"} {
		write(t, model, name, fixture(t, "tiny_foundation/"+name))
	}
	write(t, model, "foundation_engine.wasm", fixture(t, "foundation_engine.wasm"))
	golden := readGolden(t)
	pins, err := json.Marshal(map[string]any{"kit": map[string]string{"foundation_sha256": golden.Foundation, "engine_sha256": golden.Engine}})
	if err != nil {
		t.Fatal(err)
	}
	write(t, model, "pins.json", pins)
	return model, filepath.Join(model, "pins.json")
}

func testSettings() settings {
	return settings{Listen: "127.0.0.1:0", Class: wasmrt.ClassJudgment, FoundationVersion: "tiny-v3", Lanes: 2, MemoryMiB: 256,
		ResidentAdaptersMax: 4, ScoreTimeoutSeconds: 60, WaitingMax: 2, CallerMax: 20, ScoresKept: 1000, BodyBytesMax: 1 << 20, BodySeconds: 5, ScanSeconds: 1, StopSeconds: 2}
}

type rig struct {
	*server
	url    string
	dir    string
	writes int
}

// tinyFoundation is one small foundation for all tests: compiling its engine takes most of their time.
var tinyFoundation struct {
	once sync.Once
	f    *wasmrt.Foundation
	err  error
}

// newRig starts a server on the small foundation with an empty package folder.
func newRig(t *testing.T, s settings) *rig {
	t.Helper()
	tiny := &tinyFoundation
	tiny.once.Do(func() {
		model, training := tinyModel(t)
		cfg, err := readFoundationConfig(testSettings(), training, model)
		if err != nil {
			t.Fatal(err)
		}
		tiny.f, tiny.err = wasmrt.LoadFoundation(context.Background(), cfg)
	})
	if tiny.err != nil || tiny.f == nil {
		t.Fatalf("the small foundation did not load: %v", tiny.err)
	}
	dir := t.TempDir()
	v := newServer(tiny.f, dir, s)
	srv := httptest.NewUnstartedServer(nil)
	srv.Config = v.httpServer()
	srv.Start()
	t.Cleanup(func() {
		srv.Close()
		for _, a := range v.store.files {
			_ = a.rt.Close(context.Background())
		}
	})
	return &rig{server: v, url: srv.URL, dir: dir}
}

func (r *rig) add(t *testing.T, name string, pkg []byte) {
	t.Helper()
	write(t, r.dir, name, pkg)
	r.writes++ // two writes within one tick of the file clock still differ
	if err := os.Chtimes(filepath.Join(r.dir, name), time.Time{}, time.Unix(int64(r.writes), 0)); err != nil {
		t.Fatal(err)
	}
	r.scan(t)
}

func (r *rig) scan(t *testing.T) {
	t.Helper()
	if err := r.store.scan(context.Background()); err != nil {
		t.Fatal(err)
	}
}

func (r *rig) places() int {
	n, _ := r.queue.length()
	return n
}

func (r *rig) refused(name string) string {
	_, why := r.store.list()
	return why[name]
}

type golden struct {
	Bits       map[string][]uint32 `json:"bits"`
	Engine     string              `json:"engine_hash"`
	Foundation string              `json:"foundation_hash"`
}

func readGolden(t *testing.T) golden {
	t.Helper()
	var g golden
	if err := json.Unmarshal(fixture(t, "tiny_golden_bits.json"), &g); err != nil {
		t.Fatal(err)
	}
	return g
}

func goldenInputs(t *testing.T) [][]int64 {
	t.Helper()
	var e struct {
		Inputs [][]int64 `json:"inputs"`
	}
	if err := json.Unmarshal(fixture(t, "tiny_expected.json"), &e); err != nil {
		t.Fatal(err)
	}
	return e.Inputs
}

// anotherVersion is pkg with one weight changed: a valid package with other scores.
func anotherVersion(pkg []byte) []byte {
	other := bytes.Clone(pkg)
	copy(other[len(other)-4:], []byte{0, 0, 0, 0x40}) // float32 2.0
	return other
}

func batchBody(t *testing.T, inputs [][]int64, more map[string]string) string {
	t.Helper()
	items := make([]map[string]any, len(inputs))
	for i, ids := range inputs {
		items[i] = map[string]any{"tokens": ids}
	}
	body := map[string]any{"batch": items}
	for k, x := range more {
		body[k] = x
	}
	raw, err := json.Marshal(body)
	if err != nil {
		t.Fatal(err)
	}
	return string(raw)
}

func post(url, body string) (int, http.Header, []byte, error) {
	resp, err := http.Post(url, "application/json", strings.NewReader(body))
	if err != nil {
		return 0, nil, nil, err
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(resp.Body)
	return resp.StatusCode, resp.Header, raw, err
}

// ask posts a batch that must be answered with 200.
func ask(t *testing.T, url, body string) batchReply {
	t.Helper()
	status, _, raw, err := post(url, body)
	if err != nil || status != http.StatusOK {
		t.Fatalf("status %d, error %v: %s", status, err, raw)
	}
	var reply batchReply
	if err := json.Unmarshal(raw, &reply); err != nil {
		t.Fatal(err)
	}
	return reply
}

func bitsOf(t *testing.T, reply batchReply) []uint32 {
	t.Helper()
	bits := make([]uint32, len(reply.Results))
	for i, r := range reply.Results {
		if r.Score == nil {
			t.Fatalf("item %d has no score: %s", i, r.Error)
		}
		bits[i] = *r.Score
	}
	return bits
}
