package conditions

import (
	"context"
	_ "embed" // the schema
	"errors"
	"fmt"
	"math"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

//go:embed schema.sql
var schema string

// u32 converts a column the schema bounds to 32 bits; a value outside them
// means the row was not written by this package.
func u32(column string, v int64) (uint32, error) {
	if v < 0 || v > math.MaxUint32 {
		return 0, fmt.Errorf("%s = %d does not fit 32 bits", column, v)
	}
	return uint32(v), nil
}

// Postgres is the Store on PostgreSQL (docs/DESIGN.md, section 11).
type Postgres struct {
	pool *pgxpool.Pool
}

// OpenPostgres connects and creates the schema if it is missing.
func OpenPostgres(ctx context.Context, dsn string) (*Postgres, error) {
	pool, err := pgxpool.New(ctx, dsn)
	if err != nil {
		return nil, fmt.Errorf("connect: %w", err)
	}
	if err := createSchema(ctx, pool); err != nil {
		pool.Close()
		return nil, err
	}
	return &Postgres{pool: pool}, nil
}

// schemaLock is the advisory lock key that serialises schema creation.
const schemaLock = 0x726b5f736368 // "rk_sch"

// createSchema runs schema.sql under an advisory lock in one transaction:
// two processes opening the database at once would otherwise both run its
// CREATE OR REPLACE statements, and one can fail with "tuple concurrently
// updated".
func createSchema(ctx context.Context, pool *pgxpool.Pool) error {
	tx, err := pool.Begin(ctx)
	if err != nil {
		return fmt.Errorf("create schema: %w", err)
	}
	defer func() { _ = tx.Rollback(ctx) }()
	if _, err := tx.Exec(ctx, "SELECT pg_advisory_xact_lock($1)", int64(schemaLock)); err != nil {
		return fmt.Errorf("create schema: %w", err)
	}
	if _, err := tx.Exec(ctx, schema); err != nil {
		return fmt.Errorf("create schema: %w", err)
	}
	if err := tx.Commit(ctx); err != nil {
		return fmt.Errorf("create schema: %w", err)
	}
	return nil
}

// Close releases the connections.
func (p *Postgres) Close() error {
	p.pool.Close()
	return nil
}

// classify maps PostgreSQL errors onto the package's errors.
func classify(err error, what string) error {
	var pg *pgconn.PgError
	if errors.As(err, &pg) {
		switch pg.Code {
		case "23505": // unique_violation
			return fmt.Errorf("%s: %w", what, ErrDuplicate)
		case "23514": // check_violation, raised by the IOV order trigger
			return fmt.Errorf("%s: %w: %s", what, ErrIOVOrder, pg.Message)
		case "23503": // foreign_key_violation
			return fmt.Errorf("%s: %w: %s", what, ErrNotFound, pg.Detail)
		}
	}
	if errors.Is(err, pgx.ErrNoRows) {
		return fmt.Errorf("%s: %w", what, ErrNotFound)
	}
	return fmt.Errorf("%s: %w", what, err)
}

// StartRun records a run; a run number is used once.
func (p *Postgres) StartRun(ctx context.Context, r Run) error {
	_, err := p.pool.Exec(ctx, `INSERT INTO runs (run, started_at, config_hash) VALUES ($1, $2, $3)`,
		r.Number, r.StartedAt, r.ConfigHash)
	if err != nil {
		return classify(err, fmt.Sprintf("run %d", r.Number))
	}
	return nil
}

// Run returns a recorded run.
func (p *Postgres) Run(ctx context.Context, number uint32) (Run, error) {
	r := Run{Number: number}
	err := p.pool.QueryRow(ctx, `SELECT started_at, config_hash FROM runs WHERE run = $1`, number).
		Scan(&r.StartedAt, &r.ConfigHash)
	if err != nil {
		return Run{}, classify(err, fmt.Sprintf("run %d", number))
	}
	return r, nil
}

// PutMenu stores a menu under its content hash.
func (p *Postgres) PutMenu(ctx context.Context, m Menu) (string, error) {
	key, err := m.Key()
	if err != nil {
		return "", err
	}
	_, err = p.pool.Exec(ctx, `INSERT INTO menus (menu_key, model_spec_hash, threshold, enabled, safe)
		VALUES ($1, $2, $3, $4, $5) ON CONFLICT (menu_key) DO NOTHING`,
		key, m.ModelSpecHash, int64(m.Threshold), m.Enabled, m.Safe)
	if err != nil {
		return "", classify(err, "menu")
	}
	return key, nil
}

// Menu returns a stored menu.
func (p *Postgres) Menu(ctx context.Context, key string) (Menu, error) {
	var m Menu
	var threshold int64
	err := p.pool.QueryRow(ctx, `SELECT model_spec_hash, threshold, enabled, safe FROM menus WHERE menu_key = $1`, key).
		Scan(&m.ModelSpecHash, &threshold, &m.Enabled, &m.Safe)
	if err != nil {
		return Menu{}, classify(err, "menu "+key)
	}
	if m.Threshold, err = u32("threshold", threshold); err != nil {
		return Menu{}, err
	}
	return m, nil
}

// AppendIOV adds an IOV after the run's last one.
func (p *Postgres) AppendIOV(ctx context.Context, iov IOV) error {
	_, err := p.pool.Exec(ctx, `INSERT INTO iovs (run, since_ls, menu_key, reason, previous_error_percent, recorded_at)
		VALUES ($1, $2, $3, $4, $5, $6)`,
		iov.Run, iov.SinceLS, iov.MenuKey, iov.Reason, iov.PreviousErrorPercent, iov.RecordedAt)
	if err != nil {
		return classify(err, fmt.Sprintf("run %d IOV since %d", iov.Run, iov.SinceLS))
	}
	return nil
}

const iovColumns = `run, since_ls, menu_key, reason, previous_error_percent, recorded_at`

func scanIOVs(rows pgx.Rows) ([]IOV, error) {
	defer rows.Close()
	var out []IOV
	for rows.Next() {
		var iov IOV
		var run, since int64
		if err := rows.Scan(&run, &since, &iov.MenuKey, &iov.Reason, &iov.PreviousErrorPercent, &iov.RecordedAt); err != nil {
			return nil, fmt.Errorf("scan IOV: %w", err)
		}
		var err1, err2 error
		iov.Run, err1 = u32("run", run)
		iov.SinceLS, err2 = u32("since_ls", since)
		if err := errors.Join(err1, err2); err != nil {
			return nil, err
		}
		out = append(out, iov)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("read IOVs: %w", err)
	}
	return out, nil
}

// IOVs returns a run's IOVs in order.
func (p *Postgres) IOVs(ctx context.Context, run uint32) ([]IOV, error) {
	rows, err := p.pool.Query(ctx, `SELECT `+iovColumns+` FROM iovs WHERE run = $1 ORDER BY since_ls`, run)
	if err != nil {
		return nil, classify(err, "IOVs")
	}
	return scanIOVs(rows)
}

func (p *Postgres) oneIOV(ctx context.Context, what, query string, args ...any) (IOV, error) {
	rows, err := p.pool.Query(ctx, query, args...)
	if err != nil {
		return IOV{}, classify(err, what)
	}
	list, err := scanIOVs(rows)
	if err != nil {
		return IOV{}, err
	}
	if len(list) == 0 {
		return IOV{}, fmt.Errorf("%s: %w", what, ErrNotFound)
	}
	return list[0], nil
}

// IOVAt returns the IOV in force at a lumisection.
func (p *Postgres) IOVAt(ctx context.Context, run, ls uint32) (IOV, error) {
	return p.oneIOV(ctx, fmt.Sprintf("run %d lumisection %d", run, ls),
		`SELECT `+iovColumns+` FROM iovs WHERE run = $1 AND since_ls <= $2 ORDER BY since_ls DESC LIMIT 1`, run, ls)
}

// LastIOV returns the run's latest IOV.
func (p *Postgres) LastIOV(ctx context.Context, run uint32) (IOV, error) {
	return p.oneIOV(ctx, fmt.Sprintf("run %d: no IOV", run),
		`SELECT `+iovColumns+` FROM iovs WHERE run = $1 ORDER BY since_ls DESC LIMIT 1`, run)
}

// RecordLumi records one closed lumisection, once.
func (p *Postgres) RecordLumi(ctx context.Context, l Lumi) error {
	_, err := p.pool.Exec(ctx, `INSERT INTO lumis (run, ls, events, accepts, applied_threshold, recorded_at)
		VALUES ($1, $2, $3, $4, $5, $6)`, l.Run, l.LS, l.Events, l.Accepts, l.AppliedThreshold, l.RecordedAt)
	if err != nil {
		return classify(err, fmt.Sprintf("run %d lumisection %d", l.Run, l.LS))
	}
	return nil
}

// Lumis returns a run's lumisections in order.
func (p *Postgres) Lumis(ctx context.Context, run uint32) ([]Lumi, error) {
	rows, err := p.pool.Query(ctx, `SELECT ls, events, accepts, applied_threshold, recorded_at
		FROM lumis WHERE run = $1 ORDER BY ls`, run)
	if err != nil {
		return nil, classify(err, "lumisections")
	}
	defer rows.Close()
	var out []Lumi
	for rows.Next() {
		var ls, events, accepts, thr int64
		l := Lumi{Run: run}
		if err := rows.Scan(&ls, &events, &accepts, &thr, &l.RecordedAt); err != nil {
			return nil, fmt.Errorf("scan lumisection: %w", err)
		}
		var errs [4]error
		l.LS, errs[0] = u32("ls", ls)
		l.Events, errs[1] = u32("events", events)
		l.Accepts, errs[2] = u32("accepts", accepts)
		l.AppliedThreshold, errs[3] = u32("applied_threshold", thr)
		if err := errors.Join(errs[:]...); err != nil {
			return nil, err
		}
		out = append(out, l)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("read lumisections: %w", err)
	}
	return out, nil
}

// RaiseAlarm records an alarm.
func (p *Postgres) RaiseAlarm(ctx context.Context, a Alarm) error {
	_, err := p.pool.Exec(ctx, `INSERT INTO alarms (run, ls, kind, detail, recorded_at) VALUES ($1, $2, $3, $4, $5)`,
		a.Run, a.LS, a.Kind, a.Detail, a.RecordedAt)
	if err != nil {
		return classify(err, "alarm")
	}
	return nil
}

// Alarms returns a run's alarms in the order raised.
func (p *Postgres) Alarms(ctx context.Context, run uint32) ([]Alarm, error) {
	rows, err := p.pool.Query(ctx, `SELECT ls, kind, detail, recorded_at FROM alarms WHERE run = $1 ORDER BY id`, run)
	if err != nil {
		return nil, classify(err, "alarms")
	}
	defer rows.Close()
	var out []Alarm
	for rows.Next() {
		var ls int64
		a := Alarm{Run: run}
		if err := rows.Scan(&ls, &a.Kind, &a.Detail, &a.RecordedAt); err != nil {
			return nil, fmt.Errorf("scan alarm: %w", err)
		}
		var err error
		if a.LS, err = u32("ls", ls); err != nil {
			return nil, err
		}
		out = append(out, a)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("read alarms: %w", err)
	}
	return out, nil
}

// RecordOverride records an operator request.
func (p *Postgres) RecordOverride(ctx context.Context, o Override) error {
	_, err := p.pool.Exec(ctx, `INSERT INTO overrides (run, ls, requested, accepted, reason, recorded_at)
		VALUES ($1, $2, $3, $4, $5, $6)`, o.Run, o.LS, int64(o.Requested), o.Accepted, o.Reason, o.RecordedAt)
	if err != nil {
		return classify(err, "override")
	}
	return nil
}

// Overrides returns a run's operator requests in order.
func (p *Postgres) Overrides(ctx context.Context, run uint32) ([]Override, error) {
	rows, err := p.pool.Query(ctx, `SELECT ls, requested, accepted, reason, recorded_at FROM overrides
		WHERE run = $1 ORDER BY id`, run)
	if err != nil {
		return nil, classify(err, "overrides")
	}
	defer rows.Close()
	var out []Override
	for rows.Next() {
		var ls, req int64
		o := Override{Run: run}
		if err := rows.Scan(&ls, &req, &o.Accepted, &o.Reason, &o.RecordedAt); err != nil {
			return nil, fmt.Errorf("scan override: %w", err)
		}
		var err1, err2 error
		o.LS, err1 = u32("ls", ls)
		o.Requested, err2 = u32("requested", req)
		if err := errors.Join(err1, err2); err != nil {
			return nil, err
		}
		out = append(out, o)
	}
	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("read overrides: %w", err)
	}
	return out, nil
}

// Now is the clock records use; UTC with microsecond precision, as PostgreSQL stores it.
func Now() time.Time { return time.Now().UTC().Truncate(time.Microsecond) }
