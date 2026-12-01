# Results

Every number on this page comes from a Makefile target and its JSON output in `docs/figures/`. Data: CMS 2016 Open Data, via doi:10.5281/zenodo.17399948 (CC BY 4.0). These are not CMS results.

Paper: S. Emami, C. Tosciri, G. Salvi, Z. Ding, Y. Chen, A. Gandrakota, C. Herwig, D. W. Miller, J. Ngadiuba and N. Tran, "Towards a Self-Driving Trigger at the LHC: Adaptive Response in Real Time", [arXiv:2601.08910](https://arxiv.org/abs/2601.08910) (2026).

## F3a: HT path on real data, fixed menu vs PD controller

`make reproduce-ht` (script: `analysis/reproduce_ht.py`, numbers: `docs/figures/ht_reproduction.json`). Reproduces the paper's Figs. 25a, 26a and 27a.

![Background rate](figures/ht_rate_run283408.png)

![Relative instantaneous efficiency](figures/ht_relative_efficiency_run283408.png)

![Relative cumulative efficiency](figures/ht_cumulative_efficiency_run283408.png)

### Settings and where each comes from

The paper's text leaves several settings open. Where it does, the value was checked against the authors' code ([Shaghayegh-E/Adaptive-particlephysics-triggers](https://github.com/Shaghayegh-E/Adaptive-particlephysics-triggers), commit `db3f0dc`, no licence; read, not copied).

| Setting | Value | Source |
|---|---|---|
| Background | Run 283408, recorded zero-bias stream | Paper §8.1 |
| HT | Σ pT of jets with pT > 20 GeV and \|η\| < 2.5, recomputed from the stored jets | Paper §1 |
| Event selection | drop events with NPV = 0 (325,701, 16.4%), then drop the first event | Authors' code only |
| Signal | tt̄ and h→aa→4b simulation, one random event with the same NPV per data event | Paper §2; our own matcher, seed fixed |
| Batch | 20,000 events (about 12 min of this run) | Paper §8.1 |
| Skipped at start | first 10 batches (lumisections 1 to 336, about 2.2 h) | Authors' code only |
| Fixed threshold | 99.75th percentile of events 200,000 to 240,000: **234.5 GeV** | Paper §4 says "first few batches"; window from authors' code |
| Rate | pass fraction × 40 MHz; target 100 kHz = 0.25% | Paper §4 |
| Controller | u ← u + Kp·e + Kd·(e − e_prev), e = acceptance − 0.25 in percentage points | Form: paper §5; units and sign: authors' code |
| Gains | Kp = 100 GeV per percentage point, Kd = 5 | Authors' code only (paper: "obtained from grid searches") |
| Pass decision | value ≥ threshold | Authors' code |

The background stream built by our code is identical, event for event, to `bkg_ht` and `bkg_Npv` in the authors' `Trigger_food_Data.h5` (1,662,241 events). The script checks this on every run.

### Comparison with the paper

| Quantity | Paper | ratekeeper |
|---|---|---|
| ε(t0), tt̄ | 86.02% | 85.88% |
| ε(t0), h→4b | 11.30% | 12.08% |
| Fixed menu rate | "clear and monotonic rate drift" | 106 kHz in the first batch, 28 kHz in the last; mean 52.6 kHz |
| PD controller rate | "within the desired tolerance band" | mean 97.2 kHz; 47% of batches inside 90 to 110 kHz; RMS deviation from 100 kHz: 16.6 kHz |
| PD threshold | not given | 186.3 to 236.1 GeV; safeguards never activated |
| Cumulative efficiency gain, h→4b | "up to 25%" | +23.9% at the end of the run |
| Cumulative efficiency gain, tt̄ | not given | +5.9% at the end of the run |

**Matches:** the event stream (exactly), the shape of all three figures, and the size of the h→4b gain.

**ε(t0) differs because of random NPV matching.** The first-batch efficiency depends on which signal events the matcher draws. Over 200 matching seeds it is 86.14 ± 0.24% for tt̄ and 11.75 ± 0.22% for h→4b. The paper's values lie 0.5σ and 2.0σ from those means, and ours 1.1σ and 1.5σ. Even the authors' own matched columns in `Trigger_food_Data.h5` give 86.35% and 11.47%, so the paper's figure used a different draw from the one on Zenodo.

**"Within the tolerance band" holds for the average, not for each batch.** At 0.25% acceptance a 20,000-event batch passes 50 events on average. Poisson counting alone gives σ = 14.1 kHz, and a perfect controller would put only 56% of batches inside 90 to 110 kHz. The PD controller reaches 47% and 16.6 kHz RMS, close to that floor; it adds a little noise by reacting to statistical fluctuations. The band in the paper's figures is narrower than the per-batch statistical spread. This is the regime study 4 examines.

**Deliberate difference:** the authors' loop also plots a final partial batch (2,241 events here), whose rate has about three times the spread of the others. ratekeeper drops it (`batch_bounds(..., keep_partial=False)`), so 73 batches are shown, not 74.

### Results paragraph

TODO(owner): write the results paragraph for F3a from the numbers above.

## Open questions

Things the paper leaves ambiguous or that its code does differently from its text. Each needs either an answer from the authors or an explicit choice by us.

1. **Gains and error units.** The paper gives the PD form but no numeric gains and no unit for e. The code uses acceptance in percent, with Kp = 100 and Kd = 5 for HT. Kp = 100 GeV per percentage point means one extra passing event in a batch (0.005 percentage points) moves the threshold by 0.5 GeV.
2. **Events with NPV = 0 are removed.** 16.4% of run 283408 is dropped before anything else, and the paper doesn't mention it. A real L1 trigger sees those bunch crossings, so the "background rate" here is the rate among events with at least one good vertex.
3. **The first 10 batches are skipped**, about 2.2 h of the run (lumisections 1 to 336), and the fixed threshold is calibrated on batches 11 and 12, not on "the first few batches". Either choice changes the fixed menu's starting rate and therefore the size of its drift.
4. **The HT definition differs between data and simulation in the authors' code.** For data, HT is recomputed with the paper's §1 selection. For simulation (`process_h5_file_MC`), it is the stored `ht` column, which is not that sum (docs/data.md). The MC-background figures (Figs. 10 to 15) therefore use a different HT from the data figures. To check in F3b or later.
5. **Rate convention.** Rates are pass fraction × 40 MHz, as if every bunch crossing collided. With the 2016 filling scheme fewer than 3564 bunch slots collide, so a real L1 rate for the same pass fraction is lower. This is the paper's convention and we keep it for the reproduction.
6. **AD gains.** The AD controller in the authors' code uses Kp = 15 and Kd = 0, with a comment "SH uses 80 for v2". To confirm on Day 4.
