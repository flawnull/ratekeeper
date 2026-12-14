package e2e

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"sync"
	"syscall"
	"time"

	"github.com/flawnull/ratekeeper/supervisor/internal/conditions"
	"github.com/flawnull/ratekeeper/supervisor/internal/ipbus"
	"github.com/flawnull/ratekeeper/supervisor/internal/runcontrol"
)

// Env is where the binaries, the replay and the database are.
type Env struct {
	Emulator        string // path to l1emu
	Supervisor      string // path to the supervisor binary
	Replay          string // replay file
	ModelProvenance string // rtl/generated/qae_score/PROVENANCE.json
	DSN             string // PostgreSQL
	LogDir          string // process logs go here
}

// emulator is one l1emu process and what its log says.
type emulator struct {
	cmd      *exec.Cmd
	mu       sync.Mutex
	replayed int    // lumisections replayed by this process
	lastLS   uint32 // CMS number of the last one
	ipbus    map[string]float64
	done     chan struct{}
	exitCode int
}

func freePort(network string) (int, error) {
	switch network {
	case "udp":
		c, err := net.ListenPacket("udp", "127.0.0.1:0")
		if err != nil {
			return 0, fmt.Errorf("free port: %w", err)
		}
		defer func() { _ = c.Close() }()
		addr, _ := c.LocalAddr().(*net.UDPAddr)
		return addr.Port, nil
	default:
		l, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			return 0, fmt.Errorf("free port: %w", err)
		}
		defer func() { _ = l.Close() }()
		addr, _ := l.Addr().(*net.TCPAddr)
		return addr.Port, nil
	}
}

func startEmulator(env Env, s Scenario, port int, startLS uint32, maxLS int, logPath string) (*emulator, error) {
	args := []string{
		"--replay", env.Replay, "--port", strconv.Itoa(port),
		"--ls-period-ms", strconv.Itoa(s.LSPeriodMs), "--max-ls", strconv.Itoa(maxLS),
		"--start-ls", strconv.FormatUint(uint64(startLS), 10),
	}
	if startLS == 0 { // faults apply to the first process only
		args = append(args, s.EmulatorArgs...)
	}
	cmd := exec.Command(env.Emulator, args...) //nolint:gosec // the runner's own binaries
	stderr, err := cmd.StderrPipe()
	if err != nil {
		return nil, fmt.Errorf("emulator: %w", err)
	}
	logFile, err := os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o600) //nolint:gosec // the runner's log dir
	if err != nil {
		return nil, fmt.Errorf("emulator log: %w", err)
	}
	if err := cmd.Start(); err != nil {
		_ = logFile.Close()
		return nil, fmt.Errorf("start emulator: %w", err)
	}
	e := &emulator{cmd: cmd, done: make(chan struct{}), ipbus: map[string]float64{}}
	listening := make(chan struct{})
	go func() {
		defer func() { _ = logFile.Close() }()
		sc := bufio.NewScanner(io.TeeReader(stderr, logFile))
		once := sync.Once{}
		for sc.Scan() {
			var line map[string]any
			if json.Unmarshal(sc.Bytes(), &line) != nil {
				continue
			}
			switch line["msg"] {
			case "listening":
				once.Do(func() { close(listening) })
			case "lumisection":
				e.mu.Lock()
				e.replayed++
				if ls, ok := line["ls"].(float64); ok {
					e.lastLS = uint32(ls)
				}
				e.mu.Unlock()
			case "stopped":
				e.mu.Lock()
				for k, v := range line {
					if f, ok := v.(float64); ok {
						e.ipbus[k] = f
					}
				}
				e.mu.Unlock()
			}
		}
		_ = cmd.Wait()
		e.exitCode = cmd.ProcessState.ExitCode()
		close(e.done)
	}()
	select {
	case <-listening:
		return e, nil
	case <-e.done:
		return nil, fmt.Errorf("emulator exited before listening (code %d); see %s", e.exitCode, logPath)
	case <-time.After(30 * time.Second):
		_ = cmd.Process.Kill()
		return nil, errors.New("emulator did not start within 30 s")
	}
}

func (e *emulator) alive() bool {
	select {
	case <-e.done:
		return false
	default:
		return true
	}
}

func (e *emulator) progress() (int, uint32) {
	e.mu.Lock()
	defer e.mu.Unlock()
	return e.replayed, e.lastLS
}

// supervisor is one supervisor process.
type supervisor struct {
	cmd  *exec.Cmd
	done chan struct{}
}

// stop asks the supervisor to stop and waits for it, killing it after a
// grace period, so its last writes are in the database before they are read.
func (p *supervisor) stop() {
	select {
	case <-p.done:
		return
	default:
	}
	_ = p.cmd.Process.Signal(syscall.SIGTERM)
	select {
	case <-p.done:
	case <-time.After(5 * time.Second):
		_ = p.cmd.Process.Kill()
		<-p.done
	}
}

func startSupervisor(env Env, s Scenario, ipbusPort, httpPort int, logPath string) (*supervisor, error) {
	args := []string{
		"--target", fmt.Sprintf("127.0.0.1:%d", ipbusPort), "--db", env.DSN,
		"--run", strconv.FormatUint(uint64(s.Run), 10), "--http", fmt.Sprintf("127.0.0.1:%d", httpPort),
		"--model-provenance", env.ModelProvenance,
		"--poll", "5ms", "--stale-after", fmt.Sprintf("%dms", 15*s.LSPeriodMs),
		"--reconnect-every", "100ms",
	}
	args = append(args, s.SupervisorArgs...)
	cmd := exec.Command(env.Supervisor, args...)                                     //nolint:gosec // the runner's own binaries
	logFile, err := os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o600) //nolint:gosec // the runner's log dir
	if err != nil {
		return nil, fmt.Errorf("supervisor log: %w", err)
	}
	cmd.Stderr = logFile
	if err := cmd.Start(); err != nil {
		_ = logFile.Close()
		return nil, fmt.Errorf("start supervisor: %w", err)
	}
	p := &supervisor{cmd: cmd, done: make(chan struct{})}
	go func() {
		_ = cmd.Wait()
		_ = logFile.Close()
		close(p.done)
	}()
	return p, nil
}

// kill stops an emulator that is still running and waits for it.
func (e *emulator) kill() {
	if e.alive() {
		_ = e.cmd.Process.Kill()
		<-e.done
	}
}

func status(httpPort int) (runcontrol.Status, error) {
	var st runcontrol.Status
	c := http.Client{Timeout: time.Second}
	resp, err := c.Get(fmt.Sprintf("http://127.0.0.1:%d/status", httpPort))
	if err != nil {
		return st, fmt.Errorf("status: %w", err)
	}
	defer func() { _ = resp.Body.Close() }()
	if err := json.NewDecoder(resp.Body).Decode(&st); err != nil {
		return st, fmt.Errorf("status: %w", err)
	}
	return st, nil
}

func override(httpPort int, threshold uint32) (int, error) {
	c := http.Client{Timeout: 2 * time.Second}
	resp, err := c.Post(fmt.Sprintf("http://127.0.0.1:%d/override?threshold=%d", httpPort, threshold), "text/plain", nil)
	if err != nil {
		return 0, fmt.Errorf("override: %w", err)
	}
	_ = resp.Body.Close()
	return resp.StatusCode, nil
}

// Outcome is what a run produced, for the checks and the report.
type Outcome struct {
	Scenario       string                `json:"scenario"`
	Run            uint32                `json:"run"`
	Status         *runcontrol.Status    `json:"status_near_end"`
	EmulatorExit   int                   `json:"emulator_exit_code"`
	EmulatorIPbus  map[string]float64    `json:"emulator_ipbus"`
	NextThreshold  *uint32               `json:"next_threshold_at_end"`
	ActionErrors   []string              `json:"action_errors"`
	Lumis          []conditions.Lumi     `json:"lumis"`
	IOVs           []conditions.IOV      `json:"iovs"`
	Menus          map[string]uint32     `json:"menu_thresholds"`
	Alarms         []conditions.Alarm    `json:"alarms"`
	Overrides      []conditions.Override `json:"overrides"`
	Failures       []string              `json:"failures"`
	DurationSecond float64               `json:"duration_s"`
}

// Run executes a scenario and checks it.
func Run(ctx context.Context, env Env, s Scenario) (Outcome, error) {
	start := time.Now()
	out := Outcome{Scenario: s.Name, Run: s.Run}
	if err := runIsNew(ctx, env.DSN, s.Run); err != nil {
		return out, err
	}
	ipbusPort, err := freePort("udp")
	if err != nil {
		return out, err
	}
	httpPort, err := freePort("tcp")
	if err != nil {
		return out, err
	}
	emuLog := filepath.Join(env.LogDir, s.Name+".l1emu.log")
	supLog := filepath.Join(env.LogDir, s.Name+".supervisor.log")
	for _, p := range []string{emuLog, supLog} {
		_ = os.Remove(p)
	}

	emu, err := startEmulator(env, s, ipbusPort, 0, s.MaxLS, emuLog)
	if err != nil {
		return out, err
	}
	sup, err := startSupervisor(env, s, ipbusPort, httpPort, supLog)
	if err != nil {
		emu.kill()
		return out, err
	}
	// Whatever happens below, no process outlives the scenario.
	defer func() {
		sup.stop()
		emu.kill()
	}()
	total := func() int { n, _ := emu.progress(); return n }
	base := 0 // lumisections replayed by earlier emulator processes
	actions := append([]Action(nil), s.Actions...)
	captured := -1 // lumisections replayed at the last status capture

	deadline := time.Now().Add(time.Duration(s.MaxLS*s.LSPeriodMs)*time.Millisecond*3 + 60*time.Second)
	for time.Now().Before(deadline) && ctx.Err() == nil {
		replayed := base + total()
		for len(actions) > 0 && replayed >= actions[0].AfterLS {
			a := actions[0]
			actions = actions[1:]
			switch a.Do {
			case "override":
				code, err := override(httpPort, a.Threshold)
				if err != nil || (a.ExpectStatus != 0 && code != a.ExpectStatus) {
					out.ActionErrors = append(out.ActionErrors, fmt.Sprintf("override %d: status %d, %v", a.Threshold, code, err))
				}
			case "kill_supervisor":
				_ = sup.cmd.Process.Signal(syscall.SIGKILL)
				<-sup.done
			case "start_supervisor":
				if sup, err = startSupervisor(env, s, ipbusPort, httpPort, supLog); err != nil {
					return out, err
				}
			case "kill_emulator":
				_ = emu.cmd.Process.Signal(syscall.SIGKILL)
				<-emu.done
			case "start_emulator":
				<-emu.done
				n, last := emu.progress()
				base += n
				if emu, err = startEmulator(env, s, ipbusPort, last+a.SkipLS, s.MaxLS-base, emuLog); err != nil {
					return out, err
				}
			default:
				out.ActionErrors = append(out.ActionErrors, "unknown action "+a.Do)
			}
		}
		// The supervisor's state while the emulator still runs: once the
		// replay ends, the trigger is gone and the supervisor declares it lost.
		if replayed >= captured+5 && emu.alive() {
			if st, err := status(httpPort); err == nil {
				out.Status = &st
				captured = replayed
				if s.Expect.NextThreshold != nil {
					out.NextThreshold = readNextThreshold(ctx, ipbusPort)
				}
			}
		}
		select {
		case <-emu.done:
			if len(actions) == 0 || actions[0].Do != "start_emulator" {
				goto finished
			}
		case <-time.After(5 * time.Millisecond):
		}
	}
finished:
	if emu.alive() { // the deadline passed with the replay still running
		out.ActionErrors = append(out.ActionErrors, "scenario timed out before the replay ended")
		emu.kill()
	}
	out.EmulatorExit = emu.exitCode
	emu.mu.Lock()
	out.EmulatorIPbus = emu.ipbus
	emu.mu.Unlock()
	sup.stop()
	if err := collect(ctx, env, &out); err != nil {
		return out, err
	}
	out.Failures = Check(s, out)
	out.DurationSecond = time.Since(start).Seconds()
	return out, nil
}

func readNextThreshold(ctx context.Context, port int) *uint32 {
	// Untracked: the supervisor is the target's tracked client.
	opts := ipbus.DefaultOptions
	opts.Untracked = true
	c, err := ipbus.Dial(ctx, fmt.Sprintf("127.0.0.1:%d", port), opts)
	if err != nil {
		return nil
	}
	defer func() { _ = c.Close() }()
	v, err := c.Read(ctx, ipbus.RegThresholdNext, 1)
	if err != nil {
		return nil
	}
	return &v[0]
}

// runIsNew refuses a run number the database already has: the supervisor
// would resume that run instead of starting the scenario from scratch.
func runIsNew(ctx context.Context, dsn string, run uint32) error {
	store, err := conditions.OpenPostgres(ctx, dsn)
	if err != nil {
		return fmt.Errorf("conditions database: %w", err)
	}
	defer func() { _ = store.Close() }()
	switch _, err := store.Run(ctx, run); {
	case errors.Is(err, conditions.ErrNotFound):
		return nil
	case err != nil:
		return fmt.Errorf("run %d: %w", run, err)
	default:
		return fmt.Errorf("run %d is already in the conditions database; pass another -run-base", run)
	}
}

func collect(ctx context.Context, env Env, out *Outcome) error {
	store, err := conditions.OpenPostgres(ctx, env.DSN)
	if err != nil {
		return fmt.Errorf("conditions database: %w", err)
	}
	defer func() { _ = store.Close() }()
	run := out.Run
	if out.Lumis, err = store.Lumis(ctx, run); err != nil {
		return fmt.Errorf("lumis: %w", err)
	}
	if out.IOVs, err = store.IOVs(ctx, run); err != nil {
		return fmt.Errorf("IOVs: %w", err)
	}
	if out.Alarms, err = store.Alarms(ctx, run); err != nil {
		return fmt.Errorf("alarms: %w", err)
	}
	if out.Overrides, err = store.Overrides(ctx, run); err != nil {
		return fmt.Errorf("overrides: %w", err)
	}
	out.Menus = map[string]uint32{}
	for _, iov := range out.IOVs {
		m, err := store.Menu(ctx, iov.MenuKey)
		if err != nil {
			return fmt.Errorf("menu: %w", err)
		}
		out.Menus[iov.MenuKey] = m.Threshold
	}
	return nil
}
