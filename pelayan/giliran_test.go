package main

import (
	"context"
	"errors"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"
)

// line puts batches into the queue one after the other, behind a batch of "first", and returns the
// order in which they get their turns.
func line(t *testing.T, q *queue, callers ...string) []string {
	t.Helper()
	ctx := context.Background()
	if err := q.enter(ctx, "first"); err != nil {
		t.Fatal(err)
	}
	turns := make(chan string)
	for i, c := range callers {
		go func() {
			if err := q.enter(ctx, c); err != nil {
				c = err.Error()
			}
			turns <- c
		}()
		waitFor(t, c+" to queue", func() bool { n, _ := q.length(); return n == i+2 })
	}
	var got []string
	for range callers {
		q.leave()
		got = append(got, <-turns)
	}
	q.leave()
	if n, c := q.length(); n != 0 || c != 0 || len(q.lastTurn) != 0 {
		t.Errorf("%d batches of %d callers are left, %d remembered", n, c, len(q.lastTurn))
	}
	return got
}

func TestCallersTakeTurns(t *testing.T) {
	for _, c := range []struct{ came, turns string }{
		{"a a a", "a a a"},
		{"a a a a b", "a b a a a"},
		{"a a a b b c", "a b c a b a"},
	} {
		if got := line(t, newQueue(9, 9), strings.Fields(c.came)...); !slices.Equal(got, strings.Fields(c.turns)) {
			t.Errorf("came %s: turns %v, want %s", c.came, got, c.turns)
		}
	}
}

func TestOneCallerCannotFillTheQueue(t *testing.T) {
	q, ctx := newQueue(3, 2), context.Background()
	if err := q.enter(ctx, "a"); err != nil {
		t.Fatal(err)
	}
	gone, leave := context.WithCancel(ctx)
	ended := make(chan error, 2)
	wait := func(caller string, want int) {
		go func() { ended <- q.enter(gone, caller) }()
		waitFor(t, caller+" to queue", func() bool { n, _ := q.length(); return n == want })
	}
	wait("a", 2)
	if err := q.enter(ctx, "a"); !errors.Is(err, errFull) {
		t.Fatalf("a third batch of one caller: %v", err)
	}
	wait("b", 3)
	leave()
	for range 2 {
		if err := <-ended; !errors.Is(err, context.Canceled) {
			t.Errorf("left while waiting: %v", err)
		}
	}
	if n, callers := q.length(); n != 1 || callers != 1 {
		t.Errorf("%d batches of %d callers, want the running one", n, callers)
	}
	q.leave()
	if err := q.enter(ctx, "a"); err != nil {
		t.Errorf("after the queue emptied: %v", err)
	}
}

// A caller may leave at the very moment its turn comes. The turn must not be lost with it.
func TestATurnIsNotLostWithItsCaller(t *testing.T) {
	q := newQueue(1, 2)
	gone, leave := context.WithCancel(context.Background())
	leave()
	for range 100 { // which of the two is seen first is up to chance
		if q.enter(gone, "a") == nil {
			q.leave()
		}
		if n, _ := q.length(); n != 0 {
			t.Fatal("the turn is lost")
		}
	}
}

func TestTheCallerIsTheAddressTheProxySaw(t *testing.T) {
	for _, c := range []struct {
		headers []string
		want    string
	}{
		{nil, "192.0.2.1"},
		{[]string{"198.51.100.7"}, "198.51.100.7"},
		{[]string{"claimed, 198.51.100.7"}, "198.51.100.7"},
		{[]string{"claimed", "198.51.100.7"}, "198.51.100.7"},
	} {
		r := httptest.NewRequest("POST", "/", nil) // from 192.0.2.1
		for _, h := range c.headers {
			r.Header.Add("X-Forwarded-For", h)
		}
		if got := callerOf(r); got != c.want {
			t.Errorf("%q: caller %q, want %q", c.headers, got, c.want)
		}
	}
}
