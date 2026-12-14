// Package runcontrol is the trigger supervisor: a run-control state machine
// and the loop that reads the trigger's lumisection counters, steers its
// threshold, falls back to a safe menu when the counters cannot be trusted,
// and records everything in the conditions database.
package runcontrol

import (
	"errors"
	"fmt"
)

// State is a run-control state.
type State string

// States, in the spirit of CMS run control (simplified).
const (
	Halted     State = "halted"
	Configured State = "configured"
	Running    State = "running"
	Safe       State = "safe"  // fallback menu, controller frozen
	Error      State = "error" // lost the trigger; trying to recover
)

// Event moves the state machine.
type Event string

// Events.
const (
	Configure Event = "configure"
	Start     Event = "start"
	Stop      Event = "stop"
	Fault     Event = "fault"   // counters cannot be trusted: go to the safe menu
	Resume    Event = "resume"  // counters healthy again
	Lost      Event = "lost"    // the trigger stopped answering
	Recovered Event = "recover" // the trigger answers again and is reconfigured
)

var transitions = map[State]map[Event]State{
	Halted:     {Configure: Configured},
	Configured: {Start: Running, Lost: Error},
	Running:    {Stop: Configured, Fault: Safe, Lost: Error},
	Safe:       {Resume: Running, Stop: Configured, Lost: Error},
	Error:      {Recovered: Running, Stop: Halted},
}

// ErrTransition reports an event the current state does not accept.
var ErrTransition = errors.New("invalid run-control transition")

// FSM is the run-control state machine. It is not safe for concurrent use.
type FSM struct {
	state State
}

// NewFSM starts in Halted.
func NewFSM() *FSM { return &FSM{state: Halted} }

// State returns the current state.
func (f *FSM) State() State { return f.state }

// Fire applies an event and returns the new state.
func (f *FSM) Fire(e Event) (State, error) {
	next, ok := transitions[f.state][e]
	if !ok {
		return f.state, fmt.Errorf("%w: %s in state %s", ErrTransition, e, f.state)
	}
	f.state = next
	return next, nil
}
