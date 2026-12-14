package ipbus

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

type registersGolden struct {
	BusAddressBits uint32            `json:"bus_address_bits"`
	Magic          uint32            `json:"magic"`
	Version        uint32            `json:"version"`
	Reset          map[string]uint32 `json:"reset"`
	Registers      []struct {
		Name    string `json:"name"`
		Address uint32 `json:"address"`
		Access  string `json:"access"`
	} `json:"registers"`
}

// goRegisters maps each register name in tests/golden/registers.json to its Go constant.
var goRegisters = map[string]uint32{
	"MAGIC":            RegMagic,
	"VERSION":          RegVersion,
	"CTRL":             RegCtrl,
	"THRESHOLD_NEXT":   RegThresholdNext,
	"THRESHOLD_ACTIVE": RegThresholdActive,
	"LS_SEQ":           RegLSSeq,
	"LS_EVENTS":        RegLSEvents,
	"LS_ACCEPTS":       RegLSAccepts,
	"LS_THRESHOLD":     RegLSThreshold,
	"LIVE_EVENTS":      RegLiveEvents,
	"LIVE_ACCEPTS":     RegLiveAccepts,
	"LATENCY":          RegLatency,
	"LS_NUMBER":        RegLSNumber,
	"LIVE_LS_NUMBER":   RegLiveLSNumber,
}

func TestRegistersMatchGolden(t *testing.T) {
	raw, err := os.ReadFile(filepath.Join("..", "..", "..", "tests", "golden", "registers.json"))
	if err != nil {
		t.Fatalf("read golden fixture: %v", err)
	}
	var g registersGolden
	if err := json.Unmarshal(raw, &g); err != nil {
		t.Fatalf("parse golden fixture: %v", err)
	}
	if g.Magic != MagicValue || g.Version != VersionValue {
		t.Errorf("magic/version: golden %#x/%#x, Go %#x/%#x", g.Magic, g.Version, MagicValue, VersionValue)
	}
	if len(g.Registers) != len(goRegisters) {
		t.Errorf("golden has %d registers, Go has %d", len(g.Registers), len(goRegisters))
	}
	for _, r := range g.Registers {
		addr, ok := goRegisters[r.Name]
		switch {
		case !ok:
			t.Errorf("register %s has no Go constant", r.Name)
		case addr != r.Address:
			t.Errorf("register %s: golden %#x, Go %#x", r.Name, r.Address, addr)
		case r.Address >= 1<<g.BusAddressBits:
			t.Errorf("register %s at %#x is beyond the bus", r.Name, r.Address)
		}
	}
}
