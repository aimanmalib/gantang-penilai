package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"slices"
	"strings"
	"sync"
)

var errFull = errors.New("the queue is full, try again later")

// queue lets one batch score at a time. The callers in it take turns: next is the caller whose last
// turn is longest ago, with its oldest batch. So a caller with many batches delays another one by a
// batch, not by all of them.
type queue struct {
	mu        sync.Mutex
	places    int // batches in the queue, the running one included
	callerMax int // of these, for one caller
	running   *ticket
	waiting   []*ticket // in the order they came
	held      map[string]int
	lastTurn  map[string]uint64 // of the callers in the queue
	turns     uint64
}

type ticket struct {
	caller string
	turn   chan struct{} // closed when it is this ticket's turn
}

func newQueue(waiting, callerMax int) *queue {
	return &queue{places: waiting + 1, callerMax: callerMax, held: map[string]int{}, lastTurn: map[string]uint64{}}
}

// enter returns when it is the caller's turn. It fails at once when the queue or the caller's share
// of it is full, and when the caller goes away while waiting. After a nil error, leave must follow.
func (q *queue) enter(ctx context.Context, caller string) error {
	t := &ticket{caller: caller, turn: make(chan struct{})}
	q.mu.Lock()
	if q.size() >= q.places || q.held[caller] >= q.callerMax {
		q.mu.Unlock()
		return errFull
	}
	q.held[caller]++
	q.waiting = append(q.waiting, t)
	q.next()
	q.mu.Unlock()
	select {
	case <-t.turn:
		return nil
	case <-ctx.Done():
	}
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.running == t { // its turn came at the same moment
		q.running = nil
		q.next()
	} else {
		q.waiting = slices.DeleteFunc(q.waiting, func(w *ticket) bool { return w == t })
	}
	q.release(caller)
	return ctx.Err()
}

func (q *queue) leave() {
	q.mu.Lock()
	defer q.mu.Unlock()
	caller := q.running.caller
	q.running = nil
	q.next()
	q.release(caller)
}

// next starts a waiting batch when none is running.
func (q *queue) next() {
	if q.running != nil || len(q.waiting) == 0 {
		return
	}
	best := 0
	for i, t := range q.waiting {
		if q.lastTurn[t.caller] < q.lastTurn[q.waiting[best].caller] {
			best = i
		}
	}
	q.running = q.waiting[best]
	q.waiting = slices.Delete(q.waiting, best, best+1)
	q.turns++
	q.lastTurn[q.running.caller] = q.turns
	close(q.running.turn)
}

// release gives a place back. A caller without places is forgotten.
func (q *queue) release(caller string) {
	q.held[caller]--
	if q.held[caller] == 0 {
		delete(q.held, caller)
		delete(q.lastTurn, caller)
	}
}

func (q *queue) size() int {
	n := len(q.waiting)
	if q.running != nil {
		n++
	}
	return n
}

// length counts the running batch and the waiting ones, and the callers they belong to.
func (q *queue) length() (batches, callers int) {
	q.mu.Lock()
	defer q.mu.Unlock()
	return q.size(), len(q.held)
}

// callerOf is the address the proxy saw. The proxy writes the last entry of the header itself; the
// entries before it are whatever the caller claims.
func callerOf(r *http.Request) string {
	forwarded := strings.Join(r.Header.Values("X-Forwarded-For"), ",")
	if last := strings.TrimSpace(forwarded[strings.LastIndex(forwarded, ",")+1:]); last != "" {
		return last
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}
