package main

import (
	"crypto/sha256"
	"encoding/binary"
	"sync"
)

// memory keeps the bits of finished scores. A score depends on the foundation, the package and the
// tokens alone; the foundation is fixed while the server runs and the key holds the other two. So a
// caller that lost its connection and asks again pays only for the texts that were not finished.
type memory struct {
	mu     sync.Mutex
	scores map[[sha256.Size]byte]uint32
	order  [][sha256.Size]byte // a ring; the oldest entry is overwritten first
	at     int
}

func newMemory(size int) *memory {
	return &memory{scores: map[[sha256.Size]byte]uint32{}, order: make([][sha256.Size]byte, 0, size)}
}

func memoryKey(packageHash string, tokens []int64) [sha256.Size]byte {
	b := make([]byte, 0, len(packageHash)+1+8*len(tokens))
	b = append(append(b, packageHash...), 0)
	for _, id := range tokens {
		b = binary.LittleEndian.AppendUint64(b, uint64(id))
	}
	return sha256.Sum256(b)
}

func (m *memory) get(key [sha256.Size]byte) (uint32, bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	bits, ok := m.scores[key]
	return bits, ok
}

func (m *memory) put(key [sha256.Size]byte, bits uint32) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if _, ok := m.scores[key]; ok {
		return
	}
	if len(m.order) < cap(m.order) {
		m.order = append(m.order, key)
	} else {
		delete(m.scores, m.order[m.at])
		m.order[m.at] = key
		m.at = (m.at + 1) % len(m.order)
	}
	m.scores[key] = bits
}
