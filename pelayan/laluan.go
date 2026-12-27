package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"time"

	"github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/remote"
	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

type server struct {
	f     *wasmrt.Foundation
	store *store
	queue *queue
	known *memory
	s     settings
}

func newServer(f *wasmrt.Foundation, packages string, s settings) *server {
	return &server{f: f, store: newStore(f, packages, s.Class), queue: newQueue(s.WaitingMax, s.CallerMax), known: newMemory(s.ScoresKept), s: s}
}

type batchRequest struct {
	Batch          []json.RawMessage `json:"batch"`
	FoundationHash string            `json:"foundation_hash"`
	AdapterHash    string            `json:"adapter_hash"`
	TokenizerHash  string            `json:"tokenizer_hash"`
	InputRoot      string            `json:"input_root"`
}

type batchReply struct {
	Results        []result `json:"results"`
	FoundationHash string   `json:"foundation_hash"`
	AdapterHash    string   `json:"adapter_hash"`
	TokenizerHash  string   `json:"tokenizer_hash"`
	InputRoot      string   `json:"input_root,omitempty"`
}

func (v *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("POST /skor/{slug}", v.score)
	mux.HandleFunc("GET /skor/healthz", v.health)
	mux.HandleFunc("GET /adapter/{file}", v.download)
	return mux
}

// httpServer limits the time to send a request. It sets no limit on the reply: a batch takes minutes.
func (v *server) httpServer() *http.Server {
	return &http.Server{Addr: v.s.Listen, Handler: v.routes(), ReadTimeout: seconds(v.s.BodySeconds), IdleTimeout: seconds(2 * v.s.BodySeconds)}
}

func writeJSON(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}

func fail(w http.ResponseWriter, status int, format string, a ...any) {
	writeJSON(w, status, map[string]string{"error": fmt.Sprintf(format, a...)})
}

// readBatch reads the whole body before the request takes a place in the queue.
func (v *server) readBatch(w http.ResponseWriter, r *http.Request) (batchRequest, error) {
	var req batchRequest
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, v.s.BodyBytesMax))
	if err != nil {
		return req, err
	}
	if err := json.Unmarshal(raw, &req); err != nil {
		return req, err
	}
	if req.Batch == nil {
		return req, errors.New(`this endpoint takes {"batch": [{"tokens": [...]}, ...]}`)
	}
	if len(req.Batch) > remote.MaxBatchItems {
		return req, fmt.Errorf("%d items, at most %d", len(req.Batch), remote.MaxBatchItems)
	}
	return req, nil
}

func (v *server) score(w http.ResponseWriter, r *http.Request) {
	slug := r.PathValue("slug")
	if v.store.pick(slug, "") == nil {
		fail(w, http.StatusNotFound, "no adapter is served here")
		return
	}
	req, err := v.readBatch(w, r)
	if err != nil {
		fail(w, http.StatusBadRequest, "%v", err)
		return
	}
	a := v.store.pick(slug, req.AdapterHash)
	j := newJob(a.rt, v.known, req.Batch)
	if len(j.recall()) > 0 && !v.scoreInTurn(w, r, a, j) {
		return
	}
	id := a.rt.Identity()
	reply := batchReply{Results: j.results, FoundationHash: id.FoundationHash, AdapterHash: id.AdapterHash, TokenizerHash: id.TokenizerHash}
	if req.InputRoot != "" {
		reply.InputRoot = remote.BatchInputRoot(j.tokens)
	}
	writeJSON(w, http.StatusOK, reply)
}

// scoreInTurn waits for a turn and scores what is still missing then. When it returns false, the
// request is over: it was answered with an error, or the caller has left.
func (v *server) scoreInTurn(w http.ResponseWriter, r *http.Request, a *adapter, j *job) bool {
	came := time.Now()
	if err := v.queue.enter(r.Context(), callerOf(r)); err != nil {
		if errors.Is(err, errFull) {
			w.Header().Set("Retry-After", "60")
			fail(w, http.StatusServiceUnavailable, "%v", err)
		}
		return false
	}
	defer v.queue.leave()
	start, missing := time.Now(), j.recall()
	err := j.score(r.Context(), missing, v.s.Lanes)
	took := time.Since(start).Round(time.Millisecond)
	if err != nil {
		log.Printf("%s: batch of %d stopped after %s: %v", a.file, len(j.results), took, err)
		if r.Context().Err() == nil {
			fail(w, http.StatusServiceUnavailable, "scoring stopped, try again later")
		}
		return false
	}
	log.Printf("%s: batch of %d waited %s, scored %d in %s", a.file, len(j.results), start.Sub(came).Round(time.Millisecond), len(missing), took)
	return true
}

func (v *server) download(w http.ResponseWriter, r *http.Request) {
	a := v.store.file(r.PathValue("file"))
	if a == nil {
		fail(w, http.StatusNotFound, "no such package")
		return
	}
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
	w.Header().Set("ETag", `"`+a.hash()+`"`)
	http.ServeContent(w, r, a.file, a.loaded, bytes.NewReader(a.rt.Adapter().Raw))
}

type healthAdapter struct {
	Family    string `json:"family"`
	Version   int    `json:"version"`
	Score     string `json:"score"`
	Package   string `json:"package"`
	Keccak256 string `json:"keccak256"`
}

func (v *server) health(w http.ResponseWriter, _ *http.Request) {
	all, refused := v.store.list()
	adapters := make([]healthAdapter, len(all))
	for i, a := range all {
		adapters[i] = healthAdapter{a.rt.Adapter().Header.Intent, a.version, "/skor/" + a.slug, "/adapter/" + a.file, "0x" + a.hash()}
	}
	batches, callers := v.queue.length()
	writeJSON(w, http.StatusOK, map[string]any{
		"foundation_hash": v.f.Hash(), "engine_hash": v.f.EngineHash(), "tokenizer_hash": v.f.TokenizerHash(),
		"adapters": adapters, "refused": refused, "queue": batches, "queue_callers": callers, "queue_max": v.s.WaitingMax + 1,
	})
}
