package conditions

import (
	"context"
	"errors"
	"math/rand/v2"
	"os"
	"testing"
	"time"
)

// conformance runs the same checks against every Store implementation.
// Each check uses a fresh random run number, so a shared database is fine.
func conformance(t *testing.T, open func(t *testing.T) Store) {
	ctx := context.Background()
	newRun := func(t *testing.T, s Store) uint32 {
		t.Helper()
		n := rand.Uint32N(1<<30) + 1
		if err := s.StartRun(ctx, Run{Number: n, StartedAt: Now(), ConfigHash: "sha256:test"}); err != nil {
			t.Fatal(err)
		}
		return n
	}
	menu := func(t *testing.T, s Store, thr uint32) string {
		t.Helper()
		key, err := s.PutMenu(ctx, Menu{ModelSpecHash: "sha256:model", Threshold: thr, Enabled: true})
		if err != nil {
			t.Fatal(err)
		}
		return key
	}

	t.Run("runs are recorded once", func(t *testing.T) {
		s := open(t)
		n := newRun(t, s)
		if err := s.StartRun(ctx, Run{Number: n, StartedAt: Now()}); !errors.Is(err, ErrDuplicate) {
			t.Fatalf("second start: %v", err)
		}
		if r, err := s.Run(ctx, n); err != nil || r.ConfigHash != "sha256:test" {
			t.Fatalf("%+v, %v", r, err)
		}
		if _, err := s.Run(ctx, 0); !errors.Is(err, ErrNotFound) {
			t.Fatalf("missing run: %v", err)
		}
	})

	t.Run("menus are keyed by content and stored once", func(t *testing.T) {
		s := open(t)
		k1 := menu(t, s, 2600)
		k2 := menu(t, s, 2600)
		k3 := menu(t, s, 2601)
		if k1 != k2 || k1 == k3 || len(k1) != len("sha256:")+64 {
			t.Fatalf("keys %s %s %s", k1, k2, k3)
		}
		m, err := s.Menu(ctx, k3)
		if err != nil || m.Threshold != 2601 || !m.Enabled {
			t.Fatalf("%+v, %v", m, err)
		}
	})

	t.Run("IOVs are since-only and strictly ordered", func(t *testing.T) {
		s := open(t)
		run := newRun(t, s)
		a, b := menu(t, s, 100), menu(t, s, 200)
		for _, iov := range []IOV{
			{Run: run, SinceLS: 1, MenuKey: a, Reason: "configure", RecordedAt: Now()},
			{Run: run, SinceLS: 40, MenuKey: b, Reason: "controller", PreviousErrorPercent: 0.1, RecordedAt: Now()},
		} {
			if err := s.AppendIOV(ctx, iov); err != nil {
				t.Fatal(err)
			}
		}
		for _, since := range []uint32{40, 39, 0} {
			err := s.AppendIOV(ctx, IOV{Run: run, SinceLS: since, MenuKey: a, RecordedAt: Now()})
			if !errors.Is(err, ErrIOVOrder) && !errors.Is(err, ErrDuplicate) {
				t.Errorf("since %d after 40: %v", since, err)
			}
		}
		cases := map[uint32]string{1: a, 39: a, 40: b, 1000: b}
		for ls, want := range cases {
			iov, err := s.IOVAt(ctx, run, ls)
			if err != nil || iov.MenuKey != want {
				t.Errorf("ls %d: %+v, %v", ls, iov, err)
			}
		}
		if _, err := s.IOVAt(ctx, run, 0); !errors.Is(err, ErrNotFound) {
			t.Errorf("before the first IOV: %v", err)
		}
		last, err := s.LastIOV(ctx, run)
		if err != nil || last.SinceLS != 40 || last.PreviousErrorPercent != 0.1 {
			t.Errorf("last %+v, %v", last, err)
		}
		all, _ := s.IOVs(ctx, run)
		if len(all) != 2 || all[0].SinceLS != 1 {
			t.Errorf("IOVs %+v", all)
		}
	})

	t.Run("IOVs need a known run and menu", func(t *testing.T) {
		s := open(t)
		run := newRun(t, s)
		if err := s.AppendIOV(ctx, IOV{Run: run, SinceLS: 1, MenuKey: "sha256:nope", RecordedAt: Now()}); !errors.Is(err, ErrNotFound) {
			t.Errorf("unknown menu: %v", err)
		}
		if err := s.AppendIOV(ctx, IOV{Run: 0, SinceLS: 1, MenuKey: menu(t, s, 1), RecordedAt: Now()}); !errors.Is(err, ErrNotFound) {
			t.Errorf("unknown run: %v", err)
		}
	})

	t.Run("each lumisection is recorded once", func(t *testing.T) {
		s := open(t)
		run := newRun(t, s)
		for _, ls := range []uint32{3, 1, 2} {
			if err := s.RecordLumi(ctx, Lumi{Run: run, LS: ls, Events: 600, Accepts: 2, AppliedThreshold: 2600, RecordedAt: Now()}); err != nil {
				t.Fatal(err)
			}
		}
		if err := s.RecordLumi(ctx, Lumi{Run: run, LS: 2, Events: 1, RecordedAt: Now()}); !errors.Is(err, ErrDuplicate) {
			t.Errorf("duplicate: %v", err)
		}
		if err := s.RecordLumi(ctx, Lumi{Run: 0, LS: 1, Events: 1, RecordedAt: Now()}); !errors.Is(err, ErrNotFound) {
			t.Errorf("unknown run: %v", err)
		}
		got, _ := s.Lumis(ctx, run)
		if len(got) != 3 || got[0].LS != 1 || got[2].LS != 3 || got[1].Events != 600 {
			t.Errorf("%+v", got)
		}
	})

	t.Run("alarms and overrides keep their order", func(t *testing.T) {
		s := open(t)
		run := newRun(t, s)
		for i, kind := range []string{"stale_counters", "ipbus_lost"} {
			if err := s.RaiseAlarm(ctx, Alarm{Run: run, LS: uint32(i), Kind: kind, RecordedAt: Now()}); err != nil {
				t.Fatal(err)
			}
		}
		if err := s.RecordOverride(ctx, Override{Run: run, LS: 9, Requested: 1 << 30, Accepted: false, Reason: "above maximum", RecordedAt: Now()}); err != nil {
			t.Fatal(err)
		}
		alarms, _ := s.Alarms(ctx, run)
		overrides, _ := s.Overrides(ctx, run)
		if len(alarms) != 2 || alarms[1].Kind != "ipbus_lost" || len(overrides) != 1 || overrides[0].Accepted {
			t.Errorf("%+v %+v", alarms, overrides)
		}
	})
}

func TestMemoryStore(t *testing.T) {
	conformance(t, func(*testing.T) Store { return NewMemory() })
}

// The PostgreSQL store runs when RATEKEEPER_PG_DSN names a database
// (scripts/pg_local.sh starts one; CI uses a service container).
func postgresDSN(t *testing.T) string {
	t.Helper()
	dsn := os.Getenv("RATEKEEPER_PG_DSN")
	if dsn == "" {
		t.Skip("RATEKEEPER_PG_DSN is not set")
	}
	return dsn
}

func openPostgres(t *testing.T) Store {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	s, err := OpenPostgres(ctx, postgresDSN(t))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = s.Close() })
	return s
}

func TestPostgresStore(t *testing.T) {
	postgresDSN(t)
	conformance(t, openPostgres)
}

func TestPostgresRejectsUpdatesDeletesAndTruncates(t *testing.T) {
	s, ok := openPostgres(t).(*Postgres)
	if !ok {
		t.Fatal("not a Postgres store")
	}
	ctx := context.Background()
	run := rand.Uint32N(1<<30) + 1
	if err := s.StartRun(ctx, Run{Number: run, StartedAt: Now(), ConfigHash: "x"}); err != nil {
		t.Fatal(err)
	}
	for _, sql := range []string{
		`UPDATE runs SET config_hash = 'changed' WHERE run = $1`,
		`DELETE FROM runs WHERE run = $1`,
	} {
		if _, err := s.pool.Exec(ctx, sql, run); err == nil {
			t.Errorf("%q succeeded", sql)
		}
	}
	for _, table := range []string{"runs", "menus", "iovs", "lumis", "alarms", "overrides"} {
		if _, err := s.pool.Exec(ctx, "TRUNCATE "+table+" CASCADE"); err == nil {
			t.Errorf("TRUNCATE %s succeeded", table)
		}
	}
	r, err := s.Run(ctx, run)
	if err != nil || r.ConfigHash != "x" {
		t.Errorf("run changed: %+v, %v", r, err)
	}
}

func TestPostgresOpensConcurrently(t *testing.T) {
	dsn := postgresDSN(t)
	ctx := context.Background()
	errs := make(chan error, 8)
	for range 8 {
		go func() {
			s, err := OpenPostgres(ctx, dsn)
			if err == nil {
				_ = s.Close()
			}
			errs <- err
		}()
	}
	for range 8 {
		if err := <-errs; err != nil {
			t.Error(err)
		}
	}
}
