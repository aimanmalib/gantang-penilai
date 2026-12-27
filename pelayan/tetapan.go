package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"time"

	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

// settings is config/pelayan.json. Every field is required.
type settings struct {
	Note              string `json:"note"`
	Listen            string `json:"listen"`
	Class             string `json:"class"`
	FoundationVersion string `json:"foundation_version"`
	// Lanes is how many texts of one batch are scored at once. It never changes the bits.
	Lanes               int   `json:"lanes"`
	MemoryMiB           int   `json:"memory_mib"`
	ResidentAdaptersMax int   `json:"resident_adapters_max"`
	ScoreTimeoutSeconds int   `json:"score_timeout_seconds"`
	WaitingMax          int   `json:"waiting_max"`
	CallerMax           int   `json:"caller_max"`  // batches of one address in the queue
	ScoresKept          int   `json:"scores_kept"` // finished scores that are remembered
	BodyBytesMax        int64 `json:"body_bytes_max"`
	BodySeconds         int   `json:"body_seconds"`
	ScanSeconds         int   `json:"scan_seconds"`
	StopSeconds         int   `json:"stop_seconds"`
}

func seconds(n int) time.Duration { return time.Duration(n) * time.Second }

func readSettings(path string) (settings, error) {
	var s settings
	raw, err := os.ReadFile(path)
	if err != nil {
		return s, err
	}
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&s); err != nil {
		return s, fmt.Errorf("%s: %w", path, err)
	}
	for name, n := range map[string]int64{
		"lanes": int64(s.Lanes), "memory_mib": int64(s.MemoryMiB), "resident_adapters_max": int64(s.ResidentAdaptersMax),
		"score_timeout_seconds": int64(s.ScoreTimeoutSeconds), "waiting_max": int64(s.WaitingMax), "body_bytes_max": s.BodyBytesMax,
		"caller_max": int64(s.CallerMax), "scores_kept": int64(s.ScoresKept), "body_seconds": int64(s.BodySeconds),
		"scan_seconds": int64(s.ScanSeconds), "stop_seconds": int64(s.StopSeconds),
	} {
		if n < 1 {
			return s, fmt.Errorf("%s: %s must be at least 1", path, name)
		}
	}
	if s.Listen == "" || s.Class == "" || s.FoundationVersion == "" {
		return s, fmt.Errorf("%s: listen, class and foundation_version are required", path)
	}
	return s, nil
}

// readFoundationConfig joins the settings with the identities pinned in config/latihan.json and the
// files in modelDir. The runtime checks every hash itself before it loads anything.
func readFoundationConfig(s settings, trainingPath, modelDir string) (wasmrt.FoundationConfig, error) {
	var none wasmrt.FoundationConfig
	raw, err := os.ReadFile(trainingPath)
	if err != nil {
		return none, err
	}
	var training struct {
		Kit struct {
			Foundation string `json:"foundation_sha256"`
			Engine     string `json:"engine_sha256"`
		} `json:"kit"`
	}
	if err := json.Unmarshal(raw, &training); err != nil {
		return none, fmt.Errorf("%s: %w", trainingPath, err)
	}
	manifest := filepath.Join(modelDir, "foundation.json")
	raw, err = os.ReadFile(manifest)
	if err != nil {
		return none, err
	}
	var m wasmrt.FoundationManifest
	if err := json.Unmarshal(raw, &m); err != nil {
		return none, fmt.Errorf("%s: %w", manifest, err)
	}
	return wasmrt.FoundationConfig{
		ModelPath: manifest, ModelHash: training.Kit.Foundation, Version: s.FoundationVersion,
		EnginePath: filepath.Join(modelDir, "foundation_engine.wasm"), EngineHash: training.Kit.Engine,
		TokenizerSH: m.TokenizerSHA256, Lanes: s.Lanes, MemoryMiB: s.MemoryMiB, DeltaCacheMax: s.ResidentAdaptersMax,
	}, nil
}
