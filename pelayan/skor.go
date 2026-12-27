package main

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"sync"

	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

// result is the answer to one item: the f32 bits of its score, or why this input has none.
type result struct {
	Score *uint32 `json:"score,omitempty"`
	Error string  `json:"error,omitempty"`
}

// readItem parses one batch item. An error here is a fault of the input itself.
func readItem(raw json.RawMessage, vocabulary int) ([]int64, error) {
	var item struct {
		Tokens []int64 `json:"tokens"`
	}
	if err := json.Unmarshal(raw, &item); err != nil {
		return nil, fmt.Errorf("bad item: %w", err)
	}
	if len(item.Tokens) == 0 {
		return nil, fmt.Errorf("bad item: no tokens")
	}
	for i, id := range item.Tokens {
		if id < 0 || id >= int64(vocabulary) {
			return item.Tokens, fmt.Errorf("bad item: token %d is %d, outside the vocabulary", i, id)
		}
	}
	return item.Tokens, nil
}

// job is one batch: what was read, and the answers found so far. A bad input has its error in its own place.
type job struct {
	rt      *wasmrt.LoRARuntime
	known   *memory
	results []result
	tokens  [][]int64
	keys    [][sha256.Size]byte
}

func newJob(rt *wasmrt.LoRARuntime, known *memory, batch []json.RawMessage) *job {
	j := &job{rt: rt, known: known, results: make([]result, len(batch)), tokens: make([][]int64, len(batch)), keys: make([][sha256.Size]byte, len(batch))}
	vocabulary, hash := rt.Foundation().Manifest().VocabSize, rt.Identity().AdapterHash
	for i, raw := range batch {
		ids, err := readItem(raw, vocabulary)
		j.tokens[i] = ids
		if err != nil {
			j.results[i].Error = err.Error()
			continue
		}
		j.keys[i] = memoryKey(hash, ids)
	}
	return j
}

// recall fills in the scores that are in memory and returns the items that still need one.
func (j *job) recall() []int {
	var missing []int
	for i := range j.results {
		if j.results[i].Score != nil || j.results[i].Error != "" {
			continue
		}
		if bits, ok := j.known.get(j.keys[i]); ok {
			j.results[i].Score = &bits
		} else {
			missing = append(missing, i)
		}
	}
	return missing
}

// score scores the given items, `lanes` at a time. A fault of the server fails the whole batch: the
// node treats an item error as the adapter's answer, and must not record our fault as one. Scores
// that were finished before the fault stay in memory.
func (j *job) score(ctx context.Context, items []int, lanes int) error {
	ctx, stop := context.WithCancelCause(ctx)
	defer stop(nil)
	next := make(chan int)
	var wg sync.WaitGroup
	for range lanes {
		wg.Go(func() {
			for i := range next {
				if ctx.Err() != nil {
					continue
				}
				s, err := j.rt.ScoreTokens(ctx, j.tokens[i])
				if err != nil {
					stop(fmt.Errorf("item %d: %w", i, err))
					continue
				}
				bits := s.Bits()
				j.results[i].Score = &bits
				j.known.put(j.keys[i], bits)
			}
		})
	}
	for _, i := range items {
		next <- i
	}
	close(next)
	wg.Wait()
	return context.Cause(ctx)
}
