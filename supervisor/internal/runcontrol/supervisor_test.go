package runcontrol

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"math"
	"sync"
	"testing"
	"time"

	"github.com/flawnull/ratekeeper/supervisor/internal/conditions"
	"github.com/flawnull/ratekeeper/supervisor/internal/control"
)

// fakeTrigger follows trigger_top's register semantics: THRESHOLD_NEXT takes
// effect at the next lumisection boundary, counters latch at the boundary,
// and reset leaves it disabled at the maximum threshold. Its acceptance is
// exp(-(threshold - t0) / scale): the threshold that gives 0.25% is
// t0 + scale ln(400), and moving t0 mimics a pileup drift.
type fakeTrigger struct {
	mu        sync.Mutex
	enabled   bool
	next      uint32
	active    uint32
	seq       uint32
	closed    uint32
	live      uint32
	events    uint32
	accepts   uint32
	applied   uint32
	t0, scale float64
	failReads int // the next reads fail
	resetNow  bool
	// beforeSet, if set, runs once at the start of the next SetThreshold:
	// a lumisection boundary falling between a read and a write.
	beforeSet func()
}

func newFakeTrigger() *fakeTrigger {
	f := &fakeTrigger{t0: 1000, scale: 300}
	f.reset()
	return f
}

func (f *fakeTrigger) reset() {
	f.enabled, f.next, f.active, f.seq, f.closed, f.live = false, 1<<24-1, 1<<24-1, 0, 0, 0
}

// lumisection closes the live lumisection with n events and opens number.
func (f *fakeTrigger) lumisection(number, n uint32) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.live != 0 {
		p := math.Exp(-(float64(f.active) - f.t0) / f.scale)
		if !f.enabled {
			p = 0
		}
		f.events, f.accepts = n, uint32(math.Round(float64(n)*math.Min(1, p)))
		f.applied, f.closed = f.active, f.live
	}
	f.seq++
	f.active = f.next
	f.live = number
}

func (f *fakeTrigger) Identify(context.Context) error { return f.check() }

func (f *fakeTrigger) check() error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.failReads > 0 {
		f.failReads--
		return errors.New("no reply")
	}
	if f.resetNow {
		f.reset()
		f.resetNow = false
	}
	return nil
}

func (f *fakeTrigger) Snapshot(context.Context) (Snapshot, error) {
	if err := f.check(); err != nil {
		return Snapshot{}, err
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	return Snapshot{
		Enabled: f.enabled, ThresholdNext: f.next, ThresholdActive: f.active, Seq: f.seq,
		ClosedLS: f.closed, LiveLS: f.live, Events: f.events, Accepts: f.accepts, Applied: f.applied,
	}, nil
}

func (f *fakeTrigger) SetThreshold(_ context.Context, t uint32) error {
	f.mu.Lock()
	hook := f.beforeSet
	f.beforeSet = nil
	f.mu.Unlock()
	if hook != nil {
		hook()
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	f.next = t
	return nil
}

func (f *fakeTrigger) SetEnabled(_ context.Context, on bool) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.enabled = on
	return nil
}

func (f *fakeTrigger) Reconnect(context.Context) error { return f.check() }

type harness struct {
	t     *testing.T
	trig  *fakeTrigger
	store *conditions.Memory
	sup   *Supervisor
	clock time.Time
	ls    uint32
}

func testConfig() Config {
	c := control.ADConfig
	c.MaxStep = 400
	return Config{
		Run: 1, ModelSpecHash: "sha256:model", ConfigHash: "sha256:cfg",
		Controller: c, InitialThreshold: 2500, SafeThreshold: 3000,
		WindowLS: 4, Poll: 10 * time.Millisecond, StaleAfter: time.Second,
		ResumeAfterLS: 3, MaxFailures: 3, ReconnectEvery: 100 * time.Millisecond,
	}
}

func newHarness(t *testing.T, store *conditions.Memory, trig *fakeTrigger) *harness {
	t.Helper()
	h := &harness{t: t, trig: trig, store: store, clock: time.Unix(1700000000, 0), ls: 100}
	sup, err := New(testConfig(), trig, store, slog.New(slog.NewTextHandler(io.Discard, nil)))
	if err != nil {
		t.Fatal(err)
	}
	sup.now = func() time.Time { return h.clock }
	h.sup = sup
	return h
}

// advance runs n lumisections of `events` events, polling after each.
func (h *harness) advance(n int, events uint32) {
	for range n {
		h.ls += 1 + h.ls%2 // gaps in the numbering, as in the open data
		h.trig.lumisection(h.ls, events)
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
	}
}

func (h *harness) iovs() []conditions.IOV {
	iovs, _ := h.store.IOVs(context.Background(), 1)
	return iovs
}

func (h *harness) lumis() []conditions.Lumi {
	lumis, _ := h.store.Lumis(context.Background(), 1)
	return lumis
}

func (h *harness) alarms(kind string) int {
	alarms, _ := h.store.Alarms(context.Background(), 1)
	n := 0
	for _, a := range alarms {
		if a.Kind == kind {
			n++
		}
	}
	return n
}

func (h *harness) configure() {
	h.t.Helper()
	h.trig.lumisection(h.ls, 0) // the run's first boundary
	if err := h.sup.configure(context.Background()); err != nil {
		h.t.Fatal(err)
	}
}

func TestFSMTransitions(t *testing.T) {
	f := NewFSM()
	for _, e := range []Event{Configure, Start, Fault, Resume, Lost, Recovered, Stop} {
		if _, err := f.Fire(e); err != nil {
			t.Fatalf("%s: %v", e, err)
		}
	}
	if f.State() != Configured {
		t.Fatalf("state %s", f.State())
	}
	if _, err := f.Fire(Resume); !errors.Is(err, ErrTransition) {
		t.Fatalf("resume from configured: %v", err)
	}
}

func TestTheFirstIOVStartsWhereTheTriggerAppliedIt(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	if len(h.iovs()) != 0 || !h.sup.Status().PendingChange {
		t.Fatalf("IOV recorded before the trigger applied it: %+v", h.iovs())
	}
	first := h.ls
	h.advance(2, 600)
	iovs := h.iovs()
	if len(iovs) != 1 || iovs[0].Reason != "configure" || iovs[0].SinceLS <= first {
		t.Fatalf("IOVs %+v (configured during %d)", iovs, first)
	}
	lumis, _ := h.store.Lumis(context.Background(), 1)
	at, _ := h.store.IOVAt(context.Background(), 1, iovs[0].SinceLS)
	menu, _ := h.store.Menu(context.Background(), at.MenuKey)
	if lumis[len(lumis)-1].AppliedThreshold != menu.Threshold {
		t.Fatalf("applied %d, conditions %d", lumis[len(lumis)-1].AppliedThreshold, menu.Threshold)
	}
}

func TestTheControllerFollowsADriftAndTheRecordMatchesTheTrigger(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	for i := range 120 {
		h.trig.mu.Lock()
		h.trig.t0 = 1000 - 3*float64(i) // the right threshold falls through the run
		h.trig.mu.Unlock()
		h.advance(1, 20000)
	}
	want := 1000 - 3*119 + 300*math.Log(400)
	got := float64(h.sup.Status().Threshold)
	if math.Abs(got-want) > 120 {
		t.Fatalf("threshold %v, the drifted target is %v", got, want)
	}
	if n := h.alarms("menu_mismatch"); n != 0 {
		t.Fatalf("%d menu mismatches", n)
	}
	// Every IOV starts where the trigger reports its threshold, and IOVs only
	// mark real changes.
	iovs := h.iovs()
	if len(iovs) < 5 {
		t.Fatalf("only %d IOVs", len(iovs))
	}
	lumis, _ := h.store.Lumis(context.Background(), 1)
	for _, l := range lumis {
		iov, err := h.store.IOVAt(context.Background(), 1, l.LS)
		if err != nil {
			continue
		}
		menu, _ := h.store.Menu(context.Background(), iov.MenuKey)
		if menu.Threshold != l.AppliedThreshold {
			t.Fatalf("ls %d: applied %d, reconstructed %d", l.LS, l.AppliedThreshold, menu.Threshold)
		}
	}
}

func TestStaleCountersApplyTheSafeMenuThenResume(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	h.advance(10, 20000)
	for range 15 { // no lumisection closes for 1.5 s
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
	}
	if h.sup.Status().State != Safe || h.alarms("stale_counters") != 1 {
		t.Fatalf("state %s, alarms %d", h.sup.Status().State, h.alarms("stale_counters"))
	}
	if h.trig.next != testConfig().SafeThreshold {
		t.Fatalf("safe threshold not written: %d", h.trig.next)
	}
	h.advance(5, 20000)
	if h.sup.Status().State != Running {
		t.Fatalf("state %s after the counters came back", h.sup.Status().State)
	}
	reasons := map[string]bool{}
	for _, iov := range h.iovs() {
		reasons[iov.Reason] = true
	}
	if !reasons["safe"] {
		t.Fatalf("no safe IOV: %+v", h.iovs())
	}
}

func TestALostTriggerIsReconfiguredAndTheGapIsRecorded(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	h.advance(12, 20000)
	before := h.sup.Status()
	h.trig.mu.Lock()
	h.trig.failReads = 3
	h.trig.resetNow = true
	h.trig.mu.Unlock()
	for range 3 {
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
	}
	if h.sup.Status().State != Error || h.alarms("ipbus_lost") != 1 {
		t.Fatalf("state %s", h.sup.Status().State)
	}
	h.ls += 50 // the board comes back later in the run
	h.trig.lumisection(h.ls, 0)
	h.clock = h.clock.Add(time.Second)
	h.sup.Step(context.Background())
	if h.sup.Status().State != Running || !h.trig.enabled || h.trig.next != before.Threshold {
		t.Fatalf("not reconfigured: %+v, trigger next %d enabled %v", h.sup.Status(), h.trig.next, h.trig.enabled)
	}
	h.advance(3, 20000)
	var reasons []string
	for _, iov := range h.iovs() {
		reasons = append(reasons, iov.Reason)
	}
	n := len(reasons)
	if n < 2 || reasons[n-2] != "trigger_reset" || reasons[n-1] != "recover" {
		t.Fatalf("IOV reasons %v", reasons)
	}
	if h.alarms("menu_mismatch") != 0 {
		t.Fatal("menu mismatch after recovery")
	}
}

func TestARestartedSupervisorDoesNotDuplicateIOVs(t *testing.T) {
	store, trig := conditions.NewMemory(), newFakeTrigger()
	h := newHarness(t, store, trig)
	h.configure()
	h.advance(20, 20000)
	before := h.iovs()

	h2 := newHarness(t, store, trig)
	h2.ls = h.ls
	if err := h2.sup.configure(context.Background()); err != nil {
		t.Fatal(err)
	}
	after := h2.iovs()
	switch {
	case len(after) == len(before):
	case len(after) == len(before)+1 && after[len(after)-1].Reason == "adopt":
		// A change was in force on the trigger but not yet recorded.
	default:
		t.Fatalf("restart wrote IOVs: %d -> %d, last %+v", len(before), len(after), after[len(after)-1])
	}
	h2.advance(12, 20000)
	if h2.alarms("menu_mismatch") != 0 {
		t.Fatal("menu mismatch after restart")
	}
}

func TestARestartCancelsAnUnrecordedChangeStillWaiting(t *testing.T) {
	store, trig := conditions.NewMemory(), newFakeTrigger()
	h := newHarness(t, store, trig)
	h.configure()
	h.advance(6, 20000)
	for h.sup.Status().PendingChange { // let the supervisor's own change be recorded first
		h.advance(1, 20000)
	}
	n := len(h.iovs())
	trig.mu.Lock()
	trig.next = trig.active + 77 // written, never recorded, not yet applied
	trig.mu.Unlock()

	h2 := newHarness(t, store, trig)
	if err := h2.sup.configure(context.Background()); err != nil {
		t.Fatal(err)
	}
	if len(h2.iovs()) != n || trig.next != trig.active {
		t.Fatalf("IOVs %d -> %d, next %d active %d", n, len(h2.iovs()), trig.next, trig.active)
	}
}

func TestOverridesAreBoundsCheckedAndRecorded(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	h.advance(2, 600)
	if err := h.sup.Override(context.Background(), 1<<25); !errors.Is(err, ErrOverride) {
		t.Fatalf("out of bounds: %v", err)
	}
	if err := h.sup.Override(context.Background(), 2800); err != nil {
		t.Fatal(err)
	}
	overrides, _ := h.store.Overrides(context.Background(), 1)
	if len(overrides) != 2 || overrides[0].Accepted || !overrides[1].Accepted {
		t.Fatalf("%+v", overrides)
	}
	h.advance(2, 600)
	last := h.iovs()[len(h.iovs())-1]
	if last.Reason != "override" || h.trig.active != 2800 {
		t.Fatalf("last IOV %+v, active %d", last, h.trig.active)
	}
}

func TestConfigValidation(t *testing.T) {
	c := testConfig()
	c.WindowLS = 0
	if c.Validate() == nil {
		t.Error("window 0 accepted")
	}
	c = testConfig()
	c.SafeThreshold = 0
	if c.Validate() == nil {
		t.Error("safe threshold below the minimum accepted")
	}
}

func TestLumisectionsGoingBackwardsRaiseOneAlarmThenTheSafeMenu(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	h.advance(10, 20000)
	// The board restarts its replay at a lower lumisection number, without
	// a reset the supervisor can see in LS_SEQ. The first boundary still
	// closes the last high-numbered lumisection, which is recorded.
	h.ls = 2
	recorded := 0
	for i := range 20 { // 2 s of lumisections numbered below the recorded ones
		h.ls++
		h.trig.lumisection(h.ls, 20000)
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
		if i == 0 {
			recorded = len(h.lumis())
		}
	}
	if n := h.alarms("ls_out_of_order"); n != 1 {
		t.Fatalf("%d ls_out_of_order alarms, want 1", n)
	}
	if got := len(h.lumis()); got != recorded {
		t.Fatalf("%d lumisections recorded, want %d: the lower numbers must not be recorded", got, recorded)
	}
	if h.sup.Status().State != Safe || h.trig.next != testConfig().SafeThreshold {
		t.Fatalf("state %s, next threshold %d: want the safe menu", h.sup.Status().State, h.trig.next)
	}
}

// safeAfterStale configures a run, then stops the counters until the
// supervisor is on the safe menu.
func safeAfterStale(t *testing.T, h *harness) {
	t.Helper()
	h.configure()
	h.advance(10, 20000)
	for range 15 {
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
	}
	if h.sup.Status().State != Safe {
		t.Fatalf("state %s, want safe", h.sup.Status().State)
	}
}

func TestAnOverrideRacingABoundaryKeepsTheRecordTrue(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.configure()
	for range 60 { // until the controller has a change waiting
		h.advance(1, 20000)
		if h.sup.Status().PendingChange && h.trig.next != h.trig.active {
			break
		}
	}
	if !h.sup.Status().PendingChange || h.trig.next == h.trig.active {
		t.Fatal("no controller change waiting")
	}
	waiting, active := h.trig.next, h.trig.active
	// The override asks for the threshold in force, and a boundary falls
	// between the supervisor's read and its write: the waiting change runs
	// for one lumisection before the override's value replaces it.
	h.trig.mu.Lock()
	h.trig.beforeSet = func() { h.ls++; h.trig.lumisection(h.ls, 20000) }
	h.trig.mu.Unlock()
	if err := h.sup.Override(context.Background(), active); err != nil {
		t.Fatal(err)
	}
	h.advance(2, 20000) // both take effect; the controller has not acted again yet
	if n := h.alarms("menu_mismatch"); n != 0 {
		t.Fatalf("%d menu_mismatch alarms", n)
	}
	var thresholds []uint32
	for _, iov := range h.iovs() {
		m, err := h.store.Menu(context.Background(), iov.MenuKey)
		if err != nil {
			t.Fatal(err)
		}
		thresholds = append(thresholds, m.Threshold)
	}
	n := len(thresholds)
	if n < 2 || thresholds[n-2] != waiting || thresholds[n-1] != active {
		t.Fatalf("IOV thresholds %v, want ... %d then %d", thresholds, waiting, active)
	}
}

func TestARestartOnTheSafeMenuStaysSafe(t *testing.T) {
	store, trig := conditions.NewMemory(), newFakeTrigger()
	h := newHarness(t, store, trig)
	safeAfterStale(t, h)
	h.advance(2, 20000) // the safe menu takes effect and is recorded
	if iovs := h.iovs(); iovs[len(iovs)-1].Reason != "safe" {
		t.Fatalf("last IOV %+v, want the safe menu", iovs[len(iovs)-1])
	}

	h2 := newHarness(t, store, trig)
	h2.ls, h2.clock = h.ls, h.clock
	if err := h2.sup.configure(context.Background()); err != nil {
		t.Fatal(err)
	}
	if h2.sup.Status().State != Safe {
		t.Fatalf("state %s after restart, want safe", h2.sup.Status().State)
	}
	h2.advance(testConfig().ResumeAfterLS, 20000)
	if h2.sup.Status().State != Running || trig.next != testConfig().SafeThreshold {
		t.Fatalf("state %s, next %d: want running from the safe threshold", h2.sup.Status().State, trig.next)
	}
}

func TestATriggerLostOnTheSafeMenuComesBackOnIt(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	safeAfterStale(t, h)
	h.trig.mu.Lock()
	h.trig.failReads = 3
	h.trig.resetNow = true
	h.trig.mu.Unlock()
	for range 3 {
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
	}
	h.ls += 50
	h.trig.lumisection(h.ls, 0)
	h.clock = h.clock.Add(time.Second)
	h.sup.Step(context.Background())
	if h.sup.Status().State != Safe || h.trig.next != testConfig().SafeThreshold || !h.trig.enabled {
		t.Fatalf("state %s, next %d, enabled %v: want the safe menu", h.sup.Status().State, h.trig.next, h.trig.enabled)
	}
}

func TestTheSafeMenuNeverLowersTheThreshold(t *testing.T) {
	h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
	h.trig.t0 = 2600 // high pileup: 0.25% needs about 4400, above the safe threshold of 3000
	h.configure()
	h.advance(80, 20000)
	before := h.sup.Status().Threshold
	if before <= testConfig().SafeThreshold {
		t.Fatalf("threshold %d: the test needs one above the safe threshold", before)
	}
	for range 15 {
		h.clock = h.clock.Add(100 * time.Millisecond)
		h.sup.Step(context.Background())
	}
	if h.sup.Status().State != Safe || h.trig.next < before {
		t.Fatalf("state %s, threshold %d -> %d", h.sup.Status().State, before, h.trig.next)
	}
	h.advance(testConfig().ResumeAfterLS+2, 20000)
	if h.sup.Status().State != Running || h.trig.active < before-testConfig().Controller.MaxStep {
		t.Fatalf("state %s, active %d after resuming", h.sup.Status().State, h.trig.active)
	}
}

func TestASuddenChangeIsAnsweredBeforeTheWindowIsFull(t *testing.T) {
	for name, shift := range map[string]float64{"e^2 times the rate": 600, "e^-2 times the rate": -600} {
		t.Run(name, func(t *testing.T) {
			h := newHarness(t, conditions.NewMemory(), newFakeTrigger())
			h.sup.cfg.WindowLS = 31
			h.configure()
			h.advance(3, 20000) // the initial menu is in force and recorded
			before := h.sup.Status().Threshold
			h.trig.mu.Lock()
			h.trig.t0 += shift
			h.trig.mu.Unlock()
			h.advance(3, 20000)
			after := h.trig.next
			if after == before || (after > before) != (shift > 0) {
				t.Fatalf("threshold %d -> %d, three lumisections after the change", before, after)
			}
		})
	}
}
