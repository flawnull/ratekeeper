package e2e

import (
	"fmt"
	"math"
	"math/rand/v2"
	"sort"

	"github.com/flawnull/ratekeeper/supervisor/internal/conditions"
	"github.com/flawnull/ratekeeper/supervisor/internal/lhc"
)

// BudgetHz is the L1 accept budget the controller holds: 0.25% of 40 MHz.
const BudgetHz = 100e3

// resetThreshold is the trigger's threshold after reset (rtl/src/trigger_top.sv).
const resetThreshold = 1<<24 - 1

// WindowRates splits the recorded lumisections into consecutive windows of
// n and returns each window's rate in Hz (accept fraction x 40 MHz).
func WindowRates(lumis []conditions.Lumi, n int) []float64 {
	var rates []float64
	for i := 0; i+n <= len(lumis); i += n {
		var ev, acc uint64
		for _, l := range lumis[i : i+n] {
			ev += uint64(l.Events)
			acc += uint64(l.Accepts)
		}
		if ev > 0 {
			rates = append(rates, float64(acc)/float64(ev)*lhc.BunchClockHz)
		}
	}
	return rates
}

// Reconstruct checks offline menu reconstruction for n events drawn at
// random (seeded): each event's lumisection, the IOV in force there, and
// that IOV's threshold must equal the threshold the trigger reported
// applying. It returns the number of mismatches.
func Reconstruct(out Outcome, n int) (checked, mismatched int) {
	var cum []uint64
	var total uint64
	for _, l := range out.Lumis {
		total += uint64(l.Events)
		cum = append(cum, total)
	}
	if total == 0 {
		return 0, 0
	}
	rng := rand.New(rand.NewPCG(uint64(out.Run), 1)) //nolint:gosec // reproducible sampling, not security
	for range n {
		e := rng.Uint64N(total)
		i := sort.Search(len(cum), func(i int) bool { return cum[i] > e })
		lumi := out.Lumis[i]
		want := uint32(resetThreshold) // before the first IOV the trigger is in its reset state
		j := sort.Search(len(out.IOVs), func(j int) bool { return out.IOVs[j].SinceLS > lumi.LS })
		if j > 0 {
			want = out.Menus[out.IOVs[j-1].MenuKey]
		}
		checked++
		if want != lumi.AppliedThreshold {
			mismatched++
		}
	}
	return checked, mismatched
}

// Check returns every expectation that does not hold.
func Check(s Scenario, out Outcome) []string {
	var f []string
	fail := func(format string, args ...any) { f = append(f, fmt.Sprintf(format, args...)) }
	x := s.Expect
	f = append(f, out.ActionErrors...)

	if len(out.Lumis) == 0 {
		fail("no lumisections recorded")
		return f
	}
	// Always: IOVs strictly increase and never repeat the previous menu.
	for i := 1; i < len(out.IOVs); i++ {
		if out.IOVs[i].SinceLS <= out.IOVs[i-1].SinceLS {
			fail("IOV %d starts at %d, after %d", i, out.IOVs[i].SinceLS, out.IOVs[i-1].SinceLS)
		}
		if out.IOVs[i].MenuKey == out.IOVs[i-1].MenuKey {
			fail("IOVs %d and %d repeat menu %s", i-1, i, out.IOVs[i].MenuKey)
		}
	}

	rates := WindowRates(out.Lumis, x.WindowLS)
	if x.TailWindows > 0 {
		if len(rates) < x.TailWindows {
			fail("only %d rate windows", len(rates))
		} else {
			sum := 0.0
			for _, r := range rates[len(rates)-x.TailWindows:] {
				sum += r
			}
			mean := sum / float64(x.TailWindows)
			if dev := math.Abs(mean-BudgetHz) / BudgetHz * 100; dev > x.RateTolerancePercent {
				fail("last %d windows average %.1f kHz, %.1f%% from the 100 kHz budget (tolerance %.0f%%)",
					x.TailWindows, mean/1e3, dev, x.RateTolerancePercent)
			}
		}
	}
	if x.RateDropAtLeast > 0 && len(rates) >= 2 {
		if drop := (rates[0] - rates[len(rates)-1]) / rates[0] * 100; drop < x.RateDropAtLeast {
			fail("rate dropped %.1f%% from first to last window, expected at least %.0f%%", drop, x.RateDropAtLeast)
		}
	}
	if x.Burst != nil {
		f = append(f, checkBurst(*x.Burst, x.WindowLS, out.Lumis)...)
	}

	counts := map[string]int{}
	for _, a := range out.Alarms {
		counts[a.Kind]++
	}
	for kind, n := range x.AlarmsAtLeast {
		if counts[kind] < n {
			fail("%d %s alarms, expected at least %d", counts[kind], kind, n)
		}
	}
	if len(x.AlarmsAny) > 0 {
		n := 0
		for _, kind := range x.AlarmsAny {
			n += counts[kind]
		}
		if n == 0 {
			fail("no alarm of any of %v", x.AlarmsAny)
		}
	}
	for _, kind := range x.AlarmsNone {
		if counts[kind] > 0 {
			fail("%d %s alarms, expected none", counts[kind], kind)
		}
	}

	reasons := map[string]bool{}
	for _, iov := range out.IOVs {
		reasons[iov.Reason] = true
	}
	for _, r := range x.IOVReasons {
		if !reasons[r] {
			fail("no IOV with reason %q", r)
		}
	}

	if x.ReconstructEvents > 0 {
		checked, bad := Reconstruct(out, x.ReconstructEvents)
		if bad > 0 || checked != x.ReconstructEvents {
			fail("offline reconstruction: %d of %d events disagree with the applied threshold", bad, checked)
		}
	}

	rejected, accepted := 0, 0
	for _, o := range out.Overrides {
		if o.Accepted {
			accepted++
		} else {
			rejected++
		}
	}
	if rejected != x.OverridesRejected || accepted != x.OverridesAccepted {
		fail("overrides: %d rejected, %d accepted; expected %d and %d", rejected, accepted, x.OverridesRejected, x.OverridesAccepted)
	}

	if x.LumiGap {
		gap := false
		for i := 1; i < len(out.Lumis); i++ {
			gap = gap || out.Lumis[i].LS-out.Lumis[i-1].LS > 5
		}
		if !gap {
			fail("no gap in the recorded lumisections")
		}
	}
	for name, n := range x.EmulatorCountersAtLeast {
		if out.EmulatorIPbus[name] < n {
			fail("emulator %s = %v, expected at least %v", name, out.EmulatorIPbus[name], n)
		}
	}
	if x.EmulatorExitCode != nil && out.EmulatorExit != *x.EmulatorExitCode {
		fail("emulator exit code %d, expected %d", out.EmulatorExit, *x.EmulatorExitCode)
	}
	if x.NextThreshold != nil && (out.NextThreshold == nil || *out.NextThreshold != *x.NextThreshold) {
		fail("THRESHOLD_NEXT at the end %v, expected %d", out.NextThreshold, *x.NextThreshold)
	}
	if x.State != "" && (out.Status == nil || string(out.Status.State) != x.State) {
		got := "unknown"
		if out.Status != nil {
			got = string(out.Status.State)
		}
		fail("supervisor state near the end %s, expected %s", got, x.State)
	}
	return f
}

// checkBurst checks that a noise burst is visible in the trigger's own
// counters and that the threshold rose while it lasted.
func checkBurst(b Burst, windowLS int, lumis []conditions.Lumi) []string {
	var f []string
	var ev, acc uint64
	var before uint32
	var peak uint32
	seenBefore := false
	for _, l := range lumis {
		switch {
		case l.LS < b.FirstLS:
			before, seenBefore = l.AppliedThreshold, true
		case l.LS <= b.LastLS:
			peak = max(peak, l.AppliedThreshold)
			if l.LS < b.FirstLS+uint32(windowLS) { //nolint:gosec // window_ls is a small positive count
				ev += uint64(l.Events)
				acc += uint64(l.Accepts)
			}
		}
	}
	if !seenBefore {
		return append(f, fmt.Sprintf("no lumisection recorded before the burst at LS %d to compare the threshold with", b.FirstLS))
	}
	if ev == 0 {
		return append(f, fmt.Sprintf("no lumisections recorded in the burst's first window from LS %d", b.FirstLS))
	}
	if rate := float64(acc) / float64(ev) * lhc.BunchClockHz / 1e3; rate <= b.FirstWindowRateAboveKHz {
		f = append(f, fmt.Sprintf("burst's first window %.1f kHz, expected above %.0f kHz", rate, b.FirstWindowRateAboveKHz))
	}
	if peak <= before {
		f = append(f, fmt.Sprintf("threshold did not rise during the burst: %d before, at most %d during", before, peak))
	}
	return f
}
