// Package e2e runs end-to-end scenarios: the emulator (l1emu) and the
// supervisor as real processes, faults injected on schedule, and assertions
// on the conditions database (docs/DESIGN.md, W3 and section 8).
package e2e

import (
	"bytes"
	"fmt"
	"os"

	"gopkg.in/yaml.v3"
)

// Scenario is one end-to-end run, read from YAML.
type Scenario struct {
	Name           string   `yaml:"name"`
	Description    string   `yaml:"description"`
	Run            uint32   `yaml:"run"`
	LSPeriodMs     int      `yaml:"ls_period_ms"`
	MaxLS          int      `yaml:"max_ls"`
	EmulatorArgs   []string `yaml:"emulator_args"`
	SupervisorArgs []string `yaml:"supervisor_args"`
	Actions        []Action `yaml:"actions"`
	Expect         Expect   `yaml:"expect"`
}

// Action happens once the emulator has replayed AfterLS lumisections in total.
type Action struct {
	AfterLS int    `yaml:"after_ls"`
	Do      string `yaml:"do"` // override, kill_emulator, start_emulator, kill_supervisor, start_supervisor
	// override
	Threshold    uint32 `yaml:"threshold"`
	ExpectStatus int    `yaml:"expect_status"`
	// start_emulator: resume this many lumisection numbers after the last one replayed
	SkipLS uint32 `yaml:"skip_ls"`
}

// Expect lists what must hold after the run.
type Expect struct {
	State                string         `yaml:"state"`                  // supervisor state near the end of the replay
	WindowLS             int            `yaml:"window_ls"`              // lumisections per rate window (default 31)
	TailWindows          int            `yaml:"tail_windows"`           // windows at the end checked against the budget
	RateTolerancePercent float64        `yaml:"rate_tolerance_percent"` // of 100 kHz, for the tail windows' mean
	RateDropAtLeast      float64        `yaml:"rate_drop_at_least_percent"`
	Burst                *Burst         `yaml:"burst"` // an injected noise burst must raise the rate and the threshold
	AlarmsAtLeast        map[string]int `yaml:"alarms_at_least"`
	AlarmsNone           []string       `yaml:"alarms_none"`
	// AlarmsAny needs at least one alarm of any of these kinds: a fault the
	// supervisor can detect in more than one way, depending on timing.
	AlarmsAny         []string `yaml:"alarms_any"`
	IOVReasons        []string `yaml:"iov_reasons"` // must all appear
	ReconstructEvents int      `yaml:"reconstruct_events"`
	OverridesRejected int      `yaml:"overrides_rejected"`
	OverridesAccepted int      `yaml:"overrides_accepted"`
	LumiGap           bool     `yaml:"lumi_gap"` // recorded lumisections skip numbers (a restart)
	EmulatorExitCode  *int     `yaml:"emulator_exit_code"`
	NextThreshold     *uint32  `yaml:"next_threshold"` // THRESHOLD_NEXT read from the trigger at the end
	// The emulator's closing counters, e.g. ipbus_lost_by_fault.
	EmulatorCountersAtLeast map[string]float64 `yaml:"emulator_counters_at_least"`
}

// Burst describes the lumisections of an injected noise burst
// (the emulator's --spike) and how strongly it must show.
type Burst struct {
	FirstLS uint32 `yaml:"first_ls"`
	LastLS  uint32 `yaml:"last_ls"`
	// The rate over the burst's first window, before the controller can
	// respond, must exceed this.
	FirstWindowRateAboveKHz float64 `yaml:"first_window_rate_above_khz"`
}

// Load reads a scenario file.
func Load(path string) (Scenario, error) {
	raw, err := os.ReadFile(path) //nolint:gosec // scenario files are chosen by the operator
	if err != nil {
		return Scenario{}, fmt.Errorf("read scenario: %w", err)
	}
	var s Scenario
	// Unknown keys are errors: a misspelt expectation would otherwise be
	// dropped and never checked.
	dec := yaml.NewDecoder(bytes.NewReader(raw))
	dec.KnownFields(true)
	if err := dec.Decode(&s); err != nil {
		return Scenario{}, fmt.Errorf("parse %s: %w", path, err)
	}
	if s.Name == "" || s.Run == 0 || s.MaxLS <= 0 || s.LSPeriodMs <= 0 {
		return Scenario{}, fmt.Errorf("%s: name, run, max_ls and ls_period_ms are required", path)
	}
	if s.Expect.WindowLS == 0 {
		s.Expect.WindowLS = 31
	}
	return s, nil
}
