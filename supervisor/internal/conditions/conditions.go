// Package conditions is the append-only record of what the trigger was told
// to do and what it did, so that the menu applied to any event can be
// reconstructed offline (docs/DESIGN.md, sections 0 and 11).
//
// A menu is identified by its content hash (internal/provenance, the F4
// scheme shared with Python and C++), never by a name or a path. An interval
// of validity (IOV) says which menu was in force from a lumisection onward:
// IOVs are "since-only", the next IOV of the same run closes the previous
// one. Records are never updated or deleted, only appended.
//
// Lumisections are identified by their CMS lumisection number, which the
// trigger latches with each boundary (LS_NUMBER, docs/adr/0012), so records
// survive a reset of the trigger's own boundary counter.
package conditions

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/flawnull/ratekeeper/supervisor/internal/provenance"
)

// Menu is the trigger configuration that IOVs point to.
type Menu struct {
	ModelSpecHash string // content hash of the quantized model (rtl/generated/qae_score/spec.json)
	Threshold     uint32 // anomaly-score threshold, in score units
	Enabled       bool
	Safe          bool // the fallback menu, applied when the controller cannot be trusted
}

// Key is the menu's content hash.
func (m Menu) Key() (string, error) {
	key, err := provenance.ContentHash(m.description())
	if err != nil {
		return "", fmt.Errorf("menu key: %w", err)
	}
	return key, nil
}

func (m Menu) description() map[string]any {
	return map[string]any{
		"kind":            "ad_menu",
		"model_spec_hash": m.ModelSpecHash,
		"threshold":       int64(m.Threshold),
		"enabled":         m.Enabled,
		"safe":            m.Safe,
	}
}

// Run is one data-taking run.
type Run struct {
	Number     uint32
	StartedAt  time.Time
	ConfigHash string // content hash of the supervisor's configuration
}

// IOV puts a menu in force from lumisection SinceLS of a run until the next
// IOV of that run.
type IOV struct {
	Run     uint32
	SinceLS uint32
	MenuKey string
	Reason  string // e.g. "configure", "controller", "safe", "override", "recover"
	// The controller's memory when the IOV was written, so that a restarted
	// supervisor continues where it stopped.
	PreviousErrorPercent float64
	RecordedAt           time.Time
}

// Lumi is what the trigger reported for one closed lumisection.
type Lumi struct {
	Run              uint32
	LS               uint32
	Events           uint32
	Accepts          uint32
	AppliedThreshold uint32 // the trigger's LS_THRESHOLD readback
	RecordedAt       time.Time
}

// Alarm records a condition an operator should see.
type Alarm struct {
	Run        uint32
	LS         uint32
	Kind       string // e.g. "stale_counters", "ipbus_lost", "menu_mismatch"
	Detail     string
	RecordedAt time.Time
}

// Override records an operator's request for a threshold, accepted or not.
type Override struct {
	Run        uint32
	LS         uint32
	Requested  uint32
	Accepted   bool
	Reason     string
	RecordedAt time.Time
}

var (
	// ErrNotFound reports a missing run, menu or IOV.
	ErrNotFound = errors.New("not found")
	// ErrIOVOrder reports an IOV that does not start after the run's last one.
	ErrIOVOrder = errors.New("IOVs must start after the previous one")
	// ErrDuplicate reports a second record for the same run and lumisection.
	ErrDuplicate = errors.New("already recorded")
)

// Store is the conditions database. Implementations append; they never
// update or delete.
type Store interface {
	StartRun(ctx context.Context, r Run) error
	Run(ctx context.Context, number uint32) (Run, error)

	PutMenu(ctx context.Context, m Menu) (string, error) // idempotent; returns the key
	Menu(ctx context.Context, key string) (Menu, error)

	AppendIOV(ctx context.Context, iov IOV) error
	IOVs(ctx context.Context, run uint32) ([]IOV, error)    // ordered by SinceLS
	IOVAt(ctx context.Context, run, ls uint32) (IOV, error) // the IOV in force at ls
	LastIOV(ctx context.Context, run uint32) (IOV, error)   // ErrNotFound if none

	RecordLumi(ctx context.Context, l Lumi) error
	Lumis(ctx context.Context, run uint32) ([]Lumi, error) // ordered by LS

	RaiseAlarm(ctx context.Context, a Alarm) error
	Alarms(ctx context.Context, run uint32) ([]Alarm, error)

	RecordOverride(ctx context.Context, o Override) error
	Overrides(ctx context.Context, run uint32) ([]Override, error)

	Close() error
}
