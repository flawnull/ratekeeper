package lhc

import (
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"testing"
)

const relTol = 1e-12

type golden struct {
	BXPerOrbit      uint64  `json:"bx_per_orbit"`
	OrbitsPerLSLog2 uint64  `json:"orbits_per_ls_log2"`
	OrbitsPerLS     uint64  `json:"orbits_per_ls"`
	BXPerLS         uint64  `json:"bx_per_ls"`
	BunchClockHz    float64 `json:"bunch_clock_hz"`
	BXPeriodNs      float64 `json:"bx_period_ns"`
	OrbitHz         float64 `json:"orbit_hz"`
	LSDurationS     float64 `json:"ls_duration_s"`
	LSOfOrbit       []struct {
		OrbitIndex uint64 `json:"orbit_index"`
		LS         uint64 `json:"ls"`
	} `json:"lumisection_of_orbit"`
}

func loadGolden(t *testing.T) golden {
	t.Helper()
	path := filepath.Join("..", "..", "..", "tests", "golden", "lhc_constants.json")
	raw, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read golden fixture: %v", err)
	}
	var g golden
	if err := json.Unmarshal(raw, &g); err != nil {
		t.Fatalf("parse golden fixture: %v", err)
	}
	return g
}

func TestIntegerConstantsMatchGolden(t *testing.T) {
	g := loadGolden(t)
	cases := []struct {
		name      string
		got, want uint64
	}{
		{"BXPerOrbit", BXPerOrbit, g.BXPerOrbit},
		{"OrbitsPerLSLog2", OrbitsPerLSLog2, g.OrbitsPerLSLog2},
		{"OrbitsPerLS", OrbitsPerLS, g.OrbitsPerLS},
		{"BXPerLS", BXPerLS, g.BXPerLS},
	}
	for _, c := range cases {
		if c.got != c.want {
			t.Errorf("%s = %d, golden %d", c.name, c.got, c.want)
		}
	}
}

func TestDerivedConstantsMatchGolden(t *testing.T) {
	g := loadGolden(t)
	cases := []struct {
		name      string
		got, want float64
	}{
		{"BunchClockHz", BunchClockHz, g.BunchClockHz},
		{"BXPeriodNs", BXPeriodNs, g.BXPeriodNs},
		{"OrbitHz", OrbitHz, g.OrbitHz},
		{"LSDurationS", LSDurationS, g.LSDurationS},
	}
	for _, c := range cases {
		if math.Abs(c.got-c.want) > relTol*math.Abs(c.want) {
			t.Errorf("%s = %.17g, golden %.17g", c.name, c.got, c.want)
		}
	}
}

func TestLumisectionOfOrbitMatchesGolden(t *testing.T) {
	g := loadGolden(t)
	if len(g.LSOfOrbit) == 0 {
		t.Fatal("golden fixture has no lumisection_of_orbit cases")
	}
	for _, c := range g.LSOfOrbit {
		if got := LumisectionOfOrbit(c.OrbitIndex); got != c.LS {
			t.Errorf("LumisectionOfOrbit(%d) = %d, golden %d", c.OrbitIndex, got, c.LS)
		}
	}
}

func FuzzLumisectionHoldsOrbitsPerLS(f *testing.F) {
	f.Add(uint64(0))
	f.Add(uint64(OrbitsPerLS - 1))
	f.Add(uint64(OrbitsPerLS))
	f.Fuzz(func(t *testing.T, orbitIndex uint64) {
		orbitIndex >>= 1 // keep LS*OrbitsPerLS from overflowing uint64
		ls := LumisectionOfOrbit(orbitIndex)
		first := (ls - 1) * OrbitsPerLS
		if orbitIndex < first || orbitIndex >= first+OrbitsPerLS {
			t.Fatalf("orbit %d placed in LS %d, which starts at orbit %d", orbitIndex, ls, first)
		}
	})
}
