package main

import (
	"bufio"
	"context"
	"encoding/hex"
	"fmt"
	"net"
	"net/http"
	"slices"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/ethereum/go-ethereum/crypto"
	"github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/remote"
	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

// Both classes, asked at the same time through the queue, keep the bits the kit recorded.
func TestTwoAdaptersKeepTheRecordedBits(t *testing.T) {
	s := testSettings()
	s.Class, s.WaitingMax = "", 20 // the kit's second recorded package is of the other class
	r := newRig(t, s)
	inputs, want := goldenInputs(t), readGolden(t)
	hashes := map[string]string{}
	for _, class := range []string{"judgment", "hybrid"} {
		pkg := fixture(t, "tiny_"+class+".safetensors")
		hashes[class] = hex.EncodeToString(crypto.Keccak256(pkg))
		r.add(t, "tiny-"+class+"-v1.safetensors", pkg)
	}
	built := r.f.InstancesBuilt()
	body := batchBody(t, inputs, map[string]string{"input_root": "x"})
	var wg sync.WaitGroup
	for n := range 10 {
		class := []string{"judgment", "hybrid"}[n%2]
		wg.Go(func() {
			reply := ask(t, r.url+"/skor/tiny-"+class, body)
			if got := bitsOf(t, reply); !slices.Equal(got, want.Bits[class]) {
				t.Errorf("%s: bits %v, recorded %v", class, got, want.Bits[class])
			}
			if reply.AdapterHash != hashes[class] || reply.FoundationHash != want.Foundation {
				t.Errorf("%s: identity %+v", class, reply)
			}
			if reply.InputRoot != remote.BatchInputRoot(inputs) {
				t.Errorf("%s: input root %q", class, reply.InputRoot)
			}
		})
	}
	wg.Wait()
	if n := r.f.InstancesBuilt() - built; n != 0 {
		t.Errorf("the foundation was built %d more times", n)
	}
}

// The kit's own client, which is the node's, accepts the reply and the identity in it.
func TestTheNodesClientAcceptsTheReply(t *testing.T) {
	r := newRig(t, testSettings())
	pkg := fixture(t, "tiny_judgment.safetensors")
	r.add(t, "tiny-judgment-v1.safetensors", pkg)
	inputs := goldenInputs(t)
	id := remote.BatchIdentity{FoundationHash: r.f.Hash(), AdapterHash: hex.EncodeToString(crypto.Keccak256(pkg)),
		TokenizerHash: r.f.TokenizerHash(), InputRoot: remote.BatchInputRoot(inputs)}
	node := &remote.RemoteExecutor{URL: r.url + "/skor/tiny-judgment"}
	got, echoed, err := node.ScoreBatchWithIdentity(context.Background(), inputs, &id)
	if err != nil || !echoed {
		t.Fatalf("echoed %v, error %v", echoed, err)
	}
	for i, want := range readGolden(t).Bits["judgment"] {
		if got[i].Error != "" || got[i].Score.Bits() != want {
			t.Errorf("item %d: %+v, recorded %d", i, got[i], want)
		}
	}
	id.AdapterHash = strings.Repeat("1", 64)
	if _, _, err := node.ScoreBatchWithIdentity(context.Background(), inputs, &id); err == nil {
		t.Error("an unknown adapter hash was echoed back as if it were served")
	}
}

func TestBadRequestsAreRefused(t *testing.T) {
	s := testSettings()
	s.BodyBytesMax = 20_000
	r := newRig(t, s)
	r.add(t, "tiny-judgment-v1.safetensors", fixture(t, "tiny_judgment.safetensors"))
	items := func(n int) string { return batchBody(t, slices.Repeat([][]int64{{1, 5, 2}}, n), nil) }
	for name, c := range map[string]struct {
		body string
		want int
	}{
		"no batch":     {`{"tokens":[1,2]}`, 400},
		"null batch":   {`{"batch":null}`, 400},
		"not a list":   {`{"batch":{"tokens":[1]}}`, 400},
		"not JSON":     {`batch`, 400},
		"empty body":   {``, 400},
		"101 items":    {items(101), 400},
		"100 items":    {items(100), 200},
		"no items":     {`{"batch":[]}`, 200},
		"over the cap": {`{"batch":[]` + strings.Repeat(" ", 20_000) + `}`, 400},
	} {
		status, _, raw, err := post(r.url+"/skor/tiny-judgment", c.body)
		if err != nil || status != c.want {
			t.Errorf("%s: status %d, error %v, want %d: %.200s", name, status, err, c.want, raw)
		}
	}
	if status, _, _, _ := post(r.url+"/skor/unknown", items(1)); status != http.StatusNotFound {
		t.Errorf("unknown adapter: status %d", status)
	}
	if n := r.queue.length(); n != 0 {
		t.Errorf("%d places are still taken", n)
	}
}

// A bad input gets an error in its own place; the others keep their scores.
func TestABadItemDoesNotMoveTheOthers(t *testing.T) {
	r := newRig(t, testSettings())
	r.add(t, "tiny-judgment-v1.safetensors", fixture(t, "tiny_judgment.safetensors"))
	inputs, want := goldenInputs(t), readGolden(t).Bits["judgment"]
	body := fmt.Sprintf(`{"batch":[{"tokens":[1,-5,2]},%s,{"tokens":[]},{"tokens":"x"},{"tokens":[1,%d,2]},%s]}`,
		strings.TrimSuffix(strings.TrimPrefix(batchBody(t, inputs[:1], nil), `{"batch":[`), `]}`), r.f.Manifest().VocabSize,
		strings.TrimSuffix(strings.TrimPrefix(batchBody(t, inputs[1:2], nil), `{"batch":[`), `]}`))
	reply := ask(t, r.url+"/skor/tiny-judgment", body)
	for i, wanted := range []*uint32{nil, &want[0], nil, nil, nil, &want[1]} {
		got := reply.Results[i]
		if (wanted == nil) != (got.Error != "") || (wanted == nil) != (got.Score == nil) || (wanted != nil && *got.Score != *wanted) {
			t.Errorf("item %d: %+v", i, got)
		}
	}
}

// A fault of the server is a 503 for the batch, never an item error: the node would hold an item
// error against the adapter.
func TestAServerFaultIsNotAnAnswer(t *testing.T) {
	r := newRig(t, testSettings())
	r.add(t, "tiny-judgment-v1.safetensors", fixture(t, "tiny_judgment.safetensors"))
	body := batchBody(t, goldenInputs(t), nil)
	t.Setenv(wasmrt.ScoreTimeoutEnv, "1ns")
	if status, _, raw, err := post(r.url+"/skor/tiny-judgment", body); err != nil || status != http.StatusServiceUnavailable {
		t.Fatalf("status %d, error %v: %s", status, err, raw)
	}
	t.Setenv(wasmrt.ScoreTimeoutEnv, "1m")
	if got := bitsOf(t, ask(t, r.url+"/skor/tiny-judgment", body)); !slices.Equal(got, readGolden(t).Bits["judgment"]) {
		t.Errorf("after the fault: bits %v", got)
	}
}

func waitFor(t *testing.T, what string, ok func() bool) {
	t.Helper()
	for end := time.Now().Add(30 * time.Second); !ok(); time.Sleep(10 * time.Millisecond) {
		if time.Now().After(end) {
			t.Fatalf("still waiting: %s", what)
		}
	}
}

func TestAFullQueueAnswers503(t *testing.T) {
	r := newRig(t, testSettings()) // one runs, two wait
	r.add(t, "tiny-judgment-v1.safetensors", fixture(t, "tiny_judgment.safetensors"))
	url, body := r.url+"/skor/tiny-judgment", batchBody(t, [][]int64{{1, 5, 2}}, nil)
	if err := r.queue.enter(context.Background()); err != nil {
		t.Fatal(err)
	}
	waiting := make(chan int, 1)
	go func() { status, _, _, _ := post(url, body); waiting <- status }()
	waitFor(t, "the first request to queue", func() bool { return r.queue.length() == 2 })
	ctx, leave := context.WithCancel(context.Background())
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, url, strings.NewReader(body))
	if err != nil {
		t.Fatal(err)
	}
	gone := make(chan error, 1)
	go func() {
		resp, err := http.DefaultClient.Do(req)
		if err == nil {
			resp.Body.Close()
		}
		gone <- err
	}()
	waitFor(t, "the queue to fill", func() bool { return r.queue.length() == 3 })
	if status, h, _, err := post(url, body); err != nil || status != http.StatusServiceUnavailable || h.Get("Retry-After") == "" {
		t.Errorf("full queue: status %d, headers %v, error %v", status, h, err)
	}
	leave() // a caller that goes away gives its place back
	if err := <-gone; err == nil {
		t.Error("the cancelled request got a reply")
	}
	waitFor(t, "the place to be given back", func() bool { return r.queue.length() == 2 })
	r.queue.leave()
	if status := <-waiting; status != http.StatusOK {
		t.Errorf("the waiting request: status %d", status)
	}
	waitFor(t, "an empty queue", func() bool { return r.queue.length() == 0 })
}

// A batch takes minutes, sending it seconds: the time limit must end with the body.
func TestTheTimeLimitIsForTheBodyOnly(t *testing.T) {
	s := testSettings()
	s.BodySeconds = 1
	r := newRig(t, s)
	r.add(t, "tiny-judgment-v1.safetensors", fixture(t, "tiny_judgment.safetensors"))
	if err := r.queue.enter(context.Background()); err != nil {
		t.Fatal(err)
	}
	go func() { time.Sleep(2 * time.Second); r.queue.leave() }()
	ask(t, r.url+"/skor/tiny-judgment", batchBody(t, [][]int64{{1, 5, 2}}, nil))

	conn, err := net.Dial("tcp", strings.TrimPrefix(r.url, "http://"))
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	if err := conn.SetDeadline(time.Now().Add(10 * time.Second)); err != nil {
		t.Fatal(err)
	}
	fmt.Fprint(conn, "POST /skor/tiny-judgment HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\n{") // and nothing more
	resp, err := http.ReadResponse(bufio.NewReader(conn), nil)
	if err != nil || resp.StatusCode != http.StatusBadRequest {
		t.Fatalf("a body that never ends: %v, error %v", resp, err)
	}
	resp.Body.Close()
}
