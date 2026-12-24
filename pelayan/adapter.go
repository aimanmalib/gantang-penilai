package main

import (
	"context"
	"errors"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

// packageName is <slug>-v<n>.safetensors, the last part of the public package URL.
var packageName = regexp.MustCompile(`^([a-z0-9]+(?:-[a-z0-9]+)*)-v([1-9][0-9]{0,8})\.safetensors$`)

// adapter is one loaded package. Its bytes are immutable: what /adapter/ serves is what is scored.
type adapter struct {
	file    string
	slug    string
	version int
	loaded  time.Time
	rt      *wasmrt.LoRARuntime
}

func (a *adapter) hash() string { return a.rt.Identity().AdapterHash }

// stamp tells whether a file changed since it was last looked at.
type stamp struct {
	size    int64
	changed time.Time
}

type refusal struct {
	stamp  stamp
	reason string
	final  bool // the file itself is at fault, so only another file can help
}

// store holds the loaded packages of one folder. Packages are added while the server runs and stay
// until it stops: a registered adapter must keep answering.
type store struct {
	dir    string
	open   func(ctx context.Context, pkg []byte) (*wasmrt.LoRARuntime, error)
	mu     sync.RWMutex
	files  map[string]*adapter
	stamps map[string]stamp
	failed map[string]refusal
}

func newStore(f *wasmrt.Foundation, dir, class string) *store {
	open := func(ctx context.Context, pkg []byte) (*wasmrt.LoRARuntime, error) {
		return wasmrt.NewLoRARuntime(ctx, f, pkg, class)
	}
	return &store{dir: dir, open: open, files: map[string]*adapter{}, stamps: map[string]stamp{}, failed: map[string]refusal{}}
}

// scan loads the packages that are new since the last scan. Only one goroutine may call it.
func (s *store) scan(ctx context.Context) error {
	entries, err := os.ReadDir(s.dir)
	if err != nil {
		return err
	}
	present := map[string]bool{}
	for _, e := range entries {
		name := e.Name()
		if !strings.HasSuffix(name, ".safetensors") {
			continue
		}
		info, err := os.Stat(filepath.Join(s.dir, name))
		if err != nil {
			continue // removed since the listing
		}
		present[name] = true
		s.look(ctx, name, stamp{info.Size(), info.ModTime()})
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for name := range s.failed {
		if !present[name] {
			delete(s.failed, name)
		}
	}
	return nil
}

// look handles one file. A file that is itself at fault is tried again only after it changes, so a
// package that is still being copied is loaded once the copy ends. After any other fault it is tried
// again at the next scan.
func (s *store) look(ctx context.Context, name string, now stamp) {
	s.mu.RLock()
	old := s.files[name]
	seen := s.stamps[name]
	bad, refused := s.failed[name]
	s.mu.RUnlock()
	if (old != nil && seen == now) || (refused && bad.final && bad.stamp == now) {
		return
	}
	a, err := s.load(ctx, name, old)
	s.mu.Lock()
	defer s.mu.Unlock()
	if err != nil {
		var again *retryError
		s.failed[name] = refusal{now, err.Error(), !errors.As(err, &again)}
		log.Printf("refused %s: %v", name, err)
		return
	}
	delete(s.failed, name)
	s.stamps[name] = now
	if old == nil {
		s.files[name] = a
		log.Printf("loaded %s: keccak256 0x%s", name, a.hash())
	}
}

// retryError marks a fault that is not the package's own.
type retryError struct{ error }

func (s *store) load(ctx context.Context, name string, old *adapter) (*adapter, error) {
	pkg, err := os.ReadFile(filepath.Join(s.dir, name))
	if err != nil {
		return nil, &retryError{err}
	}
	if old != nil {
		if string(old.rt.Adapter().Raw) != string(pkg) {
			return nil, fmt.Errorf("the bytes changed under a published name; the first ones are still served, a new package needs a new version")
		}
		return old, nil
	}
	m := packageName.FindStringSubmatch(name)
	if m == nil {
		return nil, fmt.Errorf("the name is not <slug>-v<n>.safetensors")
	}
	version, err := strconv.Atoi(m[2])
	if err != nil {
		return nil, err
	}
	h, _, err := wasmrt.ParseLoRAHeader(pkg)
	if err != nil {
		return nil, err
	}
	if family := strings.ToUpper(strings.ReplaceAll(m[1], "-", "_")); h.Intent != family {
		return nil, fmt.Errorf("the package was built for %q, its name says %q", h.Intent, family)
	}
	rt, err := s.open(ctx, pkg)
	var rejected *wasmrt.LoRARejectError
	if errors.As(err, &rejected) {
		return nil, err
	} else if err != nil {
		return nil, &retryError{err}
	}
	return &adapter{file: name, slug: m[1], version: version, loaded: time.Now(), rt: rt}, nil
}

// pick returns the version of slug that has the asked hash, or else the newest one. The reply names
// what was really used, so a caller that asked for another adapter can see it.
func (s *store) pick(slug, hash string) *adapter {
	hash = strings.TrimPrefix(strings.ToLower(hash), "0x")
	s.mu.RLock()
	defer s.mu.RUnlock()
	var newest *adapter
	for _, a := range s.files {
		if a.slug != slug {
			continue
		}
		if a.hash() == hash {
			return a
		}
		if newest == nil || a.version > newest.version {
			newest = a
		}
	}
	return newest
}

func (s *store) file(name string) *adapter {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.files[name]
}

// list returns the loaded packages in file name order and the reason each refused file was refused.
func (s *store) list() ([]*adapter, map[string]string) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	all := make([]*adapter, 0, len(s.files))
	for _, a := range s.files {
		all = append(all, a)
	}
	sort.Slice(all, func(i, j int) bool { return all[i].file < all[j].file })
	why := map[string]string{}
	for name, r := range s.failed {
		why[name] = r.reason
	}
	return all, why
}
