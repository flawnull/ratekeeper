package runcontrol

import (
	"context"
	"errors"
	"fmt"
	"log/slog"
	"sync"
	"time"

	"github.com/flawnull/ratekeeper/supervisor/internal/conditions"
	"github.com/flawnull/ratekeeper/supervisor/internal/control"
	"github.com/flawnull/ratekeeper/supervisor/internal/lhc"
)

// Config is everything the supervisor needs to run.
type Config struct {
	Run              uint32
	ModelSpecHash    string // content hash of the quantized model the trigger runs
	ConfigHash       string // content hash of this configuration, for the run record
	Controller       control.Config
	InitialThreshold uint32        // threshold at configure, in score units
	SafeThreshold    uint32        // the fallback menu's threshold
	WindowLS         int           // closed lumisections per controller update
	Poll             time.Duration // how often to read the trigger
	StaleAfter       time.Duration // no new lumisection for this long: counters are stale
	ResumeAfterLS    int           // healthy lumisections before leaving the safe menu
	MaxFailures      int           // consecutive IPbus failures before declaring the trigger lost
	ReconnectEvery   time.Duration // retry period while the trigger is lost
}

// Validate checks the configuration.
func (c Config) Validate() error {
	if err := c.Controller.Validate(); err != nil {
		return fmt.Errorf("controller: %w", err)
	}
	switch {
	case c.WindowLS < 1:
		return errors.New("window must be at least one lumisection")
	case c.Poll <= 0 || c.StaleAfter <= c.Poll || c.ReconnectEvery <= 0:
		return errors.New("poll, stale and reconnect periods must be positive, stale longer than poll")
	case c.MaxFailures < 1 || c.ResumeAfterLS < 1:
		return errors.New("max failures and resume count must be at least 1")
	}
	if _, ok := c.Controller.Clamp(c.InitialThreshold); !ok {
		return fmt.Errorf("initial threshold %d outside the controller's bounds", c.InitialThreshold)
	}
	if _, ok := c.Controller.Clamp(c.SafeThreshold); !ok {
		return fmt.Errorf("safe threshold %d outside the controller's bounds", c.SafeThreshold)
	}
	return nil
}

// resetMenu is what a trigger runs after its reset: disabled, at its
// maximum threshold (rtl/src/trigger_top.sv).
func resetMenu(model string) conditions.Menu {
	return conditions.Menu{ModelSpecHash: model, Threshold: 1<<24 - 1, Enabled: false, Safe: true}
}

// pending is a menu written to the trigger whose IOV waits for the trigger
// to report, in a closed lumisection's LS_THRESHOLD, that it took effect.
type pending struct {
	key       string
	menu      conditions.Menu
	reason    string
	prevError float64
	afterLS   uint32 // it cannot take effect before the lumisection after this one
}

// Status is the supervisor's state for operators.
type Status struct {
	Run           uint32  `json:"run"`
	State         State   `json:"state"`
	Threshold     uint32  `json:"threshold"`
	LastClosedLS  uint32  `json:"last_closed_ls"`
	LastRateHz    float64 `json:"last_rate_hz"`
	Alarms        int     `json:"alarms"`
	PendingChange bool    `json:"pending_change"`
}

// Supervisor runs one run.
type Supervisor struct {
	cfg   Config
	trig  Trigger
	store conditions.Store
	log   *slog.Logger

	mu      sync.Mutex
	fsm     *FSM
	ctrl    control.State
	current conditions.Menu // the menu last written to the trigger
	pending *pending
	// superseded is a change replaced before it was seen in force; it may
	// still take effect for a lumisection if a boundary raced the write.
	superseded *pending
	inSafe     bool // the safe menu is in force, or about to be
	lastSeq    uint32
	lastFresh  time.Time
	recorded   uint32 // highest closed lumisection recorded
	lsBehind   bool   // the trigger reports lumisections below recorded (alarm raised)
	window     struct {
		events, accepts uint64
		ls              int
	}
	failures int
	healthy  int
	lastTry  time.Time
	lastRate float64
	alarms   int
	now      func() time.Time
}

// New builds a supervisor; Run starts it.
func New(cfg Config, trig Trigger, store conditions.Store, log *slog.Logger) (*Supervisor, error) {
	if err := cfg.Validate(); err != nil {
		return nil, err
	}
	return &Supervisor{
		cfg: cfg, trig: trig, store: store,
		log: log.With("run", cfg.Run),
		fsm: NewFSM(), now: time.Now,
	}, nil
}

// Status reports the supervisor's state.
func (s *Supervisor) Status() Status {
	s.mu.Lock()
	defer s.mu.Unlock()
	return Status{
		Run: s.cfg.Run, State: s.fsm.State(), Threshold: s.current.Threshold,
		LastClosedLS: s.recorded, LastRateHz: s.lastRate, Alarms: s.alarms, PendingChange: s.pending != nil,
	}
}

// Run configures and starts the run, then supervises it until ctx ends.
func (s *Supervisor) Run(ctx context.Context) error {
	if err := s.configure(ctx); err != nil {
		return err
	}
	tick := time.NewTicker(s.cfg.Poll)
	defer tick.Stop()
	for {
		select {
		case <-ctx.Done():
			s.mu.Lock()
			defer s.mu.Unlock()
			_, _ = s.fsm.Fire(Stop)
			s.log.Info("run stopped", "state", s.fsm.State())
			return nil
		case <-tick.C:
			s.Step(ctx)
		}
	}
}

// configure starts a new run, or picks up a run already in the conditions
// database after a supervisor restart (e2e scenario 8) without writing a
// duplicate IOV.
func (s *Supervisor) configure(ctx context.Context) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.trig.Identify(ctx); err != nil {
		return fmt.Errorf("configure: %w", err)
	}
	snap, err := s.trig.Snapshot(ctx)
	if err != nil {
		return fmt.Errorf("configure: %w", err)
	}
	s.lastSeq, s.lastFresh = snap.Seq, s.now()
	if _, err := s.fsm.Fire(Configure); err != nil {
		return err
	}

	_, err = s.store.Run(ctx, s.cfg.Run)
	switch {
	case errors.Is(err, conditions.ErrNotFound):
		if err := s.store.StartRun(ctx, conditions.Run{Number: s.cfg.Run, StartedAt: conditions.Now(), ConfigHash: s.cfg.ConfigHash}); err != nil {
			return fmt.Errorf("start run: %w", err)
		}
		s.ctrl = control.State{Threshold: s.cfg.InitialThreshold}
		menu := conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: s.cfg.InitialThreshold, Enabled: true}
		if err := s.apply(ctx, menu, "configure", snap, 0); err != nil {
			return err
		}
		s.log.Info("run configured", "threshold", menu.Threshold, "ls", snap.LiveLS)
	case err != nil:
		return fmt.Errorf("read run: %w", err)
	default:
		if err := s.resume(ctx, snap); err != nil {
			return err
		}
	}
	if _, err := s.fsm.Fire(Start); err != nil {
		return err
	}
	if s.inSafe {
		if _, err := s.fsm.Fire(Fault); err != nil {
			return err
		}
		s.healthy = 0
		s.log.Info("run resumed on the safe menu")
	}
	return nil
}

// resume continues a run the conditions database already has (e2e scenario
// 8). The trigger is the truth for what it applied:
//
//   - it runs the recorded menu: nothing to record; a change still waiting in
//     THRESHOLD_NEXT (written just before the old supervisor stopped) is
//     cancelled;
//   - it was reset meanwhile: the reset is recorded and the recorded menu
//     applied again, as after a lost trigger;
//   - it applied a change the database never recorded: that menu is recorded
//     ("adopt") from the first lumisection after the last one recorded, and
//     control continues from it.
func (s *Supervisor) resume(ctx context.Context, snap Snapshot) error {
	last, err := s.store.LastIOV(ctx, s.cfg.Run)
	if err != nil {
		return fmt.Errorf("resume: %w", err)
	}
	menu, err := s.store.Menu(ctx, last.MenuKey)
	if err != nil {
		return fmt.Errorf("resume: %w", err)
	}
	if lumis, err := s.store.Lumis(ctx, s.cfg.Run); err == nil && len(lumis) > 0 {
		s.recorded = lumis[len(lumis)-1].LS
	}
	s.ctrl = control.State{Threshold: menu.Threshold, PreviousErrorPercent: last.PreviousErrorPercent}
	switch {
	case menu.Safe && menu.Enabled:
		// The run was on the safe menu: stay there until the counters have
		// been healthy for ResumeAfterLS lumisections, as without a restart.
		s.inSafe = true
	case menu.Safe:
		s.ctrl.Threshold = s.cfg.InitialThreshold // the reset menu
	}
	s.current = menu

	switch {
	case snap.Enabled == menu.Enabled && snap.ThresholdActive == menu.Threshold:
		if snap.ThresholdNext != menu.Threshold {
			if err := s.trig.SetThreshold(ctx, menu.Threshold); err != nil {
				return fmt.Errorf("resume: %w", err)
			}
			s.log.Warn("run resumed; cancelled an unrecorded threshold change", "next", snap.ThresholdNext)
		}
		s.log.Info("run resumed; the trigger runs the recorded menu", "menu", last.MenuKey, "since_ls", last.SinceLS)
		return nil
	case !snap.Enabled && menu.Enabled:
		reset := resetMenu(s.cfg.ModelSpecHash)
		key, err := s.store.PutMenu(ctx, reset)
		if err != nil {
			return fmt.Errorf("resume: %w", err)
		}
		if err := s.appendIOV(ctx, key, "trigger_reset", 0, s.recorded+1); err != nil {
			return err
		}
		s.current = reset
		s.log.Warn("run resumed; the trigger was reset meanwhile, reapplying the recorded menu", "menu", last.MenuKey)
		return s.apply(ctx, menu, "recover", snap, last.PreviousErrorPercent)
	default:
		adopted := conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: snap.ThresholdActive, Enabled: snap.Enabled}
		key, err := s.store.PutMenu(ctx, adopted)
		if err != nil {
			return fmt.Errorf("resume: %w", err)
		}
		if err := s.appendIOV(ctx, key, "adopt", last.PreviousErrorPercent, s.recorded+1); err != nil {
			return err
		}
		s.current = adopted
		s.ctrl.Threshold = adopted.Threshold
		if snap.ThresholdNext != snap.ThresholdActive {
			if err := s.trig.SetThreshold(ctx, snap.ThresholdActive); err != nil {
				return fmt.Errorf("resume: %w", err)
			}
		}
		s.log.Warn("run resumed; recorded a menu the trigger applied while unsupervised", "threshold", adopted.Threshold)
		return nil
	}
}

// apply writes a menu to the trigger. Its IOV is recorded once the trigger
// reports the new threshold in force, or at once if the threshold does not
// change (then the lumisection it starts from makes no difference).
func (s *Supervisor) apply(ctx context.Context, menu conditions.Menu, reason string, snap Snapshot, prevError float64) error {
	key, err := s.store.PutMenu(ctx, menu)
	if err != nil {
		return fmt.Errorf("store menu: %w", err)
	}
	if err := s.trig.SetThreshold(ctx, menu.Threshold); err != nil {
		return fmt.Errorf("apply menu: %w", err)
	}
	if err := s.trig.SetEnabled(ctx, menu.Enabled); err != nil {
		return fmt.Errorf("apply menu: %w", err)
	}
	s.current = menu
	// Record at once only when nothing else can take effect at the next
	// boundary: no change waiting, and THRESHOLD_NEXT equal to the active
	// threshold in the snapshot. Otherwise a boundary between that snapshot
	// and this write could apply the other value (docs/adr/0013).
	if menu.Threshold == snap.ThresholdActive && snap.ThresholdNext == snap.ThresholdActive && s.pending == nil {
		return s.appendIOV(ctx, key, reason, prevError, snap.LiveLS+1)
	}
	if s.pending != nil && s.pending.menu.Threshold != menu.Threshold {
		s.superseded = s.pending
	}
	s.pending = &pending{key: key, menu: menu, reason: reason, prevError: prevError, afterLS: snap.LiveLS}
	return nil
}

func (s *Supervisor) appendIOV(ctx context.Context, key, reason string, prevError float64, since uint32) error {
	err := s.store.AppendIOV(ctx, conditions.IOV{
		Run: s.cfg.Run, SinceLS: since, MenuKey: key, Reason: reason,
		PreviousErrorPercent: prevError, RecordedAt: conditions.Now(),
	})
	if err != nil {
		return fmt.Errorf("record IOV: %w", err)
	}
	s.log.Info("IOV", "since_ls", since, "menu", key, "reason", reason)
	return nil
}

func (s *Supervisor) alarm(ctx context.Context, ls uint32, kind, detail string) {
	s.alarms++
	s.log.Warn("alarm", "kind", kind, "ls", ls, "detail", detail)
	if err := s.store.RaiseAlarm(ctx, conditions.Alarm{Run: s.cfg.Run, LS: ls, Kind: kind, Detail: detail, RecordedAt: conditions.Now()}); err != nil {
		s.log.Error("cannot record alarm", "err", err)
	}
}

// Step reads the trigger once and acts on what changed.
func (s *Supervisor) Step(ctx context.Context) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.fsm.State() == Error {
		s.tryRecover(ctx)
		return
	}
	snap, err := s.trig.Snapshot(ctx)
	if err != nil {
		s.failures++
		s.log.Warn("cannot read the trigger", "err", err, "failures", s.failures)
		if s.failures >= s.cfg.MaxFailures {
			s.alarm(ctx, s.recorded, "ipbus_lost", err.Error())
			_, _ = s.fsm.Fire(Lost)
		}
		return
	}
	s.failures = 0
	if snap.Seq < s.lastSeq || (!snap.Enabled && s.current.Enabled) {
		// The trigger was reset behind our back (e.g. a restart faster than
		// MaxFailures polls).
		s.alarm(ctx, s.recorded, "trigger_reset", fmt.Sprintf("LS_SEQ %d after %d, enabled %v", snap.Seq, s.lastSeq, snap.Enabled))
		_, _ = s.fsm.Fire(Lost)
		s.tryRecover(ctx)
		return
	}
	if snap.Seq == s.lastSeq {
		if s.fsm.State() == Running && s.now().Sub(s.lastFresh) > s.cfg.StaleAfter {
			s.enterSafe(ctx, snap)
		}
		return
	}
	if snap.ClosedLS != 0 && snap.ClosedLS < s.recorded {
		// The lumisection numbers went backwards within the run, e.g. the
		// board was restarted on a replay from its start. These lumisections
		// cannot be recorded in this run, so the counters are as good as
		// stale: alarm once, and fall back to the safe menu if it lasts.
		s.lastSeq = snap.Seq
		if !s.lsBehind {
			s.lsBehind = true
			s.alarm(ctx, snap.ClosedLS, "ls_out_of_order",
				fmt.Sprintf("closed LS %d after recorded LS %d; not recorded until the numbers pass it", snap.ClosedLS, s.recorded))
		}
		if s.fsm.State() == Running && s.now().Sub(s.lastFresh) > s.cfg.StaleAfter {
			s.enterSafe(ctx, snap)
		}
		return
	}
	s.lsBehind = false
	if missed := snap.Seq - s.lastSeq - 1; missed > 0 {
		s.alarm(ctx, snap.ClosedLS, "missed_lumisections", fmt.Sprintf("%d lumisections closed between two polls", missed))
	}
	s.lastSeq, s.lastFresh = snap.Seq, s.now()
	s.closeLS(ctx, snap)
}

// closeLS records a closed lumisection and runs everything that follows from it.
func (s *Supervisor) closeLS(ctx context.Context, snap Snapshot) {
	ls := snap.ClosedLS
	if ls == 0 || ls <= s.recorded {
		return // before the first lumisection, or already recorded before a restart
	}
	if err := s.store.RecordLumi(ctx, conditions.Lumi{
		Run: s.cfg.Run, LS: ls, Events: snap.Events, Accepts: snap.Accepts,
		AppliedThreshold: snap.Applied, RecordedAt: conditions.Now(),
	}); err != nil && !errors.Is(err, conditions.ErrDuplicate) {
		s.log.Error("cannot record lumisection", "ls", ls, "err", err)
	}
	s.recorded = ls
	if snap.Events > 0 {
		s.lastRate = float64(snap.Accepts) / float64(snap.Events) * lhc.BunchClockHz
	}

	// A replaced change that still took effect, because a boundary came
	// between reading the trigger and overwriting THRESHOLD_NEXT, gets its
	// own IOV so the record matches what ran.
	if p := s.superseded; p != nil && ls > p.afterLS && snap.Applied == p.menu.Threshold &&
		(s.pending == nil || snap.Applied != s.pending.menu.Threshold) {
		if err := s.appendIOV(ctx, p.key, p.reason, p.prevError, ls); err != nil {
			s.alarm(ctx, ls, "conditions_write", err.Error())
		}
		s.superseded = nil
	}
	// A written menu takes effect when the trigger says so.
	if p := s.pending; p != nil && ls > p.afterLS && snap.Applied == p.menu.Threshold {
		if err := s.appendIOV(ctx, p.key, p.reason, p.prevError, ls); err != nil {
			s.alarm(ctx, ls, "conditions_write", err.Error())
		}
		s.pending, s.superseded = nil, nil
		// The control window starts with the new threshold, so that no
		// update mixes lumisections run at two thresholds.
		s.window.events, s.window.accepts, s.window.ls = 0, 0, 0
	}
	s.verify(ctx, snap)

	switch s.fsm.State() {
	case Safe:
		s.healthy++
		if s.healthy >= s.cfg.ResumeAfterLS {
			s.leaveSafe(ctx, snap)
		}
	case Running:
		s.accumulate(ctx, snap)
	case Halted, Configured, Error:
	}
}

// verify compares the threshold the trigger applied with the conditions
// database's IOV for that lumisection: offline reconstruction must give
// what was applied.
func (s *Supervisor) verify(ctx context.Context, snap Snapshot) {
	iov, err := s.store.IOVAt(ctx, s.cfg.Run, snap.ClosedLS)
	if errors.Is(err, conditions.ErrNotFound) {
		return
	}
	if err != nil {
		s.log.Error("cannot read IOV", "ls", snap.ClosedLS, "err", err)
		return
	}
	menu, err := s.store.Menu(ctx, iov.MenuKey)
	if err != nil {
		s.log.Error("cannot read menu", "key", iov.MenuKey, "err", err)
		return
	}
	if menu.Threshold != snap.Applied {
		s.alarm(ctx, snap.ClosedLS, "menu_mismatch",
			fmt.Sprintf("trigger applied %d, conditions say %d (IOV since %d)", snap.Applied, menu.Threshold, iov.SinceLS))
	}
}

func (s *Supervisor) accumulate(ctx context.Context, snap Snapshot) {
	s.window.events += uint64(snap.Events)
	s.window.accepts += uint64(snap.Accepts)
	s.window.ls++
	if s.pending != nil {
		return
	}
	// A full window, or a rate so far off that waiting would tell us nothing.
	early := control.OutOfBand(s.window.events, s.window.accepts)
	if s.window.ls < s.cfg.WindowLS && !early {
		return
	}
	windowLS := s.window.ls
	events, accepts := s.window.events, s.window.accepts
	s.window.events, s.window.accepts, s.window.ls = 0, 0, 0
	if events == 0 {
		return
	}
	acceptance := 100 * float64(accepts) / float64(events)
	step, err := control.Update(s.cfg.Controller, s.ctrl, acceptance)
	if err != nil {
		s.alarm(ctx, snap.ClosedLS, "controller", err.Error())
		return
	}
	s.log.Info("controller", "ls", snap.ClosedLS, "acceptance_percent", acceptance,
		"rate_hz", acceptance/100*lhc.BunchClockHz, "threshold", step.State.Threshold, "limited", step.Limited,
		"window_ls", windowLS, "out_of_band", early)
	prev := s.ctrl
	s.ctrl = step.State
	if step.State.Threshold == prev.Threshold {
		return
	}
	menu := conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: step.State.Threshold, Enabled: true}
	if err := s.apply(ctx, menu, "controller", snap, step.State.PreviousErrorPercent); err != nil {
		s.alarm(ctx, snap.ClosedLS, "apply", err.Error())
	}
}

// enterSafe applies the fallback menu when the counters stop (e2e scenario
// 5). The menu takes effect at the trigger's next lumisection boundary.
//
// The safe threshold is the configured one or the controller's, whichever is
// higher: early in a fill the controller can need more than the configured
// value, and falling back must never let more events through.
func (s *Supervisor) enterSafe(ctx context.Context, snap Snapshot) {
	s.alarm(ctx, snap.LiveLS, "stale_counters", fmt.Sprintf("no lumisection closed for %v", s.now().Sub(s.lastFresh).Round(time.Millisecond)))
	if _, err := s.fsm.Fire(Fault); err != nil {
		return
	}
	s.healthy = 0
	s.inSafe = true
	s.window.events, s.window.accepts, s.window.ls = 0, 0, 0
	s.ctrl = control.State{Threshold: max(s.cfg.SafeThreshold, s.ctrl.Threshold)}
	safe := conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: s.ctrl.Threshold, Enabled: true, Safe: true}
	if err := s.apply(ctx, safe, "safe", snap, 0); err != nil {
		s.alarm(ctx, snap.LiveLS, "apply", err.Error())
	}
}

// leaveSafe resumes control from the safe threshold in force.
func (s *Supervisor) leaveSafe(ctx context.Context, snap Snapshot) {
	if _, err := s.fsm.Fire(Resume); err != nil {
		return
	}
	s.healthy = 0
	s.inSafe = false
	s.log.Info("counters healthy again; controller resumed", "ls", snap.ClosedLS)
	menu := conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: s.ctrl.Threshold, Enabled: true}
	if err := s.apply(ctx, menu, "resume", snap, 0); err != nil {
		s.alarm(ctx, snap.ClosedLS, "apply", err.Error())
	}
}

// tryRecover reconnects to a lost trigger and reconfigures it from the
// conditions database (e2e scenario 6). A trigger that comes back has been
// reset: disabled, at its maximum threshold. That menu is recorded from the
// lumisection after the last one recorded, so the IOVs show the gap, and the
// last good menu is applied again.
func (s *Supervisor) tryRecover(ctx context.Context) {
	if s.now().Sub(s.lastTry) < s.cfg.ReconnectEvery {
		return
	}
	s.lastTry = s.now()
	if err := s.trig.Reconnect(ctx); err != nil {
		return
	}
	if err := s.trig.Identify(ctx); err != nil {
		return
	}
	snap, err := s.trig.Snapshot(ctx)
	if err != nil {
		return
	}
	good := s.current
	switch {
	case s.inSafe:
		good = conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: s.ctrl.Threshold, Enabled: true, Safe: true}
	case s.current.Safe: // the reset menu, after losing the trigger twice
		good = conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: s.ctrl.Threshold, Enabled: true}
	}
	reset := resetMenu(s.cfg.ModelSpecHash)
	if key, err := s.store.PutMenu(ctx, reset); err == nil {
		if err := s.appendIOV(ctx, key, "trigger_reset", 0, s.recorded+1); err != nil {
			s.alarm(ctx, s.recorded, "conditions_write", err.Error())
		}
	}
	s.current = reset
	s.pending, s.superseded = nil, nil
	s.lastSeq, s.lastFresh, s.failures = snap.Seq, s.now(), 0
	if snap.ClosedLS > s.recorded {
		s.recorded = snap.ClosedLS // lumisections run while we were away are lost
	}
	if err := s.apply(ctx, good, "recover", snap, s.ctrl.PreviousErrorPercent); err != nil {
		s.alarm(ctx, snap.LiveLS, "apply", err.Error())
		return
	}
	s.window.events, s.window.accepts, s.window.ls = 0, 0, 0
	if _, err := s.fsm.Fire(Recovered); err == nil {
		s.log.Info("trigger recovered and reconfigured", "threshold", good.Threshold, "ls", snap.LiveLS)
	}
	if s.inSafe {
		// Lost while on the safe menu: back on it, and the usual healthy
		// period before control resumes.
		if _, err := s.fsm.Fire(Fault); err == nil {
			s.healthy = 0
		}
	}
}

// ErrOverride reports an operator threshold outside the controller's bounds.
var ErrOverride = errors.New("override rejected")

// Override applies an operator's threshold if it is within bounds (e2e
// scenario 7). Every request is recorded, accepted or not.
func (s *Supervisor) Override(ctx context.Context, threshold uint32) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	rec := conditions.Override{Run: s.cfg.Run, LS: s.recorded, Requested: threshold, RecordedAt: conditions.Now()}
	_, ok := s.cfg.Controller.Clamp(threshold)
	switch {
	case !ok:
		rec.Reason = fmt.Sprintf("outside [%d, %d]", s.cfg.Controller.Min, s.cfg.Controller.Max)
	case s.fsm.State() != Running:
		rec.Reason = fmt.Sprintf("run control is %s", s.fsm.State())
	default:
		rec.Accepted, rec.Reason = true, "within bounds"
	}
	if err := s.store.RecordOverride(ctx, rec); err != nil {
		return fmt.Errorf("record override: %w", err)
	}
	if !rec.Accepted {
		s.log.Warn("override rejected", "requested", threshold, "reason", rec.Reason)
		return fmt.Errorf("%w: %d: %s", ErrOverride, threshold, rec.Reason)
	}
	snap, err := s.trig.Snapshot(ctx)
	if err != nil {
		return fmt.Errorf("override: %w", err)
	}
	s.ctrl = control.State{Threshold: threshold}
	s.window.events, s.window.accepts, s.window.ls = 0, 0, 0
	menu := conditions.Menu{ModelSpecHash: s.cfg.ModelSpecHash, Threshold: threshold, Enabled: true}
	return s.apply(ctx, menu, "override", snap, 0)
}
