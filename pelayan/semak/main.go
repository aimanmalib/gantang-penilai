// Command semak checks an adapter package the way the kit's `adapterbuild lora --score` does: same function, same output.
// The one difference is where the class of the intent comes from. The kit's command only knows the intents that were compiled in, and
// refuses newer families; here the classes are the node's own answer, recorded in rekod/kelas.json. They are loaded through the kit's
// catalog, so a package of another class than the node's is still refused.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"

	"github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/adapterbuild"
	"github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/scoring/catalog"
	wasmrt "github.com/telegraphprotocol/telegraph-wasm-baseline/pkg/wasm/runtime"
)

type output struct {
	Intent    string `json:"intent"`
	Class     string `json:"class"`
	Keccak256 string `json:"keccak256"`
	SHA256    string `json:"sha256"`
	Bytes     int64  `json:"bytes"`
	ScoreHex  string `json:"score_hex"`
}

func loadClasses(path string) error {
	raw, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	var record struct {
		Classes map[string]catalog.Class `json:"classes"`
	}
	if err := json.Unmarshal(raw, &record); err != nil {
		return err
	}
	if len(record.Classes) == 0 {
		return fmt.Errorf("%s names no classes", path)
	}
	catalog.UseClasses(record.Classes)
	return nil
}

func run(args []string, stdout, stderr io.Writer) error {
	fs := flag.NewFlagSet("semak", flag.ContinueOnError)
	fs.SetOutput(stderr)
	classes := fs.String("classes", "", "rekod/kelas.json")
	training := fs.String("training", "", "the training record that must be in the package")
	req := adapterbuild.LoRAReq{Class: wasmrt.ClassJudgment, RequireTraining: true}
	fs.StringVar(&req.Intent, "intent", "", "the family")
	fs.StringVar(&req.PackagePath, "package", "", "the package")
	fs.StringVar(&req.FoundationPath, "foundation", "", "foundation.json")
	fs.StringVar(&req.EnginePath, "engine", "", "the engine")
	fs.StringVar(&req.EngineHash, "engine-hash", "", "sha256 the engine must have")
	fs.StringVar(&req.OutDir, "out", "", "folder for the kit's manifest")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if err := loadClasses(*classes); err != nil {
		return err
	}
	var err error
	if req.Training, err = adapterbuild.LoadTrainingRecord(*training); err != nil {
		return err
	}
	req.ModelPath = req.FoundationPath // load the package and score it twice
	art, man, err := adapterbuild.CheckLoRA(context.Background(), req, func(format string, a ...any) { fmt.Fprintf(stderr, format+"\n", a...) })
	if err != nil {
		return err
	}
	return json.NewEncoder(stdout).Encode(output{Intent: man.Intent, Class: man.Class, Keccak256: art.Keccak256, SHA256: art.SHA256, Bytes: art.Bytes,
		ScoreHex: man.Verification.ScoreHex})
}

func main() {
	if err := run(os.Args[1:], os.Stdout, os.Stderr); err != nil {
		fmt.Fprintln(os.Stderr, "semak:", err)
		os.Exit(1)
	}
}
