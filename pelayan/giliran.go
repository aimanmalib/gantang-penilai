package main

import (
	"context"
	"errors"
)

var errFull = errors.New("the queue is full, try again later")

// queue lets one batch score at a time and a fixed number wait, first come first served.
type queue struct {
	places chan struct{} // the running batch and the waiting ones
	turn   chan struct{}
}

func newQueue(waiting int) *queue {
	return &queue{places: make(chan struct{}, waiting+1), turn: make(chan struct{}, 1)}
}

// enter returns when it is the caller's turn. It fails at once when the queue is full, and when the
// caller goes away while waiting. After a nil error the caller must call leave.
func (q *queue) enter(ctx context.Context) error {
	select {
	case q.places <- struct{}{}:
	default:
		return errFull
	}
	select {
	case q.turn <- struct{}{}:
		return nil
	case <-ctx.Done():
		<-q.places
		return ctx.Err()
	}
}

func (q *queue) leave() {
	<-q.turn
	<-q.places
}

// length counts the running batch and the waiting ones.
func (q *queue) length() int { return len(q.places) }
