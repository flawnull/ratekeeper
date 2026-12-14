package runcontrol

import (
	"context"
	"fmt"

	"github.com/flawnull/ratekeeper/supervisor/internal/ipbus"
)

// Snapshot is one consistent read of the trigger's registers.
type Snapshot struct {
	Enabled         bool
	ThresholdNext   uint32
	ThresholdActive uint32
	Seq             uint32 // lumisection boundaries since the trigger's reset
	ClosedLS        uint32 // CMS number of the last closed lumisection (0: none yet)
	LiveLS          uint32 // CMS number of the lumisection in progress
	Events          uint32 // of ClosedLS
	Accepts         uint32 // of ClosedLS
	Applied         uint32 // threshold in force during ClosedLS
}

// Trigger is what the supervisor needs from the trigger hardware.
type Trigger interface {
	Identify(ctx context.Context) error
	Snapshot(ctx context.Context) (Snapshot, error)
	SetThreshold(ctx context.Context, t uint32) error
	SetEnabled(ctx context.Context, on bool) error
	Reconnect(ctx context.Context) error
}

// IPbusTrigger is a Trigger behind an IPbus client.
type IPbusTrigger struct {
	Client *ipbus.Client
}

// Identify checks that the target is a ratekeeper trigger.
func (t IPbusTrigger) Identify(ctx context.Context) error {
	v, err := t.Client.Read(ctx, ipbus.RegMagic, 1)
	if err != nil {
		return fmt.Errorf("identify: %w", err)
	}
	if v[0] != ipbus.MagicValue {
		return fmt.Errorf("identify: magic %#08x, want %#08x", v[0], ipbus.MagicValue)
	}
	return nil
}

// Snapshot reads LS_SEQ, then CTRL through LIVE_LS_NUMBER in one
// transaction, then LS_SEQ again. The registers are read one bus cycle at a
// time, so a lumisection can close part-way through the block; if any of the
// three LS_SEQ values differ the read is repeated, so every value belongs to
// the same lumisection.
func (t IPbusTrigger) Snapshot(ctx context.Context) (Snapshot, error) {
	const first = ipbus.RegCtrl
	n := int(ipbus.RegLiveLSNumber - first + 1)
	at := func(v []uint32, reg uint32) uint32 { return v[reg-first] }
	for attempt := 0; attempt < 3; attempt++ {
		before, err := t.Client.Read(ctx, ipbus.RegLSSeq, 1)
		if err != nil {
			return Snapshot{}, fmt.Errorf("snapshot: %w", err)
		}
		v, err := t.Client.Read(ctx, first, n)
		if err != nil {
			return Snapshot{}, fmt.Errorf("snapshot: %w", err)
		}
		after, err := t.Client.Read(ctx, ipbus.RegLSSeq, 1)
		if err != nil {
			return Snapshot{}, fmt.Errorf("snapshot: %w", err)
		}
		if before[0] != at(v, ipbus.RegLSSeq) || after[0] != at(v, ipbus.RegLSSeq) {
			continue
		}
		return Snapshot{
			Enabled:         at(v, ipbus.RegCtrl)&1 == 1,
			ThresholdNext:   at(v, ipbus.RegThresholdNext),
			ThresholdActive: at(v, ipbus.RegThresholdActive),
			Seq:             at(v, ipbus.RegLSSeq),
			ClosedLS:        at(v, ipbus.RegLSNumber),
			LiveLS:          at(v, ipbus.RegLiveLSNumber),
			Events:          at(v, ipbus.RegLSEvents),
			Accepts:         at(v, ipbus.RegLSAccepts),
			Applied:         at(v, ipbus.RegLSThreshold),
		}, nil
	}
	return Snapshot{}, fmt.Errorf("snapshot: lumisections closing faster than the registers can be read")
}

// SetThreshold writes THRESHOLD_NEXT; it takes effect at the next lumisection.
func (t IPbusTrigger) SetThreshold(ctx context.Context, v uint32) error {
	if err := t.Client.Write(ctx, ipbus.RegThresholdNext, v); err != nil {
		return fmt.Errorf("set threshold: %w", err)
	}
	return nil
}

// SetEnabled writes CTRL.
func (t IPbusTrigger) SetEnabled(ctx context.Context, on bool) error {
	var v uint32
	if on {
		v = 1
	}
	if err := t.Client.Write(ctx, ipbus.RegCtrl, v); err != nil {
		return fmt.Errorf("set enabled: %w", err)
	}
	return nil
}

// Reconnect resynchronises IPbus packet IDs, as after a target restart.
func (t IPbusTrigger) Reconnect(ctx context.Context) error {
	if err := t.Client.Resync(ctx); err != nil {
		return fmt.Errorf("reconnect: %w", err)
	}
	return nil
}
