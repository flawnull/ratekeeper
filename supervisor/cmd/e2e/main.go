// Command e2e runs the end-to-end scenarios (docs/DESIGN.md, section 8):
// the emulator and the supervisor as real processes against a PostgreSQL
// conditions database, faults injected on schedule, and assertions on what
// the database recorded. It writes one JSON report per scenario and exits
// non-zero if any scenario fails.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"path/filepath"
	"sort"
	"syscall"
	"time"

	"github.com/flawnull/ratekeeper/supervisor/internal/e2e"
)

func main() {
	var env e2e.Env
	var scenarios, only string
	var runBase uint
	flag.StringVar(&env.Emulator, "l1emu", "build/l1emu/dev/l1emu", "emulator binary")
	flag.StringVar(&env.Supervisor, "supervisor", "build/bin/supervisor", "supervisor binary")
	flag.StringVar(&env.Replay, "replay", "build/replay/ci.rkrp", "replay file")
	flag.StringVar(&env.ModelProvenance, "model-provenance", "rtl/generated/qae_score/PROVENANCE.json", "provenance of the RTL")
	flag.StringVar(&env.DSN, "db", os.Getenv("RATEKEEPER_PG_DSN"), "PostgreSQL DSN (default $RATEKEEPER_PG_DSN)")
	flag.StringVar(&env.LogDir, "out", "build/e2e", "directory for logs and reports")
	flag.StringVar(&scenarios, "scenarios", "e2e/scenarios", "directory of scenario YAML files")
	flag.StringVar(&only, "only", "", "run only the scenario with this name")
	// The conditions database is append-only, so every invocation needs run
	// numbers of its own: scenario run IDs (1 to 99) are offset by this base.
	flag.UintVar(&runBase, "run-base", uint(time.Now().UnixMilli()/1000%1_000_000)*100, //nolint:gosec // non-negative, below 1e6
		"added to each scenario's run ID")
	flag.Parse()
	if env.DSN == "" {
		fmt.Fprintln(os.Stderr, "e2e: no database; set RATEKEEPER_PG_DSN or -db (scripts/pg_local.sh start)")
		os.Exit(2)
	}
	if err := os.MkdirAll(env.LogDir, 0o750); err != nil {
		fmt.Fprintln(os.Stderr, "e2e:", err)
		os.Exit(1)
	}
	for _, p := range []*string{&env.Emulator, &env.Supervisor, &env.Replay, &env.ModelProvenance} {
		if abs, err := filepath.Abs(*p); err == nil {
			*p = abs
		}
	}
	files, err := filepath.Glob(filepath.Join(scenarios, "*.yaml"))
	if err != nil || len(files) == 0 {
		fmt.Fprintf(os.Stderr, "e2e: no scenario files in %s\n", scenarios)
		os.Exit(2)
	}
	sort.Strings(files)
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)

	failed, ran := 0, 0
	for _, f := range files {
		s, err := e2e.Load(f)
		if err != nil {
			fmt.Fprintln(os.Stderr, "e2e:", err)
			failed++
			continue
		}
		if only != "" && s.Name != only {
			continue
		}
		if s.Run >= 100 || runBase > 1<<32-1-100 {
			fmt.Fprintf(os.Stderr, "e2e: %s: run ID must be below 100\n", s.Name)
			failed++
			continue
		}
		s.Run += uint32(runBase) //nolint:gosec // checked above
		ran++
		out, err := e2e.Run(ctx, env, s)
		if err != nil {
			out.Failures = append(out.Failures, err.Error())
		}
		report, _ := json.MarshalIndent(out, "", "  ")
		_ = os.WriteFile(filepath.Join(env.LogDir, s.Name+".json"), append(report, '\n'), 0o600)
		verdict := "PASS"
		if len(out.Failures) > 0 {
			verdict = "FAIL"
			failed++
		}
		fmt.Printf("%-4s %-28s %4d lumisections  %3d IOVs  %2d alarms  %5.1f s\n",
			verdict, s.Name, len(out.Lumis), len(out.IOVs), len(out.Alarms), out.DurationSecond)
		for _, msg := range out.Failures {
			fmt.Printf("       - %s\n", msg)
		}
	}
	stop()
	if ran == 0 {
		fmt.Fprintf(os.Stderr, "e2e: no scenario ran (-only %q)\n", only)
		os.Exit(2)
	}
	if failed > 0 {
		os.Exit(1)
	}
}
