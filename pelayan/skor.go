package main

import (
	"context"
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

// scoreBatch scores every item, `lanes` at a time, and returns results in order plus the tokens that
// were read. A bad input gets an error in its own place. A fault of the server fails the whole batch:
// the node treats an item error as the adapter's answer, and must not record our fault as one.
func scoreBatch(ctx context.Context, rt *wasmrt.LoRARuntime, batch []json.RawMessage, lanes int) ([]result, [][]int64, error) {
	ctx, stop := context.WithCancelCause(ctx)
	defer stop(nil)
	results := make([]result, len(batch))
	tokens := make([][]int64, len(batch))
	vocabulary := rt.Foundation().Manifest().VocabSize
	next := make(chan int)
	var wg sync.WaitGroup
	for range lanes {
		wg.Go(func() {
			for i := range next {
				s, err := rt.ScoreTokens(ctx, tokens[i])
				if err != nil {
					stop(fmt.Errorf("item %d: %w", i, err))
					continue
				}
				bits := s.Bits()
				results[i].Score = &bits
			}
		})
	}
	for i, raw := range batch {
		ids, err := readItem(raw, vocabulary)
		tokens[i] = ids
		if err != nil {
			results[i].Error = err.Error()
			continue
		}
		next <- i
	}
	close(next)
	wg.Wait()
	return results, tokens, context.Cause(ctx)
}
