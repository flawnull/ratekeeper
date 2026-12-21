package control

import (
	"errors"
	"math"
	"testing"
)

func cfg() Config {
	return Config{KpPerPercent: 2000, KdPerPercent: 100, TargetPercent: 0.25, Min: 10, Max: 100000, MaxStep: 500}
}

func TestRateAboveTargetRaisesTheThreshold(t *testing.T) {
	s, err := Update(cfg(), State{Threshold: 3000}, 0.35)
	if err != nil {
		t.Fatal(err)
	}
	// e = 0.1 pp: Kp e + Kd (e - 0) = 200 + 10.
	if s.State.Threshold != 3210 || math.Abs(s.ErrorPercent-0.1) > 1e-12 || s.Limited {
		t.Fatalf("%+v", s)
	}
}

func TestDerivativeUsesThePreviousError(t *testing.T) {
	c := cfg()
	c.KpPerPercent = 0
	s, _ := Update(c, State{Threshold: 3000, PreviousErrorPercent: 0.3}, 0.25)
	// e = 0, e - e_prev = -0.3: Kd * -0.3 = -30.
	if s.State.Threshold != 2970 {
		t.Fatalf("threshold %d", s.State.Threshold)
	}
}

func TestSlewLimitAndBounds(t *testing.T) {
	s, _ := Update(cfg(), State{Threshold: 3000}, 100)
	if s.State.Threshold != 3500 || !s.Limited {
		t.Fatalf("slew: %+v", s)
	}
	s, _ = Update(cfg(), State{Threshold: 20}, 0)
	if s.State.Threshold != 10 || !s.Limited {
		t.Fatalf("lower bound: %+v", s)
	}
}

func TestSteadyAtTargetStaysPut(t *testing.T) {
	s, _ := Update(ADConfig, State{Threshold: 2600}, TargetPercent)
	if s.State.Threshold != 2600 || s.Limited {
		t.Fatalf("%+v", s)
	}
}

func TestBadObservationsAreRejected(t *testing.T) {
	for _, a := range []float64{math.NaN(), math.Inf(1), -1, 101} {
		if _, err := Update(cfg(), State{Threshold: 100}, a); !errors.Is(err, ErrObservation) {
			t.Errorf("%v: got %v", a, err)
		}
	}
}

func TestValidate(t *testing.T) {
	if err := ADConfig.Validate(); err != nil {
		t.Fatal(err)
	}
	bad := []Config{
		{Min: 2, Max: 1, MaxStep: 1, TargetPercent: 0.25},
		{Min: 0, Max: 1, MaxStep: 0, TargetPercent: 0.25},
		{Min: 0, Max: 1, MaxStep: 1, TargetPercent: 0.25, KpPerPercent: math.NaN()},
		{Min: 0, Max: 1, MaxStep: 1, TargetPercent: 0},
	}
	for _, c := range bad {
		if err := c.Validate(); !errors.Is(err, ErrConfig) {
			t.Errorf("%+v: got %v", c, err)
		}
	}
}

func TestClamp(t *testing.T) {
	c := cfg()
	if v, ok := c.Clamp(5); v != 10 || ok {
		t.Error("below")
	}
	if v, ok := c.Clamp(1 << 30); v != 100000 || ok {
		t.Error("above")
	}
	if v, ok := c.Clamp(500); v != 500 || !ok {
		t.Error("within")
	}
}

// FuzzSafeguardsHold is the W2 gate's invariant: whatever the gains, state
// and observation, one update never leaves [Min, Max] and never moves the
// threshold by more than MaxStep (unless it starts out of bounds, when it
// may only move toward them).
func FuzzSafeguardsHold(f *testing.F) {
	f.Add(2000.0, 0.0, uint32(1), uint32(1<<24-1), uint32(1000), uint32(2600), 0.0, 0.5)
	f.Add(1e12, -1e12, uint32(5), uint32(6), uint32(1), uint32(0), 99.0, 0.0)
	f.Fuzz(func(t *testing.T, kp, kd float64, lo, hi, maxStep, thr uint32, prev, observed float64) {
		c := Config{KpPerPercent: kp, KdPerPercent: kd, TargetPercent: 0.25, Min: lo, Max: hi, MaxStep: maxStep}
		if c.Validate() != nil || math.IsNaN(prev) || math.IsInf(prev, 0) {
			return
		}
		s, err := Update(c, State{Threshold: thr, PreviousErrorPercent: prev}, observed)
		if err != nil {
			return
		}
		got := s.State.Threshold
		if got < lo || got > hi {
			t.Fatalf("threshold %d outside [%d, %d]", got, lo, hi)
		}
		if thr >= lo && thr <= hi {
			d := int64(got) - int64(thr)
			if d > int64(maxStep) || -d > int64(maxStep) {
				t.Fatalf("moved %d with max step %d", d, maxStep)
			}
		}
	})
}

func TestOutOfBandNeedsMoreThanAFluctuation(t *testing.T) {
	for _, c := range []struct {
		name            string
		events, accepts uint64
		want            bool
	}{
		{"no events", 0, 0, false},
		{"on budget", 20_000, 50, false},
		{"one unlucky lumisection", 640, 5, false},         // 1.8 expected
		{"one lumisection far over budget", 640, 12, true}, // 1.8 expected
		{"three lumisections at 350 kHz", 1920, 17, false}, // 5.3 expected: not yet sure
		{"four lumisections at 350 kHz", 2560, 22, true},   // 7.0 expected
		{"a full window 20% over the band", 20_000, 66, false},
		{"six silent lumisections", 3840, 0, false}, // 8.6 expected at 90 kHz
		{"seven silent lumisections", 4480, 0, true},
		{"a full window at 70 kHz", 20_000, 35, false},
		{"real counting, 1% above the band", 934_281_216, 2_594_967, true},
		{"real counting, 1% inside its upper edge", 934_281_216, 2_543_580, false},
		{"real counting, 1% inside its lower edge", 934_281_216, 2_123_154, false},
		{"real counting, 1% below the band", 934_281_216, 2_081_112, true},
	} {
		if got := OutOfBand(c.events, c.accepts); got != c.want {
			t.Errorf("%s: %d of %d: got %v", c.name, c.accepts, c.events, got)
		}
	}
}
