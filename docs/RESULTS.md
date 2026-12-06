# Results

Every number on this page comes from a Makefile target and its JSON output in `docs/figures/`. Data: CMS 2016 Open Data, via doi:10.5281/zenodo.17399948 (CC BY 4.0). These are not CMS results.

Paper: S. Emami, C. Tosciri, G. Salvi, Z. Ding, Y. Chen, A. Gandrakota, C. Herwig, D. W. Miller, J. Ngadiuba and N. Tran, "Towards a Self-Driving Trigger at the LHC: Adaptive Response in Real Time", [arXiv:2601.08910](https://arxiv.org/abs/2601.08910) (2026).

## F3 status

The F3 gate in [DESIGN.md](DESIGN.md#3-build-order-foundation-walls-decoration) asks for two things: `make reproduce` regenerates figures that match the paper qualitatively, and this page lists every mismatch and why. Each item below links to the section with the numbers.

### What matches the paper

- **Event stream.** The HT background stream is identical, event for event, to the authors' published one (1,662,241 events). [F3a](#f3a-ht-path-on-real-data-fixed-menu-vs-pd-controller)
- **Shape of every reproduced figure.** On both paths the fixed menu's rate falls through the run and the PD controller holds it near 100 kHz. Figs. 25a/b, 26a/b and 27a/b.
- **HT efficiency gain.** h→4b relative cumulative efficiency +23.9% at the end of the run; the paper says "up to 25%". [F3a](#comparison-with-the-paper)
- **AD figures with Kp = 80.** Mean PD rate 94.5 kHz, end-of-run relative cumulative efficiency 1.167 / 0.966 (h→4b, PD / fixed) and 1.032 / 0.981 (tt̄), against about 1.21 / 0.97 and 1.04 / 0.98 read off Fig. 27b. [F3b part 1](#part-1-the-papers-figures-from-the-published-scores)
- **The paper's Run 283876 cross-checks.** HT cut for 400× rejection 228.2 GeV (paper 227.5); HT efficiencies at 227.5 GeV within 0.11 percentage points. [F3b part 2](#part-2-the-autoencoder-retrained-with-our-code)

### What does not match, and why

| Mismatch | Size | Cause | Status |
|---|---|---|---|
| First-batch efficiency ε(t0), HT and AD | up to 0.84 percentage points | Random NPV matching of signal to data; the paper used a different draw from the one on Zenodo | Explained. Over 200 matching seeds (HT) the paper's values lie 0.5σ (tt̄) and 2.0σ (h→4b) from the mean |
| Per-batch rate "within the tolerance band" | 47% (HT) and 53% (AD) of batches inside 90 to 110 kHz | Poisson counting at 50 accepted events per batch; a perfect controller reaches 56% | Explained; the band holds for the mean, not per batch. Study 4 |
| AD controller gain | Committed Kp = 15 gives a mean PD rate of 77.5 kHz | The figure was made with Kp = 80 ("SH uses 80 for v2" in the authors' code) | Reproduced with Kp = 80; to confirm with the authors (open question 6) |
| AD h→4b end-of-run gain, Kp = 80 | 1.167 against about 1.21 read off Fig. 27b | Not established. The ε(t0) matching difference is a candidate, not checked | Open |
| Retrained autoencoder trigger performance | tt̄ efficiency at 0.25% background 57.8% (published model 89.0%); h→4b 6.9% (14.0%) | Not established. Unnormalised inputs make the score depend on how much HT the model fails to reconstruct; seed dependence is large in a trial | Open until `make ad-seed-scan` has run (open questions 8, 9) |
| Number of batches plotted | 73, the authors' code plots 74 | ratekeeper drops the final partial batch of 2,241 events | Deliberate |

### Not finished

- `make ad-seed-scan` has not run to completion, so [Seed dependence](#seed-dependence) has no numbers.
- The F3a and F3b results paragraphs are TODO(owner).
- The authors' repository has no licence. ratekeeper reads it to check values and copies nothing from it.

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

## F3b: AD path on real data, and a retrained autoencoder

`make reproduce-ad` (script: `analysis/reproduce_ad.py`, numbers: `docs/figures/ad_reproduction.json`) and `make ad-seed-scan` (script: `analysis/ad_seed_scan.py`, numbers: `docs/figures/ad_seed_scan.json`). `make reproduce` runs the HT and AD reproductions together; the seed scan takes about 15 minutes and runs separately.

### Part 1: the paper's figures, from the published scores

The authors published their d = 2 model's anomaly scores for every event of the stream (`*_score02` in `Trigger_food_Data.h5`). Replaying them through the same set-up as the HT path reproduces Figs. 25b, 26b and 27b.

![AD background rate](figures/ad_rate_run283408.png)

![AD relative cumulative efficiency](figures/ad_cumulative_efficiency_run283408.png)

Settings are as for the HT path (stream, batches, calibration window, skipped batches), except:

| Setting | Value | Source |
|---|---|---|
| Trigger variable | published `bkg_score02`, `tt_score02`, `aa_score02`, row-aligned with our stream | Authors' Zenodo file |
| Signal matching | the authors' own NPV-matched columns (our matcher cannot be used: per-event scores exist only for their matched events) | Authors' Zenodo file |
| Controller | Kp = 80, Kd = 0 (score units per percentage point) | Paper gives none. Authors' committed code: Kp = 15, with the comment "SH uses 80 for v2". 80 reproduces the published figure; see below |
| Fixed threshold | 99.75th percentile of events 200,000 to 240,000: **289.7** | As for HT |

| Quantity | Paper (Figs. 25b, 26b, 27b) | Published scores, Kp = 80 | Published scores, Kp = 15 |
|---|---|---|---|
| ε(t0), tt̄ | 85.59% | 86.43% | 86.43% |
| ε(t0), h→4b | 11.65% | 12.05% | 12.05% |
| Fixed menu rate | "decreases with time" | 112 kHz first batch, 40 kHz last; mean 57.0 kHz | same |
| PD rate, mean | near 100 kHz in Fig. 25b | 94.5 kHz | 77.5 kHz |
| PD batches inside 90 to 110 kHz | "within the target tolerance band" | 53% | 15% |
| Relative cumulative efficiency at the end, h→4b, PD / fixed | about 1.21 / 0.97, read off Fig. 27b | 1.167 / 0.966 | 1.091 / 0.966 |
| Relative cumulative efficiency at the end, tt̄, PD / fixed | about 1.04 / 0.98, read off Fig. 27b | 1.032 / 0.981 | 1.016 / 0.981 |

Values "read off" the paper's figure are estimates from the plotted curves; the paper gives no numbers for them.

**The published figure was made with Kp = 80, not the committed Kp = 15.** With Kp = 15 the PD rate sits 22 kHz below target on average and the figure would show it well below the band; Fig. 25b shows it near 100 kHz, as Kp = 80 does. The fixed-menu curves match either way.

**ε(t0) differs even with the authors' own matched columns.** As on the HT path, the first-batch efficiency computed from the Zenodo file (86.43%, 12.05%) is not the one printed in the paper (85.59%, 11.65%), so the paper's figures were made from a different matching draw than the one published.

### The PD controller lags a drifting threshold by drift / Kp

The update u ← u + Kp·e acts as integral control on the threshold. When falling pileup moves the right threshold by a steady amount per batch, the controller settles a constant error behind it: e = drift / Kp percentage points, which is (drift / Kp) × 400 kHz below the target. The derivative term does not help, because e − e_prev is zero once the lag is steady. The summaries record the prediction next to the measurement:

| Path | Kp | Threshold drift per batch | Predicted shortfall | Measured shortfall |
|---|---|---|---|---|
| HT | 100 GeV/pp | 0.62 GeV | 2.5 kHz | 2.8 kHz |
| AD, published scores | 80 /pp | 1.04 | 5.2 kHz | 5.5 kHz |
| AD, published scores | 15 /pp | 0.84 | 22.3 kHz | 22.5 kHz |
| AD, retrained model | 80 /pp | 0.68 | 3.4 kHz | 3.3 kHz |

This is why the committed AD gain cannot hold 100 kHz, and it is a design constraint for the W2 supervisor: the gain must be large relative to the expected drift, or the controller needs a feed-forward or true integral term.

### Part 2: the autoencoder, retrained with our code

| Setting | Value | Source |
|---|---|---|
| Training data | Run 283876, the paper's event selection: 549,206 events | Paper §3.1 |
| Inputs | 25 per event: 8 jets × (η + 5, φ + π, pT) sorted by pT, jets failing pT > 20 GeV, \|η\| < 2.5 masked to (−1, −1, 0), then NPV; no normalisation | Content: paper §3.1. Encoding: authors' code only |
| Model | Dense(2, ReLU) → Dense(25, ReLU), 127 parameters | Paper §3.1 ("single encoding and decoding layer", d = 2); ReLU from authors' code |
| Score | mean squared error over the 25 inputs | Paper §3.1 |
| Training | MSE loss, Adamax (learning rate 0.001), batch 32, 80/20 split, early stopping on validation loss with patience 3, best weights kept, at most 100 epochs | Authors' code only |
| Seed | 20260128, fixed before any result; Keras 3 on JAX, CPU | ratekeeper |

Training is deterministic: rerunning gives bit-identical weights (SHA-256 `20544e7c…`, recorded in the JSON). It stops after 22 epochs with the best validation loss 14.74 at epoch 19.

**Our pipeline reproduces the paper's own cross-check numbers:**

| Check (Run 283876 test data) | Paper | ratekeeper |
|---|---|---|
| HT cut for 400× rejection | 227.5 GeV (Fig. 8) | 228.2 GeV |
| HT efficiency at 227.5 GeV, tt̄ | 85.49% (Fig. 7a) | 85.60% |
| HT efficiency at 227.5 GeV, h→4b | 11.12% (Fig. 7a) | 11.17% |

**Our retrained model agrees with the published one on ranking, not on the tail that matters:**

| Quantity (Run 283408) | Published model | Retrained (seed 20260128) |
|---|---|---|
| AD cut for 400× rejection on Run 283876 test data | 266.5 (Fig. 8) | 116.1 |
| Score at the 50th / 99th / 99.75th background percentile | 21.3 / 161.7 / 248.6 | 8.3 / 72.6 / 104.7 |
| Rank correlation between the two models' scores | 0.907 | |
| Share of the accepted 0.25% that both models accept | 21.5% | |
| Rank correlation of the score with HT | 0.930 | 0.818 |
| Signal efficiency at 0.25% background, tt̄ | 89.0% | 57.8% |
| Signal efficiency at 0.25% background, h→4b | 14.0% | 6.9% |

![Score distributions of both models](figures/ad_score_comparison_run283408.png)

Our model reconstructs the background better (its scores are about 2.4 times smaller) but triggers worse. The published model's score follows HT more closely, and both benchmark signals have high HT. With these unnormalised inputs the loss is dominated by jet pT in GeV, so how much of HT a model "fails to reconstruct" sets how HT-like its score is.

Replayed through the same menus with Kp = 80, the retrained model's fixed menu drifts further (106 kHz to 18 kHz) and the PD controller holds a mean of 96.7 kHz with 51% of batches in the band. Its relative cumulative gains (h→4b +43%, tt̄ +22%) are larger than the published model's because its fixed menu loses more; its absolute efficiencies are lower.

### Seed dependence

`make ad-seed-scan` retrains the same recipe under the default seed and eight others and records, per seed, the validation loss, dead latent units, AD cut, agreement with the published scores and signal efficiency at 0.25%. It has not yet been run to completion, so this section has no numbers yet. Two finished seeds in a trial run differed by a factor of three in validation loss and by more than 20 percentage points in tt̄ efficiency, which is why the scan exists. The default seed was fixed before any result and will not be changed based on it.

### Results paragraph

TODO(owner): write the results paragraph for F3b from the numbers above.

## Open questions

Things the paper leaves ambiguous or that its code does differently from its text. Each needs either an answer from the authors or an explicit choice by us.

1. **Gains and error units.** The paper gives the PD form but no numeric gains and no unit for e. The code uses acceptance in percent, with Kp = 100 and Kd = 5 for HT. Kp = 100 GeV per percentage point means one extra passing event in a batch (0.005 percentage points) moves the threshold by 0.5 GeV.
2. **Events with NPV = 0 are removed.** 16.4% of run 283408 is dropped before anything else, and the paper doesn't mention it. A real L1 trigger sees those bunch crossings, so the "background rate" here is the rate among events with at least one good vertex.
3. **The first 10 batches are skipped**, about 2.2 h of the run (lumisections 1 to 336), and the fixed threshold is calibrated on batches 11 and 12, not on "the first few batches". Either choice changes the fixed menu's starting rate and therefore the size of its drift.
4. **The HT definition differs between data and simulation in the authors' code.** For data, HT is recomputed with the paper's §1 selection. For simulation (`process_h5_file_MC`), it is the stored `ht` column, which is not that sum (docs/data.md). The MC-background figures (Figs. 10 to 15) therefore use a different HT from the data figures. To check in F3b or later.
5. **Rate convention.** Rates are pass fraction × 40 MHz, as if every bunch crossing collided. With the 2016 filling scheme fewer than 3564 bunch slots collide, so a real L1 rate for the same pass fraction is lower. This is the paper's convention and we keep it for the reproduction.
6. **AD gains.** The authors' committed code uses Kp = 15, Kd = 0, with a comment "SH uses 80 for v2". Replaying their published scores, only Kp ≈ 80 reproduces Fig. 25b (see F3b). To confirm with the authors.
7. **Masked jets put a floor under the score.** Masked jets have η = φ = −1, which a ReLU output can never produce, so every masked slot adds at least 2/25 = 0.08 to the score, whatever the model learns. An event with no selected jet scores at least 16/25 = 0.64; the published scores' minimum is 0.665. Part of the anomaly score is therefore a fixed count of empty jet slots.
8. **Inputs are not normalised.** pT in GeV, NPV as a count, and shifted η and φ enter the MSE on their raw scales, so pT dominates the loss. The code's docstring for this model mentions mean-centring, but the training inputs are not centred.
9. **The paper's latent-dimension study (Fig. 7) rests on one training per dimension.** A trial of the F3b seed scan found the d = 2 recipe alone spreading widely across seeds in signal efficiency. Any comparison between models (latent dimension, quantisation in F5) needs several seeds per point.
10. **Tied jet pT.** Jets with equal pT are common (0.5 GeV steps). The authors sort with an unstable argsort, ratekeeper with a stable one, so tied jets can sit in a different order in the inputs.
