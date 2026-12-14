package conditions

import (
	"context"
	"fmt"
	"sort"
	"sync"
)

// Memory is an in-process Store for tests and for running without a
// database. It enforces the same rules as the PostgreSQL store.
type Memory struct {
	mu        sync.Mutex
	runs      map[uint32]Run
	menus     map[string]Menu
	iovs      map[uint32][]IOV
	lumis     map[uint32]map[uint32]Lumi
	alarms    map[uint32][]Alarm
	overrides map[uint32][]Override
}

// NewMemory returns an empty store.
func NewMemory() *Memory {
	return &Memory{
		runs:      map[uint32]Run{},
		menus:     map[string]Menu{},
		iovs:      map[uint32][]IOV{},
		lumis:     map[uint32]map[uint32]Lumi{},
		alarms:    map[uint32][]Alarm{},
		overrides: map[uint32][]Override{},
	}
}

// StartRun records a run; a run number is used once.
func (m *Memory) StartRun(_ context.Context, r Run) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	if _, ok := m.runs[r.Number]; ok {
		return fmt.Errorf("run %d: %w", r.Number, ErrDuplicate)
	}
	m.runs[r.Number] = r
	return nil
}

// Run returns a recorded run.
func (m *Memory) Run(_ context.Context, number uint32) (Run, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	r, ok := m.runs[number]
	if !ok {
		return Run{}, fmt.Errorf("run %d: %w", number, ErrNotFound)
	}
	return r, nil
}

// PutMenu stores a menu under its content hash.
func (m *Memory) PutMenu(_ context.Context, menu Menu) (string, error) {
	key, err := menu.Key()
	if err != nil {
		return "", err
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	m.menus[key] = menu
	return key, nil
}

// Menu returns a stored menu.
func (m *Memory) Menu(_ context.Context, key string) (Menu, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	menu, ok := m.menus[key]
	if !ok {
		return Menu{}, fmt.Errorf("menu %s: %w", key, ErrNotFound)
	}
	return menu, nil
}

// AppendIOV adds an IOV after the run's last one.
func (m *Memory) AppendIOV(_ context.Context, iov IOV) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	if _, ok := m.runs[iov.Run]; !ok {
		return fmt.Errorf("run %d: %w", iov.Run, ErrNotFound)
	}
	if _, ok := m.menus[iov.MenuKey]; !ok {
		return fmt.Errorf("menu %s: %w", iov.MenuKey, ErrNotFound)
	}
	list := m.iovs[iov.Run]
	if n := len(list); n > 0 && iov.SinceLS <= list[n-1].SinceLS {
		return fmt.Errorf("run %d: IOV since %d after %d: %w", iov.Run, iov.SinceLS, list[n-1].SinceLS, ErrIOVOrder)
	}
	m.iovs[iov.Run] = append(list, iov)
	return nil
}

// IOVs returns a run's IOVs in order.
func (m *Memory) IOVs(_ context.Context, run uint32) ([]IOV, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	return append([]IOV(nil), m.iovs[run]...), nil
}

// IOVAt returns the IOV in force at a lumisection.
func (m *Memory) IOVAt(_ context.Context, run, ls uint32) (IOV, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	list := m.iovs[run]
	i := sort.Search(len(list), func(i int) bool { return list[i].SinceLS > ls })
	if i == 0 {
		return IOV{}, fmt.Errorf("run %d lumisection %d: %w", run, ls, ErrNotFound)
	}
	return list[i-1], nil
}

// LastIOV returns the run's latest IOV.
func (m *Memory) LastIOV(_ context.Context, run uint32) (IOV, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	list := m.iovs[run]
	if len(list) == 0 {
		return IOV{}, fmt.Errorf("run %d: no IOV: %w", run, ErrNotFound)
	}
	return list[len(list)-1], nil
}

// RecordLumi records one closed lumisection, once.
func (m *Memory) RecordLumi(_ context.Context, l Lumi) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	if _, ok := m.runs[l.Run]; !ok { // PostgreSQL: lumis.run references runs
		return fmt.Errorf("run %d: %w", l.Run, ErrNotFound)
	}
	if m.lumis[l.Run] == nil {
		m.lumis[l.Run] = map[uint32]Lumi{}
	}
	if _, ok := m.lumis[l.Run][l.LS]; ok {
		return fmt.Errorf("run %d lumisection %d: %w", l.Run, l.LS, ErrDuplicate)
	}
	m.lumis[l.Run][l.LS] = l
	return nil
}

// Lumis returns a run's lumisections in order.
func (m *Memory) Lumis(_ context.Context, run uint32) ([]Lumi, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	out := make([]Lumi, 0, len(m.lumis[run]))
	for _, l := range m.lumis[run] {
		out = append(out, l)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].LS < out[j].LS })
	return out, nil
}

// RaiseAlarm records an alarm.
func (m *Memory) RaiseAlarm(_ context.Context, a Alarm) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.alarms[a.Run] = append(m.alarms[a.Run], a)
	return nil
}

// Alarms returns a run's alarms in the order raised.
func (m *Memory) Alarms(_ context.Context, run uint32) ([]Alarm, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	return append([]Alarm(nil), m.alarms[run]...), nil
}

// RecordOverride records an operator request.
func (m *Memory) RecordOverride(_ context.Context, o Override) error {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.overrides[o.Run] = append(m.overrides[o.Run], o)
	return nil
}

// Overrides returns a run's operator requests in order.
func (m *Memory) Overrides(_ context.Context, run uint32) ([]Override, error) {
	m.mu.Lock()
	defer m.mu.Unlock()
	return append([]Override(nil), m.overrides[run]...), nil
}

// Close does nothing.
func (m *Memory) Close() error { return nil }
