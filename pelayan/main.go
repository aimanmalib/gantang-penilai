// Command gantang-skor serves every adapter of a folder from one copy of the foundation model, with
// the kit's own runtime, so a score has the same bits as the kit's adapterexec.
//
//	POST /skor/<slug>                          score a batch of token lists
//	GET  /adapter/<slug>-v<n>.safetensors      the exact bytes that are scored
//	GET  /skor/healthz                         foundation, loaded adapters, queue
//
// The full contract is docs/ADAPTER-CONTRACT.md. Settings are in config/pelayan.json.
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

func main() {
	settingsPath := flag.String("config", "config/pelayan.json", "server settings")
	trainingPath := flag.String("training", "config/latihan.json", "the file that pins the foundation and engine hashes")
	model := flag.String("model", "model", "folder with foundation.json, its graph and weights, and foundation_engine.wasm")
	packages := flag.String("adapters", "adapters", "folder with <slug>-v<n>.safetensors; new files are loaded while running")
	listen := flag.String("listen", "", "listen address, instead of the one in the settings")
	check := flag.String("check", "", "ask this health URL, exit 0 when it answers 200, and do nothing else")
	flag.Parse()
	if *check != "" {
		if err := checkHealth(*check); err != nil {
			log.Fatal(err)
		}
		return
	}
	s, err := readSettings(*settingsPath)
	if err != nil {
		log.Fatal(err)
	}
	if *listen != "" {
		s.Listen = *listen
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := run(ctx, s, *trainingPath, *model, *packages); err != nil {
		log.Fatal(err)
	}
}

func checkHealth(url string) error {
	c := http.Client{Timeout: 5 * time.Second}
	resp, err := c.Get(url)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("status %d", resp.StatusCode)
	}
	_, err = io.Copy(io.Discard, resp.Body)
	return err
}

// run serves until ctx ends. It listens only after the model and the first adapters are loaded.
func run(ctx context.Context, s settings, trainingPath, model, packages string) error {
	if err := os.Setenv(wasmrt.ScoreTimeoutEnv, seconds(s.ScoreTimeoutSeconds).String()); err != nil {
		return err
	}
	cfg, err := readFoundationConfig(s, trainingPath, model)
	if err != nil {
		return err
	}
	start := time.Now()
	f, err := wasmrt.LoadFoundation(ctx, cfg)
	if err != nil {
		return err
	}
	defer f.Close(context.Background())
	log.Printf("foundation %s loaded in %s", f.Hash(), time.Since(start).Round(time.Millisecond))
	v := &server{f: f, store: newStore(f, packages, s.Class), queue: newQueue(s.WaitingMax), s: s}
	if err := v.store.scan(ctx); err != nil {
		return err
	}
	return v.serve(ctx)
}

func (v *server) serve(ctx context.Context) error {
	srv := v.httpServer()
	ended := make(chan error, 1)
	go func() { ended <- srv.ListenAndServe() }()
	log.Printf("listening on %s", v.s.Listen)
	tick := time.NewTicker(seconds(v.s.ScanSeconds))
	defer tick.Stop()
	for {
		select {
		case <-tick.C:
			if err := v.store.scan(ctx); err != nil {
				log.Printf("scan: %v", err)
			}
		case err := <-ended:
			return err
		case <-ctx.Done():
			grace, cancel := context.WithTimeout(context.Background(), seconds(v.s.StopSeconds))
			defer cancel()
			if err := srv.Shutdown(grace); errors.Is(err, context.DeadlineExceeded) {
				return srv.Close() // a batch may take minutes; the node asks again
			} else if err != nil {
				return err
			}
			return nil
		}
	}
}
