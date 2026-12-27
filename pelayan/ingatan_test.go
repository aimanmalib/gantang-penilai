package main

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"slices"
	"testing"

	"github.com/ethereum/go-ethereum/crypto"
	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

// A remembered score is the same bits, for the same package only, and needs neither the engine nor a turn.
func TestAFinishedBatchIsAnsweredFromMemory(t *testing.T) {
	r := newRig(t, testSettings())
	pkg := fixture(t, "tiny_judgment.safetensors")
	r.add(t, "tiny-judgment-v1.safetensors", pkg)
	second := anotherVersion(pkg)
	r.add(t, "tiny-judgment-v2.safetensors", second)
	inputs, want := goldenInputs(t), readGolden(t).Bits["judgment"]
	url := r.url + "/skor/tiny-judgment"
	body := func(p []byte) string {
		return batchBody(t, inputs, map[string]string{"adapter_hash": hex.EncodeToString(crypto.Keccak256(p))})
	}
	if got := bitsOf(t, ask(t, url, body(pkg))); !slices.Equal(got, want) {
		t.Fatalf("scored bits %v, recorded %v", got, want)
	}
	if got := bitsOf(t, ask(t, url, body(second))); slices.Equal(got, want) {
		t.Error("another package got the remembered scores")
	}
	t.Setenv(wasmrt.ScoreTimeoutEnv, "1ns") // the engine can finish nothing from here on
	if err := r.queue.enter(context.Background(), "test"); err != nil {
		t.Fatal(err)
	}
	defer r.queue.leave()
	slices.Reverse(inputs)
	got := bitsOf(t, ask(t, url, body(pkg)))
	slices.Reverse(got)
	if !slices.Equal(got, want) {
		t.Errorf("remembered bits %v, recorded %v", got, want)
	}
}

// A caller that comes back after a stopped batch pays only for what was not finished.
func TestAStoppedBatchKeepsItsFinishedScores(t *testing.T) {
	r := newRig(t, testSettings())
	r.add(t, "tiny-judgment-v1.safetensors", fixture(t, "tiny_judgment.safetensors"))
	batch := []json.RawMessage{[]byte(`{"tokens":[1,5,2]}`), []byte(`{"tokens":[1,6,2]}`), []byte(`{"tokens":[]}`)}
	rt := r.store.pick("tiny-judgment", "").rt
	j := newJob(rt, r.known, batch)
	if got := j.recall(); !slices.Equal(got, []int{0, 1}) {
		t.Fatalf("missing at first: %v", got)
	}
	j.tokens[1] = []int64{-1} // the engine refuses this one
	if err := j.score(context.Background(), []int{0, 1}, 1); err == nil {
		t.Fatal("the fault was not reported")
	}
	if got := newJob(rt, r.known, batch).recall(); !slices.Equal(got, []int{1}) {
		t.Errorf("missing after the fault: %v", got)
	}
}

func TestMemoryForgetsTheOldestFirst(t *testing.T) {
	m := newMemory(2)
	key := func(n int64) [32]byte { return memoryKey("p", []int64{n}) }
	for n := range int64(4) {
		m.put(key(n), uint32(n))
		m.put(key(n), 99) // the first bits stay
	}
	for n := range int64(4) {
		if bits, ok := m.get(key(n)); ok != (n >= 2) || (ok && bits != uint32(n)) {
			t.Errorf("score %d: %d, %v", n, bits, ok)
		}
	}
	if len(m.scores) != 2 {
		t.Errorf("%d scores are kept", len(m.scores))
	}
	if memoryKey("p", []int64{1, 2}) == memoryKey("p", []int64{2, 1}) || memoryKey("p", []int64{1}) == memoryKey("q", []int64{1}) {
		t.Error("the key misses the order or the package")
	}
}
