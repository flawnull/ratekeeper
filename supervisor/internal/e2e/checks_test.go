package e2e

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/flawnull/ratekeeper/supervisor/internal/conditions"
)

// lumis builds lumisections 1..n of 640 events at the given threshold, with
// accepts(ls) accepts each.
func lumis(n int, threshold func(ls uint32) uint32, accepts func(ls uint32) uint32) []conditions.Lumi {
	out := make([]conditions.Lumi, 0, n)
	for ls := uint32(1); ls <= uint32(n); ls++ { //nolint:gosec // small test sizes
		out = append(out, conditions.Lumi{LS: ls, Events: 640, Accepts: accepts(ls), AppliedThreshold: threshold(ls)})
	}
	return out
}

func TestCheckBurst(t *testing.T) {
	burst := Burst{FirstLS: 100, LastLS: 160, FirstWindowRateAboveKHz: 150}
	inBurst := func(ls uint32) bool { return ls >= burst.FirstLS && ls <= burst.LastLS }
	flat := func(uint32) uint32 { return 3000 }
	rising := func(ls uint32) uint32 {
		if ls > 120 {
			return 3500
		}
		return 3000
	}
	// 4 accepts out of 640 is 250 kHz; 2 is 125 kHz.
	loud := func(ls uint32) uint32 {
		if inBurst(ls) {
			return 4
		}
		return 2
	}
	quiet := func(uint32) uint32 { return 2 }

	cases := []struct {
		name  string
		lumis []conditions.Lumi
		want  []string
	}{
		{"visible burst, threshold rises", lumis(300, rising, loud), nil},
		{"burst not visible", lumis(300, rising, quiet), []string{"first window"}},
		{"threshold never rises", lumis(300, flat, loud), []string{"did not rise"}},
		{"no lumisections in the burst", lumis(50, rising, loud), []string{"no lumisections recorded in"}},
		{"nothing recorded before the burst", lumis(300, rising, loud)[99:], []string{"no lumisection recorded before"}},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			got := checkBurst(burst, 31, c.lumis)
			if len(got) != len(c.want) {
				t.Fatalf("got %q, want failures containing %q", got, c.want)
			}
			for i, w := range c.want {
				if !strings.Contains(got[i], w) {
					t.Errorf("failure %q does not mention %q", got[i], w)
				}
			}
		})
	}
}

func TestScenarioFilesRejectUnknownKeys(t *testing.T) {
	path := filepath.Join(t.TempDir(), "typo.yaml")
	doc := "name: typo\nrun: 1\nls_period_ms: 30\nmax_ls: 10\nexpect:\n  tail_window: 4\n"
	if err := os.WriteFile(path, []byte(doc), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, err := Load(path); err == nil {
		t.Fatal("a misspelt expectation (tail_window) was accepted")
	}
}

func TestTheCommittedScenariosLoad(t *testing.T) {
	for _, dir := range []string{"../../../e2e/scenarios", "../../../e2e/full"} {
		files, err := filepath.Glob(filepath.Join(dir, "*.yaml"))
		if err != nil || len(files) == 0 {
			t.Fatalf("no scenarios in %s", dir)
		}
		for _, f := range files {
			if _, err := Load(f); err != nil {
				t.Error(err)
			}
		}
	}
}

func TestAlarmsAnyNeedsOneOfTheKinds(t *testing.T) {
	s := Scenario{Expect: Expect{WindowLS: 31, AlarmsAny: []string{"ipbus_lost", "trigger_reset"}}}
	base := Outcome{Lumis: lumis(40, func(uint32) uint32 { return 3000 }, func(uint32) uint32 { return 2 })}
	for _, c := range []struct {
		kinds []string
		ok    bool
	}{
		{[]string{"trigger_reset"}, true},
		{[]string{"ipbus_lost"}, true},
		{[]string{"stale_counters"}, false},
		{nil, false},
	} {
		out := base
		out.Alarms = nil
		for _, k := range c.kinds {
			out.Alarms = append(out.Alarms, conditions.Alarm{Kind: k})
		}
		failed := false
		for _, f := range Check(s, out) {
			failed = failed || strings.Contains(f, "no alarm of any of")
		}
		if failed == c.ok {
			t.Errorf("alarms %v: failed %v, want %v", c.kinds, failed, !c.ok)
		}
	}
}
