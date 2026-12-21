// Package control holds the threshold controller and its safeguards.
//
// The control law is the paper's PD controller (arXiv:2601.08910, section
// 5), as reproduced in ml/src/ratekeeper/control/pd.py:
//
//	e_n     = a_n - a_target                              (percentage points)
//	u_{n+1} = u_n + Kp * e_n + Kd * (e_n - e_{n-1})       (e_{-1} = 0)
//
// The threshold here is the trigger register's value, an unsigned integer in
// anomaly-score units, so the safeguards are exact: one step moves the
// threshold by at most MaxStep, and it never leaves [Min, Max].
package control

import (
	"errors"
	"fmt"
	"math"
)

// TargetPercent is 100 kHz of 40 MHz (paper sections 4 and 8.1).
const TargetPercent = 0.25

// Config holds the gains, the target and the safeguards.
type Config struct {
	KpPerPercent  float64 // threshold units per percentage point of acceptance
	KdPerPercent  float64
	TargetPercent float64
	Min           uint32 // inclusive bounds of the threshold
	Max           uint32
	MaxStep       uint32 // largest change per update
}

// ScoreUnitsPerMSE converts the float model's mean squared error to the
// quantized score: the score is the sum of 25 squared differences
// (ml/src/ratekeeper/models/quantized.py, SCORE_FORMAT).
const ScoreUnitsPerMSE = 25

// ADConfig is the AD path controller of docs/RESULTS.md (Kp = 80 per
// percentage point in MSE units) in score units, with safeguards for the
// 24-bit threshold register.
var ADConfig = Config{
	KpPerPercent:  80 * ScoreUnitsPerMSE,
	KdPerPercent:  0,
	TargetPercent: TargetPercent,
	Min:           1,
	Max:           1<<24 - 1,
	MaxStep:       1000, // 40 in MSE units: a third of the typical threshold per update
}

// ErrConfig reports a configuration whose safeguards would be meaningless.
var ErrConfig = errors.New("invalid controller configuration")

// Validate checks the configuration.
func (c Config) Validate() error {
	switch {
	case c.Min > c.Max:
		return fmt.Errorf("%w: min %d > max %d", ErrConfig, c.Min, c.Max)
	case c.MaxStep == 0:
		return fmt.Errorf("%w: max step must be positive", ErrConfig)
	case math.IsNaN(c.KpPerPercent) || math.IsInf(c.KpPerPercent, 0) ||
		math.IsNaN(c.KdPerPercent) || math.IsInf(c.KdPerPercent, 0):
		return fmt.Errorf("%w: gains must be finite", ErrConfig)
	case !(c.TargetPercent > 0 && c.TargetPercent < 100):
		return fmt.Errorf("%w: target %v%% is not a fraction of the rate", ErrConfig, c.TargetPercent)
	}
	return nil
}

// State is the controller's memory between updates.
type State struct {
	Threshold            uint32
	PreviousErrorPercent float64
}

// Step is one update and whether a safeguard changed it.
type Step struct {
	State        State
	ErrorPercent float64
	Requested    float64 // threshold before the safeguards
	Limited      bool    // the slew limit or a bound applied
}

// ErrObservation reports an acceptance that cannot be used.
var ErrObservation = errors.New("invalid observed acceptance")

// Update moves the threshold from one window's observed acceptance, in
// percent of events.
func Update(c Config, s State, observedPercent float64) (Step, error) {
	if math.IsNaN(observedPercent) || math.IsInf(observedPercent, 0) || observedPercent < 0 || observedPercent > 100 {
		return Step{}, fmt.Errorf("%w: %v%%", ErrObservation, observedPercent)
	}
	e := observedPercent - c.TargetPercent
	change := c.KpPerPercent*e + c.KdPerPercent*(e-s.PreviousErrorPercent)
	requested := float64(s.Threshold) + change

	step := math.Round(change)
	step = math.Max(-float64(c.MaxStep), math.Min(float64(c.MaxStep), step))
	next := float64(s.Threshold) + step
	next = math.Max(float64(c.Min), math.Min(float64(c.Max), next))
	threshold := uint32(next)
	return Step{
		State:        State{Threshold: threshold, PreviousErrorPercent: e},
		ErrorPercent: e,
		Requested:    requested,
		Limited:      float64(threshold) != math.Round(requested),
	}, nil
}

// Clamp brings an operator's or a configuration's threshold within bounds,
// reporting whether it was already within them.
func (c Config) Clamp(t uint32) (uint32, bool) {
	switch {
	case t < c.Min:
		return c.Min, false
	case t > c.Max:
		return c.Max, false
	}
	return t, true
}

// BandLowPercent and BandHighPercent are the tolerance band around the
// target, 90 and 110 kHz of 40 MHz, as acceptances.
const (
	BandLowPercent  = 0.225
	BandHighPercent = 0.275
)

// certainty is ln(10^4): OutOfBand is wrong at most once in 10,000 looks at
// a trigger that sits exactly on the edge of the band.
const certainty = 9.21

// OutOfBand reports whether the accepts counted so far are too many or too
// few to be a fluctuation of a rate inside the band, so that the controller
// can act before its window is full. Too many fill the readout and stop data
// taking; too few throw good events away.
//
// It uses the Chernoff bound on the Poisson tail. For a mean mu, the chance
// of a count as far out as k, on k's side of mu, is at most
//
//	exp(-(k ln(k/mu) - k + mu))
//
// which holds for a handful of accepts as well as for millions.
func OutOfBand(events, accepts uint64) bool {
	k := float64(accepts)
	low := float64(events) * BandLowPercent / 100
	high := float64(events) * BandHighPercent / 100
	switch {
	case k > high && high > 0:
		return surprise(k, high) > certainty
	case k < low:
		return surprise(k, low) > certainty
	}
	return false
}

func surprise(k, mu float64) float64 {
	if k == 0 {
		return mu
	}
	return k*math.Log(k/mu) - k + mu
}
