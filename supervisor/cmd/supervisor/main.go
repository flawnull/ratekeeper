// Command supervisor runs the trigger supervisor: it configures the trigger
// over IPbus, reads its lumisection counters, steers the anomaly threshold
// to hold the L1 accept budget, falls back to a safe menu when the counters
// cannot be trusted, and records every menu in the conditions database.
//
// HTTP: GET /status (JSON), POST /override?threshold=N, GET /metrics
// (Prometheus text format). Logs are JSON lines with the run number.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/flawnull/ratekeeper/supervisor/internal/conditions"
	"github.com/flawnull/ratekeeper/supervisor/internal/control"
	"github.com/flawnull/ratekeeper/supervisor/internal/ipbus"
	"github.com/flawnull/ratekeeper/supervisor/internal/provenance"
	"github.com/flawnull/ratekeeper/supervisor/internal/runcontrol"
)

type options struct {
	target, db, httpAddr, modelProvenance string
	run                                   uint
	initial, safe                         uint
	window, resumeAfter, maxFailures      int
	poll, staleAfter, reconnect, timeout  time.Duration
	kp, kd                                float64
	maxStep, minThr, maxThr               uint
}

func parseFlags(args []string) (options, error) {
	var o options
	fs := flag.NewFlagSet("supervisor", flag.ContinueOnError)
	fs.StringVar(&o.target, "target", "127.0.0.1:50001", "IPbus address of the trigger (l1emu)")
	fs.StringVar(&o.db, "db", "memory", `conditions database: a PostgreSQL DSN, or "memory"`)
	fs.StringVar(&o.httpAddr, "http", "127.0.0.1:8080", "address of the status, override and metrics endpoints")
	fs.StringVar(&o.modelProvenance, "model-provenance", "rtl/generated/qae_score/PROVENANCE.json", "provenance of the RTL the trigger runs")
	fs.UintVar(&o.run, "run", 1, "run number")
	fs.UintVar(&o.initial, "initial-threshold", 2743, "threshold at configure, in score units (25 x the mean squared error); the default is the fixed menu of docs/RESULTS.md, F5")
	fs.UintVar(&o.safe, "safe-threshold", 3500, "lowest threshold of the safe menu, in score units; a higher one in force is kept")
	fs.IntVar(&o.window, "window-ls", 31, "closed lumisections per controller update (31 is about 20,000 events of Run 283408, the paper's batch)")
	fs.IntVar(&o.resumeAfter, "resume-after-ls", 5, "healthy lumisections before leaving the safe menu")
	fs.IntVar(&o.maxFailures, "max-failures", 5, "consecutive IPbus failures before the trigger counts as lost")
	fs.DurationVar(&o.poll, "poll", 20*time.Millisecond, "how often to read the trigger")
	fs.DurationVar(&o.staleAfter, "stale-after", time.Second, "no new lumisection for this long: counters are stale")
	fs.DurationVar(&o.reconnect, "reconnect-every", 500*time.Millisecond, "retry period while the trigger is lost")
	fs.DurationVar(&o.timeout, "ipbus-timeout", ipbus.DefaultOptions.Timeout, "IPbus reply timeout per attempt")
	fs.Float64Var(&o.kp, "kp", control.ADConfig.KpPerPercent, "proportional gain, score units per percentage point")
	fs.Float64Var(&o.kd, "kd", control.ADConfig.KdPerPercent, "derivative gain, score units per percentage point")
	fs.UintVar(&o.maxStep, "max-step", uint(control.ADConfig.MaxStep), "largest threshold change per update")
	fs.UintVar(&o.minThr, "min-threshold", uint(control.ADConfig.Min), "lowest threshold the controller or an operator may set")
	fs.UintVar(&o.maxThr, "max-threshold", uint(control.ADConfig.Max), "highest threshold the controller or an operator may set")
	if err := fs.Parse(args); err != nil {
		return o, fmt.Errorf("flags: %w", err)
	}
	return o, nil
}

func modelSpecHash(path string) (string, error) {
	raw, err := os.ReadFile(filepath.Clean(path)) // an operator-chosen path is the point
	if err != nil {
		return "", fmt.Errorf("read model provenance: %w", err)
	}
	var p struct {
		SpecHash string `json:"spec_hash"`
	}
	if err := json.Unmarshal(raw, &p); err != nil || p.SpecHash == "" {
		return "", fmt.Errorf("model provenance %s has no spec_hash: %w", path, err)
	}
	return p.SpecHash, nil
}

func u32(name string, v uint) (uint32, error) {
	if v > 1<<32-1 {
		return 0, fmt.Errorf("%s %d does not fit 32 bits", name, v)
	}
	return uint32(v), nil
}

func config(o options) (runcontrol.Config, error) {
	var c runcontrol.Config
	model, err := modelSpecHash(o.modelProvenance)
	if err != nil {
		return c, err
	}
	vals := map[string]uint32{}
	for name, v := range map[string]uint{
		"run": o.run, "initial-threshold": o.initial, "safe-threshold": o.safe,
		"max-step": o.maxStep, "min-threshold": o.minThr, "max-threshold": o.maxThr,
	} {
		if vals[name], err = u32(name, v); err != nil {
			return c, err
		}
	}
	c = runcontrol.Config{
		Run:           vals["run"],
		ModelSpecHash: model,
		Controller: control.Config{
			KpPerPercent: o.kp, KdPerPercent: o.kd, TargetPercent: control.TargetPercent,
			Min: vals["min-threshold"], Max: vals["max-threshold"], MaxStep: vals["max-step"],
		},
		InitialThreshold: vals["initial-threshold"],
		SafeThreshold:    vals["safe-threshold"],
		WindowLS:         o.window,
		Poll:             o.poll,
		StaleAfter:       o.staleAfter,
		ResumeAfterLS:    o.resumeAfter,
		MaxFailures:      o.maxFailures,
		ReconnectEvery:   o.reconnect,
	}
	hash, err := provenance.ContentHash(map[string]any{
		"kind": "supervisor_config", "model_spec_hash": model,
		"kp": o.kp, "kd": o.kd, "target_percent": control.TargetPercent,
		"min": int64(c.Controller.Min), "max": int64(c.Controller.Max), "max_step": int64(c.Controller.MaxStep),
		"initial": int64(c.InitialThreshold), "safe": int64(c.SafeThreshold), "window_ls": int64(c.WindowLS),
	})
	if err != nil {
		return c, fmt.Errorf("config hash: %w", err)
	}
	c.ConfigHash = hash
	return c, nil
}

func openStore(ctx context.Context, db string) (conditions.Store, error) {
	if db == "memory" {
		return conditions.NewMemory(), nil
	}
	s, err := conditions.OpenPostgres(ctx, db)
	if err != nil {
		return nil, fmt.Errorf("conditions database: %w", err)
	}
	return s, nil
}

func serveHTTP(sup *runcontrol.Supervisor, log *slog.Logger) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /status", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(sup.Status())
	})
	mux.HandleFunc("POST /override", func(w http.ResponseWriter, r *http.Request) {
		v, err := strconv.ParseUint(r.URL.Query().Get("threshold"), 10, 32)
		if err != nil {
			http.Error(w, "threshold must be an unsigned 32-bit integer", http.StatusBadRequest)
			return
		}
		if err := sup.Override(r.Context(), uint32(v)); err != nil {
			code := http.StatusInternalServerError
			if errors.Is(err, runcontrol.ErrOverride) {
				code = http.StatusUnprocessableEntity
			}
			http.Error(w, err.Error(), code)
			return
		}
		log.Info("override accepted", "threshold", v)
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		if _, err := io.WriteString(w, metrics(sup.Status())); err != nil {
			log.Warn("metrics", "err", err)
		}
	})
	return mux
}

// metrics renders the status in the Prometheus text format.
func metrics(st runcontrol.Status) string {
	var b strings.Builder
	fmt.Fprintf(&b, "# HELP ratekeeper_rate_hz L1 accept rate of the last closed lumisection (accept fraction x 40 MHz).\n")
	fmt.Fprintf(&b, "# TYPE ratekeeper_rate_hz gauge\nratekeeper_rate_hz{run=\"%d\"} %g\n", st.Run, st.LastRateHz)
	fmt.Fprintf(&b, "# TYPE ratekeeper_threshold gauge\nratekeeper_threshold{run=\"%d\"} %d\n", st.Run, st.Threshold)
	fmt.Fprintf(&b, "# TYPE ratekeeper_last_closed_ls gauge\nratekeeper_last_closed_ls{run=\"%d\"} %d\n", st.Run, st.LastClosedLS)
	fmt.Fprintf(&b, "# TYPE ratekeeper_alarms_total counter\nratekeeper_alarms_total{run=\"%d\"} %d\n", st.Run, st.Alarms)
	fmt.Fprintf(&b, "# TYPE ratekeeper_state gauge\n")
	for _, s := range []runcontrol.State{runcontrol.Halted, runcontrol.Configured, runcontrol.Running, runcontrol.Safe, runcontrol.Error} {
		v := 0
		if st.State == s {
			v = 1
		}
		fmt.Fprintf(&b, "ratekeeper_state{run=\"%d\",state=\"%s\"} %d\n", st.Run, s, v)
	}
	return b.String()
}

// dialUntilUp connects to the trigger, retrying while it does not answer:
// the emulator may start after the supervisor (docker-compose.yml starts
// both at once). Other errors, such as a bad address, are returned at once.
func dialUntilUp(ctx context.Context, target string, opts ipbus.Options, every time.Duration, log *slog.Logger) (*ipbus.Client, error) {
	for {
		client, err := ipbus.Dial(ctx, target, opts)
		if err == nil {
			return client, nil
		}
		if !errors.Is(err, ipbus.ErrTimeout) {
			return nil, fmt.Errorf("dial: %w", err)
		}
		log.Warn("trigger not answering yet; retrying", "target", target, "every", every)
		select {
		case <-ctx.Done():
			return nil, fmt.Errorf("dial: %w", ctx.Err())
		case <-time.After(every):
		}
	}
}

func run(ctx context.Context, args []string, log *slog.Logger) error {
	o, err := parseFlags(args)
	if err != nil {
		return err
	}
	cfg, err := config(o)
	if err != nil {
		return err
	}
	store, err := openStore(ctx, o.db)
	if err != nil {
		return err
	}
	defer func() { _ = store.Close() }()
	opts := ipbus.DefaultOptions
	opts.Timeout = o.timeout
	client, err := dialUntilUp(ctx, o.target, opts, o.reconnect, log)
	if err != nil {
		return fmt.Errorf("connect to the trigger: %w", err)
	}
	defer func() { _ = client.Close() }()
	sup, err := runcontrol.New(cfg, runcontrol.IPbusTrigger{Client: client}, store, log)
	if err != nil {
		return fmt.Errorf("configuration: %w", err)
	}
	srv := &http.Server{Addr: o.httpAddr, Handler: serveHTTP(sup, log), ReadHeaderTimeout: 5 * time.Second}
	go func() {
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Error("http", "err", err)
		}
	}()
	defer func() { _ = srv.Close() }()
	log.Info("supervisor starting", "target", o.target, "http", o.httpAddr, "config", cfg.ConfigHash, "model", cfg.ModelSpecHash)
	if err := sup.Run(ctx); err != nil {
		return fmt.Errorf("run: %w", err)
	}
	return nil
}

func main() {
	log := slog.New(slog.NewJSONHandler(os.Stderr, nil)).With("component", "supervisor")
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	err := run(ctx, os.Args[1:], log)
	stop()
	if err != nil {
		log.Error("supervisor failed", "err", err)
		os.Exit(1)
	}
}
