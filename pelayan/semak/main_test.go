package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const (
	family   = "HOTEL_AVAILABILITY"
	training = `{"family":"HOTEL_AVAILABILITY","children":[{"intent":"HOTEL_AVAILABILITY","pairs":3000,"accuracy":0.9,"spearman":0.5,"held_out":true}]}`
	missing  = "engine-is-not-here.wasm"
)

var (
	words    = strings.Repeat("ab", 32) // stands for the hash of the tokenizer
	manifest = `{"format":"tg-foundation-v3","model":"lytang/MiniCheck-DeBERTa-v3-Large","max_tokens":512,"tokenizer_sha256":"` + words + `"}`
)

// untrained is a package of the real shape with every weight zero.
func untrained(t *testing.T, class, record string) []byte {
	t.Helper()
	sum := sha256.Sum256([]byte(manifest))
	meta := map[string]string{"format_version": "2", "abi": "lora-v2", "class": class, "intent": family, "foundation_hash": hex.EncodeToString(sum[:]),
		"foundation_version": "v", "tokenizer_hash": words, "rank": "1", "alpha": "2.0", "target_modules": `["attn.query","attn.value"]`, "max_tokens": "512"}
	if record != "" {
		meta["training"] = record
	}
	header, at := map[string]any{"__metadata__": meta}, 0
	add := func(name string, shape ...int) {
		size := 4
		for _, n := range shape {
			size *= n
		}
		header[name] = map[string]any{"dtype": "F32", "shape": shape, "data_offsets": []int{at, at + size}}
		at += size
	}
	for layer := range 24 {
		for _, target := range []string{"attn.query", "attn.value"} {
			add(fmt.Sprintf("lora.%d.%s.A", layer, target), 1024, 1)
			add(fmt.Sprintf("lora.%d.%s.B", layer, target), 1, 1024)
		}
	}
	add("head.weight", 1024, 2)
	add("head.bias", 2)
	text, err := json.Marshal(header)
	if err != nil {
		t.Fatal(err)
	}
	return append(append(binary.LittleEndian.AppendUint64(nil, uint64(len(text))), text...), make([]byte, at)...)
}

// A good package passes every check and gets as far as loading the engine, which is missing here: the real one needs the foundation of
// 1.7 GB and runs in ukur/eksport.sh. All others stop earlier, for their own reason.
func TestWhatIsRefusedAndWhy(t *testing.T) {
	other := strings.Replace(training, "0.9", "0.8", 1)
	for name, c := range map[string]struct{ named, nodeClass, class, record, message string }{
		"good":                         {family, "judgment", "judgment", training, missing},
		"class of the node is hybrid":  {family, "hybrid", "judgment", training, "classifies HOTEL_AVAILABILITY as hybrid"},
		"scored without an adapter":    {family, "deterministic", "judgment", training, "deterministic"},
		"family the node did not name": {"FLIGHT_AVAILABILITY", "judgment", "judgment", training, "is not a judgment or hybrid intent"},
		"package of another class":     {family, "judgment", "hybrid", training, "the intent needs"},
		"no training record":           {family, "judgment", "judgment", "", "--training-record differs"},
		"another training record":      {family, "judgment", "judgment", other, "--training-record differs"},
	} {
		t.Run(name, func(t *testing.T) {
			tmp := t.TempDir()
			for file, body := range map[string][]byte{"p.safetensors": untrained(t, c.class, c.record), "t.json": []byte(training), "f.json": []byte(manifest),
				"k.json": []byte(`{"classes":{"` + c.named + `":"` + c.nodeClass + `"}}`)} {
				if err := os.WriteFile(filepath.Join(tmp, file), body, 0o600); err != nil {
					t.Fatal(err)
				}
			}
			at := func(file string) string { return filepath.Join(tmp, file) }
			var out bytes.Buffer
			err := run([]string{"-classes", at("k.json"), "-training", at("t.json"), "-intent", family, "-package", at("p.safetensors"),
				"-foundation", at("f.json"), "-engine", at(missing), "-out", tmp}, &out, io.Discard)
			if err == nil || !strings.Contains(err.Error(), c.message) {
				t.Fatalf("got %v, want an error about %q", err, c.message)
			}
			if out.Len() != 0 {
				t.Fatalf("an answer despite the error: %s", out.String())
			}
		})
	}
}

func TestAnEmptyListOfClassesIsRefused(t *testing.T) {
	path := filepath.Join(t.TempDir(), "k.json")
	if err := os.WriteFile(path, []byte(`{"classes":{}}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := loadClasses(path); err == nil {
		t.Fatal("an empty list was accepted")
	}
}
