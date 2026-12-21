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
| Retrained autoencoder trigger performance, default seed | tt̄ efficiency at 0.25% background 57.8% (published model 89.0%); h→4b 6.9% (14.0%) | Training variance: over 9 seeds the same recipe gives 45.8% to 88.3% (median 82.1%); seed 6 gives 88.3% and 13.7% | Explained. [Seed dependence](#seed-dependence), [Training recipe](#training-recipe) |
| Number of batches plotted | 73, the authors' code plots 74 | ratekeeper drops the final partial batch of 2,241 events | Deliberate |

### Not finished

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

ratekeeper rebuilds the paper's HT event stream exactly (1,662,241 events, identical to the authors' published columns) and reproduces Figs. 25a, 26a and 27a. With the fixed threshold of 234.5 GeV the rate falls from 106 kHz in the first batch to 28 kHz in the last (mean 52.6 kHz) as pileup falls through the fill. The PD controller holds a mean of 97.2 kHz. Its 2.8 kHz shortfall is the steady lag of an integrating controller behind a drifting threshold, which drift / Kp predicts as 2.5 kHz. The h→4b cumulative efficiency ends 23.9% above the fixed menu's, where the paper reports "up to 25%". Two differences remain, and both are explained. First-batch efficiencies differ by up to 0.8 percentage points, because the paper used a different random NPV matching from the published file. Only 47% of batches fall inside 90 to 110 kHz, because 50 accepted events per batch give a Poisson spread of 14 kHz, which limits even a perfect controller to 56%.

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

`make ad-seed-scan` (numbers: `docs/figures/ad_seed_scan.json`) retrains the same recipe under the default seed and eight others. The default seed was fixed before any result and is not changed because of this scan.

![Seed scan](figures/ad_seed_scan.png)

| Seed | Epochs | Best validation loss | 0.25% cut on Run 283876 | Rank correlation with published scores | tt̄ efficiency | h→4b efficiency |
|---|---|---|---|---|---|---|
| 20260128 (default) | 22 | 14.7 | 116.1 | 0.907 | 57.8% | 6.92% |
| 1 | 70 | 50.0 | 379.6 | 0.734 | 81.5% | 13.62% |
| 2 | 55 | 28.1 | 202.9 | 0.925 | 82.1% | 13.05% |
| 3 | 66 | 26.8 | 208.9 | 0.903 | 85.2% | 13.19% |
| 4 | 29 | 12.0 | 109.9 | 0.842 | 45.8% | 7.33% |
| 5 | 36 | 15.5 | 129.7 | 0.852 | 73.3% | 8.01% |
| 6 | 25 | 37.1 | 247.6 | 0.980 | 88.3% | 13.70% |
| 7 | 56 | 26.1 | 201.0 | 0.912 | 83.5% | 13.15% |
| 8 | 33 | 53.9 | 391.8 | 0.752 | 84.5% | 13.71% |
| Published model | | | 266.5 | | 89.0% | 13.96% |

The same recipe, changed only in its seed, gives tt̄ efficiencies from 45.8% to 88.3% (median 82.1%) and h→4b from 6.92% to 13.71% (median 13.15%). Seed 6 reproduces the published model: 88.3% and 13.70%, a 0.25% cut of 247.6 against 266.5, and a rank correlation of 0.980 with the published scores. The default seed is the second worst of nine.

The trainings fall into two groups. The four with a validation loss below 16 trigger at 46 to 73% (tt̄) and 7 to 8% (h→4b). The five with a loss of 26 or more trigger at 81 to 88% and 13 to 14%. Reconstructing the background better makes a worse trigger for these benchmarks. This fits what F3b part 2 found: the score triggers well when it follows HT, and a model that leaves more of the jets' pT unreconstructed has a score closer to HT.

### Training recipe

`make ad-recipe-scan` (script: `analysis/ad_recipe_scan.py`, numbers: `docs/figures/ad_recipe_scan.json`). The authors' code trained the model differently over its history. When the published scores were added (December 2025), its training scripts kept only every 100th background event, and one of them used Adam at 0.002 instead of Adamax. From January 2026 the subsampling is commented out, which is the recipe ratekeeper reproduces. Both scripts also train on simulated MinBias by default. The scan trains each variant under five seeds.

![Recipe scan](figures/ad_recipe_scan.png)

| Recipe | Trainings | tt̄ efficiency, min / median / max | h→4b efficiency, min / median / max |
|---|---|---|---|
| All Run 283876 events, Adamax 0.001 (ratekeeper, the seed scan) | 9 | 45.8 / 82.1 / 88.3% | 6.92 / 13.15 / 13.71% |
| Every 100th event, Adamax 0.001 | 5 | 73.7 / 81.2 / 87.5% | 10.18 / 13.67 / 13.77% |
| Every 100th event, Adam 0.002 | 5 | 58.0 / 81.7 / 85.5% | 6.94 / 13.06 / 13.61% |
| All events, Adam 0.002 | 5 | 46.2 / 82.5 / 85.3% | 6.88 / 13.08 / 13.71% |
| MinBias simulation, every 100th event, Adamax 0.001 | 5 | 81.4 / 83.6 / 88.1% | 9.36 / 13.37 / 13.59% |
| Published model | 1 | 89.0% | 13.96% |

The recipe moves the median by about two points; the seed moves single trainings by forty. A given seed tends to land in the same group under every recipe trained on data. Seed 4, for example, gives 46 to 74%, and seed 1 gives 81 to 83%. Training on simulation narrows the spread (81 to 88%) and gives scores that follow HT more closely (rank correlation with HT 0.85 to 0.90, against 0.67 to 0.89 for data). It still does not exceed the published model.

### Results paragraph

Replaying the authors' published scores reproduces Figs. 25b, 26b and 27b, provided the controller uses Kp = 80, the value the authors' code mentions for this version; the committed Kp = 15 leaves the rate 22 kHz below target. The fixed menu's rate falls from 112 to 40 kHz through the run, and the PD controller holds 94.5 kHz with end-of-run relative gains of 1.167 (h→4b) and 1.032 (tt̄). In both paths the remaining shortfall from 100 kHz is the drift / Kp lag of an integrating controller, which the measurements match to within 0.3 kHz. Retraining the autoencoder with our code reproduces the paper's cross-check numbers on Run 283876. The default seed's model triggers worse than the published one (57.8% against 89.0% tt̄ efficiency at 0.25% background), and the seed scan explains why. The same recipe gives 45.8% to 88.3% depending on the seed alone, with a median of 82.1%, and one seed matches the published model to within a point. The difference is therefore training variance and not a mistake in the reproduction. That variance is itself a result: a single training of this model is not a reliable measure of its trigger performance, so comparisons between models need several seeds each.

## F5: the quantized autoencoder and its integer reference

`make quantize-ad` (script: `analysis/quantize_ad.py`, model code: `ml/src/ratekeeper/models/quantized.py`, numbers: `docs/figures/ad_quantized.json`).

### Input format

The Level-1 jets in the files are already on hardware grids: pT in 0.5 GeV steps up to 1023.5 GeV, η on 80 and φ on 72 tower positions at least 0.087 apart, and NPV at most 63. The quantized model reads them as fixed-point words (k sign bit, i integer bits excluding sign, f fractional bits):

| Input | Format (k, i, f) | Bits | Exact? |
|---|---|---|---|
| jet pT [GeV] | (0, 10, 1) | 11 | yes: every stored value |
| jet η + 5 | (1, 3, 5) | 9 | towers stay distinct (step 1/32 against 0.087) |
| jet φ + π | (1, 4, 5) | 10 | towers stay distinct |
| NPV | (0, 7, 0) | 7 | yes |

Masked jets keep the float model's −1 marker. Every quantizer inside the network saturates instead of wrapping, so an event that overflows a learned format still looks anomalous.

### Model and score

HGQ2 trains the paper's d = 2 architecture with one change, a linear output layer instead of a ReLU ([why](#why-the-seed-decided-the-trigger-and-the-fix)), and a learned (k, i, f) per activation and per weight: Adam at 0.001, batch 256, early stopping (patience 6), seed 20260128. It stopped after 25 epochs with a best validation loss of 11.70; the paper's float recipe at the same seed reached 14.74 (F3b). The learned latent formats are (0, 10, 3) and (0, 8, 3).

The anomaly score is the exact sum of squared differences between the quantized inputs and the reconstruction, truncated and saturated to an unsigned 24-bit integer. One score unit is 1/25 of the float model's mean squared error.

### The F5 gate: three computations, one answer

| Sample | Events | HGQ2 vs integer reference, reconstruction | da4ml netlist vs integer reference, score |
|---|---|---|---|
| Run 283408 (the evaluation stream) | 1,662,241 | 0 mismatched events | 0 |
| Run 283876 validation rows | 109,841 | 0 | 0 |
| tt̄ | 2,233,999 | 0 | 0 |
| h→4b | 1,102,412 | 0 | 0 |
| **Total** | **5,108,493** | **0** | **0** |

The integer reference reads only the exported weights and formats (`rtl/generated/qae_score/spec.json`); it shares no code with HGQ2 or da4ml. Its requantization is checked against the `quantizers` package with property-based tests.

### Why the seed decided the trigger, and the fix

`make ad-stability` (script: `analysis/ad_stability.py`, numbers: `docs/figures/ad_stability.json`; about 4 minutes). The first deployed model used the paper's ReLU on the output layer. F3b had shown that this recipe gives a different trigger for every seed, so this script trains it, and its float twin, under five seeds with the ReLU and five without. Everything else is the same.

![Seed stability](figures/ad_stability.png)

| Five seeds each, every fourth event of Run 283408 | Accepted events two seeds share, mean (worst pair) | Outputs stuck at zero, of 25 | Best validation loss | tt̄ efficiency | h→4b efficiency |
|---|---|---|---|---|---|
| Float, ReLU output | 45% (24%) | 9 to 15 | 11.9 to 49.4 | 47.4 to 85.0% | 7.4 to 13.8% |
| Quantized, ReLU output | 44% (22%) | 11 to 16 | 11.9 to 49.4 | 48.9 to 85.1% | 7.1 to 13.8% |
| Float, linear output | 99% (98%) | none | 11.7 to 11.8 | 57.5 to 58.0% | 7.3 to 7.4% |
| **Quantized, linear output (deployed)** | **98% (97%)** | **none** | **11.7 to 11.8** | **55.1 to 58.2%** | **6.8 to 7.5%** |

With a ReLU, an output that is negative for every event passes nothing and receives no gradient, so it stays at zero. Which outputs get stuck depends on the starting weights. An input whose output is stuck enters the score as its own square, so each seed ends up with a different definition of "anomalous". With a linear output none get stuck, and every seed reaches the same loss.

The choice between the two was made without looking at signal: agreement between seeds and reconstruction loss both use background only. On signal the change costs efficiency on average: four of the five quantized ReLU seeds keep more tt̄ than the linear model, and one keeps less. Which one you get is luck, and picking a good seed takes the signal sample that a model-independent trigger is not supposed to need. The linear model gives up the lucky seeds in exchange for a result that can be repeated.

### Is it better than a plain cut?

No. At the same 0.25% background, on the same events (`make ad-stability`; the deployed recipe's five seeds):

| Trigger | tt̄ efficiency | h→4b efficiency |
|---|---|---|
| Cut on HT, the sum of jet pT | 88.5% | 12.8% |
| Autoencoder | 55.1 to 58.2% | 6.8 to 7.5% |
| Half the budget each | 85.8 to 85.9% | 11.5 to 11.6% |
| Kept by the autoencoder and missed by the HT cut | 2.3% | 1.5 to 1.6% |

Both benchmarks are high-HT signals, so HT is close to the best single variable for them. The published model (89.0% and 14.0%) is just ahead of HT, and its score follows HT closely (rank correlation 0.930, F3b). An autoencoder earns its bandwidth on signals HT does not see, and this dataset has none to test that on. What ratekeeper shows about the autoencoder is therefore the machinery (exact in hardware, stable to train, held at its rate), not better physics.

### What quantization costs

Nothing measurable: in the table above the quantized and float versions of each recipe agree on loss, efficiency and stability. For the deployed model, on all of Run 283408:

| At 0.25% background on Run 283408 | Deployed (quantized, linear output) | F3b's float retraining (ReLU output) | Published model |
|---|---|---|---|
| tt̄ efficiency | 57.9% | 57.8% | 89.0% |
| h→4b efficiency | 7.45% | 6.92% | 13.96% |

Replayed through the reproduction's menus (Kp = 80 in MSE units), its scores give the fixed menu a mean of 34.4 kHz and the PD controller 96.7 kHz with 38% of batches in 90 to 110 kHz; the controller's predicted tracking shortfall is 3.4 kHz, measured 3.3 kHz.

### Results paragraph

The deployed model is exact: its integer reference reads only the exported weights and formats and matches both HGQ2 and the da4ml netlist on all 5,108,493 events. It is also repeatable, which the paper's recipe is not. Two trainings of that recipe share 44% of the events they accept, because 11 to 16 of the 25 ReLU outputs get stuck at zero and the seed decides which; with a linear output they share 98%. It is not a better trigger than a cut on HT. At the same rate HT keeps 88.5% of tt̄ and 12.8% of h→4b, and the autoencoder 57.9% and 7.5%. Sharing the bandwidth between them loses signal on both benchmarks. Showing what an autoencoder adds needs a signal that HT misses.

## F6: the RTL

`make rtl-export` (script: `analysis/export_rtl.py`), `make rtl-bitexact`, `make rtl-synth` (numbers: `docs/figures/rtl_bitexact.json`, `docs/figures/rtl_synth.json`, `rtl/generated/qae_score/PROVENANCE.json`).

- **Scorer.** da4ml 0.6.0 turns the netlist into a 7-stage Verilog pipeline, 8 clock cycles from input to score, behind a wrapper that takes 25 lanes of 16 bits (the integer reference's own representation). The pipeline was cut for a 2.78 ns (360 MHz) clock; only synthesis can say whether it meets it.
- **trigger_top.** Hand-written SystemVerilog: threshold register, comparator, and per-lumisection counters. The valid bit, the lumisection strobe and the CMS lumisection number travel through delay lines as long as the scorer, so every event is counted in the lumisection it arrived in. A threshold written to `THRESHOLD_NEXT` takes effect at the next lumisection boundary, and `LS_THRESHOLD` reports the threshold in force for the lumisection just closed. The register map is in [registers.md](registers.md).

| Check | Result |
|---|---|
| Verilator `--lint-only -Wall`, `trigger_top` with the generated scorer | clean (da4ml's files waive `UNUSEDSIGNAL` for bits they leave unused on purpose) |
| Scorer against the integer reference, every evaluation event (F6 gate) | 5,108,498 events, 0 mismatches |
| `trigger_top` against a randomized C++ reference model (CI) | 160,085 events, 1,646 lumisections, 167,350 checks, 0 failures |
| Same testbench against two planted bugs (`>` for `>=`; threshold never applied) | 202 and 57,080 failures: both caught |
| Yosys 0.33 `synth_xilinx -family xcup`, `trigger_top` | 2,853 LUTs, 2,193 flip-flops, 220 SRL16E, 26 DSP48E2, 725 carry cells |

The Yosys numbers are logic size without placement and routing; official utilization and timing on a named part are W5.

### Results paragraph

The scorer da4ml generated equals the integer reference on all 5,108,498 events, so the chain from HGQ2 training to Verilog is exact. Its latency is 8 clock cycles, 22.2 ns at the 2.78 ns clock it was pipelined for; whether that clock closes on a real part needs vendor synthesis (W5). Yosys estimates 2,853 LUTs, 2,193 flip-flops and 26 DSP slices for the whole `trigger_top`, without placement or routing. The linear output layer costs about 20% more LUTs than the ReLU version it replaced (2,380), which had most of its outputs fixed at zero. A randomized testbench checks the hand-written part, meaning the counters, their latching and the threshold timing, against a C++ model on 160,085 events and 1,646 lumisections, and caught both planted bugs.

## W1 to W3: the closed loop

`make closed-loop` (scenarios: `e2e/full/`, script: `analysis/closed_loop.py`, numbers: `docs/figures/closed_loop.json`) and `make e2e` (scenarios: `e2e/scenarios/`).

The emulator replays every recorded lumisection of Run 283408 (2,336, 1,662,241 events) through the Verilated `trigger_top`, one lumisection every 25 ms of wall-clock time. The supervisor reads the counters over IPbus 2.0, updates the threshold every 31 closed lumisections (about 20,000 events, the paper's batch) or as soon as the rate is outside 90 to 110 kHz beyond doubt (ADR 0019), and records menus, IOVs, lumisections and alarms in PostgreSQL. A noisy calorimeter tower adds a 500 GeV jet to 2% of the events of lumisections 1200 to 1300. The first version of this burst used a 100 GeV jet in 20% of events, which turned out not to raise the rate at all (open question 7, ADR 0016).

![Closed loop](figures/closed_loop_run283408.png)

| Run 283408, 75 windows of 31 lumisections | Fixed menu | Supervisor |
|---|---|---|
| Mean window rate, outside the burst | 61.9 kHz | 88.1 kHz |
| First and last window | 255.1 and 16.8 kHz | 81.3 and 107.3 kHz |
| Windows in 90 to 110 kHz, outside the burst | 5.6% | 40.8% |
| RMS deviation from 100 kHz, outside the burst | 78.0 kHz | 28.9 kHz |
| Highest window in the burst | 878.6 kHz | 355.1 kHz |
| IOVs | 1 | 95 |
| Alarms; offline reconstruction of 1,000 random events | none; all match | none; all match |

Both runs start from the same threshold, calibrated on events 200,000 to 240,000 as in the paper. The first lumisections of the fill run at higher pileup, so the fixed menu begins at 255 kHz; the supervisor corrects it inside the first window. The supervisor's mean outside the burst is below the budget because it includes the recovery after the burst. Its fraction in band includes that recovery and the Poisson floor of about 56% (F3a).

**IOVs follow the hardware.** When the supervisor writes a threshold, a lumisection boundary can fall between its read and its write, so it cannot know from its own clock when the threshold took effect. It records the IOV when a closed lumisection's `LS_THRESHOLD` first shows the new value, so the IOV's first lumisection is the one the trigger reports.

**The end-to-end scenarios** run on a replay built from the committed fixture (events resampled into 400 lumisections with a falling pileup ramp), in CI:

| Scenario | Fault | Asserted on the conditions database |
|---|---|---|
| 1 nominal | none | mean of the last six windows within 25% of 100 kHz; IOVs only for real changes; 1,000 events reconstruct |
| 2 pileup ramp, fixed menu | controller gains zero | the rate falls by at least 30% from first to last window |
| 3 noise burst | 500 GeV jet in 2% of the events of lumisections 100 to 130; the supervisor updates at least every 15 lumisections | the burst's first window above 150 kHz; the threshold rises during the burst; the last three windows within 40% of the budget |
| 4 lost packets | 5% of requests and 5% of replies lost | resends happen (188 in one run) and no applied threshold disagrees with the record |
| 5 stale counters | the trigger stops latching | `stale_counters` alarm, safe state, safe threshold written (never below the one in force) |
| 6 emulator crash | the board dies and returns 30 lumisections later | an `ipbus_lost` or `trigger_reset` alarm (which one depends on how fast the board is back), `trigger_reset` and `recover` IOVs, a gap in the lumisections |
| 7 override out of bounds | an operator asks for 4,000,000 | rejected and recorded with its reason; an in-bounds override applied |
| 8 supervisor restart | killed and restarted 20 lumisections later | resumes from the database, no duplicate IOVs, a gap in the lumisections |

Every scenario also checks that IOVs strictly increase and never repeat a menu.

### Results paragraph

Every recorded lumisection of Run 283408 went through the trigger RTL, and the trigger's own counters are what the conditions database holds. Outside the noise burst the supervisor's windows deviate from the 100 kHz budget by 28.9 kHz RMS, against 78.0 kHz for the fixed threshold, which starts at 255.1 kHz and ends at 16.8 kHz as pileup falls. The noisy tower passes the fixed menu at up to 879 kHz for as long as it lasts. The supervisor raises the threshold from 79 to 417 MSE and is back near its budget by the third window of the burst. The way down is the weak point: the rate falls to almost nothing when the burst stops, and the first window above 90 kHz starts 253 lumisections later. Each step down is at most 500 score units, and with 1.6 accepts per lumisection it takes about eight lumisections to be sure that a silent trigger is not just unlucky. Study 4 shows that full-rate counting would shorten this to about 40 lumisections. The record is consistent with the hardware throughout: 95 IOVs, no alarms, and 1,000 randomly drawn events whose recorded menu equals the threshold the trigger applied. The eight fault scenarios pass, and the database records each fault in the way the design requires: a safe state for stale counters, a `trigger_reset` and `recover` for a crashed board, a gap and no duplicate IOVs for a restarted supervisor, a rejected override with its reason, and resends with no misapplied threshold for lost packets.

## W4: studies

DESIGN.md section 9 lists six studies. Study 1 is the reproduction (F3). Studies 3, 4 and 6 are below. Study 2 (quantization Pareto front) and study 5 (cost model from Vivado on XCKU5P) are not done: study 2 needs several trainings per bit budget, because one training says little when the seed alone moves efficiency by more than 40 points (F3b), and study 5 needs the Vivado run (W5).

### Study 3: how coarse the threshold can be

`make study-discretization` (script: `analysis/study_discretization.py`, numbers: `docs/figures/study_discretization.json`). Run 283408 is scored by the committed scorer spec, bit for bit what the RTL computes. The comparator then keeps only the score's upper 24 − b bits, so the threshold moves in steps of 2^b score units. The controller is simulated exactly as `control.Update` runs it (integer threshold, step round(Kp × error), slew limit), on the whole run's rate curve held fixed, so the only error left is the discretization's.

![Study 3](figures/study_discretization.png)

| Comparator bits | Step [MSE] | Rate jump at 100 kHz | Deadband | Integer threshold: error from the closed loop's start | Integer threshold: worst error over starts and step positions | Dithered: worst error | 3 × Kp: runs that oscillate |
|---|---|---|---|---|---|---|---|
| 24 (as built) | 0.04 | 0.27 kHz | ±0.10 kHz | 0.00 kHz | 0.00 kHz | 0.00 kHz | 100% |
| 20 | 0.64 | 2.7 kHz | ±1.6 kHz | +0.76 kHz | 1.6 kHz | 0.00 kHz | 85% |
| 18 | 2.56 | 11.1 kHz | ±6.4 kHz | −1.92 kHz | 6.3 kHz | 0.00 kHz | 94% |
| 17 | 5.12 | 22.1 kHz | ±12.8 kHz | +9.2 kHz | 12.3 kHz | 0.00 kHz | 96% |
| 16 | 10.24 | 37.9 kHz | ±25.7 kHz | +9.2 kHz | 25.5 kHz | 0.00 kHz | 86% |
| 14 | 40.96 | 134 kHz | ±103 kHz | −66.8 kHz | 91.7 kHz | 0.00 kHz | 62% |

Each width is simulated from the closed loop's starting threshold, then from 13 starting thresholds around the operating point combined with 8 positions of the comparator's steps relative to the target, which a different calibration or pileup would move. A run oscillates if its settled rate swings by more than 5 kHz.

For comparison, the counting noise of one update at 100 kHz is 14.2 kHz with the open-data batch (50 accepts) and 0.012 kHz with every bunch crossing counted over 31 lumisections.

The supervisor's integer controller does not chatter on a stepped threshold; it stalls. Once round(Kp × error) is zero the threshold stops moving, which leaves a deadband of ±2^b / (2 Kp) percentage points. Where inside the deadband it stops is set mostly by where the comparator's steps happen to fall relative to the target, so a single run understates the error: from the closed loop's start an 18-bit comparator stops 1.9 kHz from target, but over step positions the error reaches 6.3 kHz. The loop gain explains why the controller does not oscillate: Kp times the slope of the rate curve at the operating point is 0.85, below 1, so the threshold approaches its target from one side. At 3 × Kp the gain is 2.56, above the stability limit of 2, and 85% to 100% of runs oscillate by up to 131 to 143 kHz at 16 bits and wider. The runs that do not oscillate start close enough to the target that the first step rounds to zero. The Kp of 80 that reproduces the paper's figure is a factor of 2.3 below that limit on this run. Time dithering removes the discretization error down to 14 bits: the supervisor keeps a fractional threshold, and the trigger spends the matching share of lumisections on each neighbouring step. Without dithering, the worst-case error stays below the open-data counting noise of one update (14 kHz) down to 17 bits, and below 1 kHz only at 21 bits or more.

### Study 4: the update window

`make study-window` (script: `analysis/study_window.py`, numbers: `docs/figures/study_window.json`). The same scored run, with the closed loop's noise burst (a 500 GeV jet in 2% of the events of lumisections 1200 to 1300), is replayed with the supervisor's controller at windows of 31 down to 1 lumisection, in two counting regimes. With open data the controller counts the run's own events, about 640 per lumisection. With full-rate counting it sees the expected acceptance plus the Poisson noise of counting every bunch crossing, where the expected acceptance is estimated from the current lumisection and the 30 before it, never from later ones. A new threshold applies from the second lumisection after its window closes, as in the hardware. The quality measures use the expected rate of each lumisection at the threshold in force, estimated from the 31 lumisections around it. The drift measures leave out the first 100 lumisections and the burst with the 200 lumisections after it.

![Study 4](figures/study_window.png)

| Window [LS] | Open data: RMS from 100 kHz | Open data: burst LS above 110 kHz | Open data: back in band after the burst | Full rate: RMS from 100 kHz | Full rate: mean offset | Full rate: burst LS above 110 kHz | Full rate: back in band after the burst |
|---|---|---|---|---|---|---|---|
| 31, no early action (before) | 24.8 kHz | 101 | 366 LS | 25.1 kHz | −12.6 kHz | 101 | 366 LS |
| **31 (deployed)** | 16.5 kHz | 23 | 229 LS | 15.5 kHz | −3.7 kHz | 18 | 40 LS |
| 16 | 17.8 kHz | 25 | 176 LS | 15.0 kHz | −3.2 kHz | 18 | 40 LS |
| 8 | 20.9 kHz | 43 | 143 LS | 15.0 kHz | −2.5 kHz | 18 | 38 LS |
| 4 | 31.6 kHz | 41 | 100 LS | 14.8 kHz | −2.3 kHz | 18 | 38 LS |
| 2 | 49.1 kHz | 45 | 71 LS | 14.6 kHz | −2.2 kHz | 18 | 38 LS |
| 1 | 66.6 kHz | 37 | 40 LS | 14.4 kHz | −1.9 kHz | 19 | 39 LS |

The simulated controller follows the supervisor's rules: it acts before a window is full when the accepts are too many or too few to be a fluctuation of a rate inside 90 to 110 kHz (ADR 0019), it does not update while a change is still waiting to take effect, and each window starts when the new threshold does, so no update mixes two thresholds. Even a one-lumisection window therefore updates at most every three lumisections.

**Acting early is worth more than a shorter window.** The supervisor used to wait for 31 lumisections whatever happened. The noise burst then stayed over budget for all of its 101 lumisections, because each window's step is capped at 1000 score units and the tower's jets score about 10,000. Acting as soon as the count is conclusive cuts that to 23 lumisections with the open data's few accepts, and to 18 with full-rate counting. The recovery after the burst drops from 366 lumisections to 229 and 40.

With early action and full-rate counting, the window length stops mattering: every window from 31 to 1 gives 18 or 19 lumisections over budget and a recovery of 38 to 40. What is left is the slew limit of 1000 units per step, at most one step every three lumisections. With open-data counting, short windows make the controller chase counting noise. At 100 kHz a lumisection holds 1.6 accepts, and a one-lumisection window gives 66.6 kHz RMS. Thirty-one lumisections is the best choice there.

The RMS on the drift stays near 15 kHz for full-rate counting at every window. Most of it is the sampling noise of the rate estimates themselves, which come from about 20,000 open-data events each; it is not a control error that a faster loop could remove.

Two earlier versions of this study were wrong, and the table above replaces them. The first let the controller see an estimate pooled from 15 lumisections ahead, which made short windows appear to halve the drift error. The second let it update while a change was still waiting, which made one-lumisection windows ring. The first version of early action answered only rates that were too high; the threshold then climbed fast and came down at the old pace, and the recovery took over 600 lumisections. The rule now works in both directions.

### Study 6: the rate budget under faults

`make study-faults` (script: `analysis/fault_tolerance.py`, numbers: `docs/figures/fault_tolerance.json`) reads the reports of `make e2e`. Every scenario replays the same 400-lumisection synthetic stream, so their windows of 31 lumisections can be compared directly. The first window is the start-up transient (about 150 to 160 kHz in every scenario) and is left out of the highest window.

![Study 6](figures/fault_tolerance.png)

| Scenario | Windows within 110 kHz | Highest window after the first | Lumisections not recorded | What the database shows |
|---|---|---|---|---|
| 1 nominal | 9 of 12 | 119.2 kHz | 0 | 12 controller IOVs |
| 2 pileup ramp, fixed menu | 8 of 12 | 123.2 kHz | 0 | 1 IOV; the rate falls with pileup |
| 3 noise burst (15-lumisection window) | 9 of 12 | 507.0 kHz | 0 | 37 controller IOVs; the threshold rises in the burst |
| 4 lost packets | 9 of 12 | 115.1 kHz | 14 | 14 `missed_lumisections` alarms; no misapplied threshold |
| 5 stale counters | 5 of 6 | 105.0 kHz | 0 | `stale_counters` alarm; safe state |
| 6 emulator crash | 8 of 11 | 131.3 kHz | 33 | `trigger_reset` alarm (in other runs `ipbus_lost`); `trigger_reset` and `recover` IOVs |
| 7 override out of bounds | 8 of 9 | 92.9 kHz | 0 | one override rejected with its reason, one applied |
| 8 supervisor restart | 11 of 12 | 109.1 kHz | 21 | resumed from the database; no duplicate IOV |

No fault pushed the rate above the noise burst's own peak, and no fault led to a threshold in the trigger that the database does not record. The faults that cost data cost it as gaps, which the database shows: 33 lumisections while the board was down, 21 while the supervisor was down, and 14 under 5% packet loss. The packet-loss and restart counts vary from run to run, because packets are lost at random and processes restart on wall-clock time. Per-window rates here are noisy, because each window holds about 50 accepts at 100 kHz: the windows over 110 kHz in the nominal run after the first (at most 119 kHz) are within about two standard deviations of that noise.

## Open questions

Things the paper leaves ambiguous or that its code does differently from its text. Each needs either an answer from the authors or an explicit choice by us.

1. **Gains and error units.** The paper gives the PD form but no numeric gains and no unit for e. The code uses acceptance in percent, with Kp = 100 and Kd = 5 for HT. Kp = 100 GeV per percentage point means one extra passing event in a batch (0.005 percentage points) moves the threshold by 0.5 GeV.
2. **Events with NPV = 0 are removed.** 16.4% of run 283408 is dropped before anything else, and the paper doesn't mention it. A real L1 trigger sees those bunch crossings, so the "background rate" here is the rate among events with at least one good vertex.
3. **The first 10 batches are skipped**, about 2.2 h of the run (lumisections 1 to 336), and the fixed threshold is calibrated on batches 11 and 12, not on "the first few batches". Either choice changes the fixed menu's starting rate and therefore the size of its drift.
4. **The HT definition differs between data and simulation in the authors' code.** For data, HT is recomputed with the paper's §1 selection. For simulation (`process_h5_file_MC`), it is the stored `ht` column, which is not that sum (docs/data.md). The MC-background figures (Figs. 10 to 15) therefore use a different HT from the data figures. To check in F3b or later.
5. **Rate convention.** Rates are pass fraction × 40 MHz, as if every bunch crossing collided. With the 2016 filling scheme fewer than 3564 bunch slots collide, so a real L1 rate for the same pass fraction is lower. This is the paper's convention and we keep it for the reproduction.
6. **AD gains.** The authors' committed code uses Kp = 15, Kd = 0, with a comment "SH uses 80 for v2". Replaying their published scores, only Kp ≈ 80 reproduces Fig. 25b (see F3b). To confirm with the authors.
7. **Masked jets put a floor under the paper's score.** Masked jets have η = φ = −1, which a ReLU output can never produce, so in the paper's model every masked slot adds at least 2/25 = 0.08 to the score, whatever the model learns. An event with no selected jet scores at least 16/25 = 0.64; the published scores' minimum is 0.665. The deployed model's linear output can produce −1, so it has no such floor. A soft jet is still not anomalous to it: over Run 283408, the share of events above the 0.25% threshold becomes 0.11% with an added 50 GeV jet, 0.24% with 100 GeV, 2.4% with 200 GeV and 100% from 300 GeV (`make study-window`).
8. **Inputs are not normalised.** pT in GeV, NPV as a count, and shifted η and φ enter the MSE on their raw scales, so pT dominates the loss. This is also true of the deployed model. The code's docstring for this model mentions mean-centring, but the training inputs are not centred.
9. **The paper's latent-dimension study (Fig. 7) rests on one training per dimension.** The F3b seed scan finds the d = 2 recipe alone spreading from 45.8% to 88.3% tt̄ efficiency across nine seeds. A comparison between latent dimensions with one training each can be dominated by this spread. Any comparison between models needs several seeds per point. F5 traces the spread to the ReLU on the output layer; whether a linear output also settles the comparison between latent dimensions has not been tried.
10. **Tied jet pT.** Jets with equal pT are common (0.5 GeV steps). The authors sort with an unstable argsort, ratekeeper with a stable one, so tied jets can sit in a different order in the inputs.
11. **One hard jet was not anomalous to the ReLU model.** The first deployed model scored a single central 500 GeV jet below the trigger's threshold, as an ordinary high-HT event. The linear-output model scores it well above (`test_one_hard_jet_is_anomalous`, on the committed model). Open: how much of the published model's behaviour comes from outputs stuck at zero. ratekeeper has only its published scores to go by.
12. **A threshold cannot remove events whose score saturates.** A burst of events far above any sensible threshold drives the controller up step after step without lowering the rate. Real triggers veto such noise before the threshold (noise filters, masked channels); a rate safeguard of that kind is not modelled yet.
13. **IPbus 2.0 has one tracked client per target.** A second client that shares the target's packet sequence breaks the first one's. ratekeeper's supervisor is the tracked client; the e2e runner reads with packet ID 0, which the target executes untracked. More than one tracked client would need uHAL's ControlHub.
14. **Emulated time is compressed.** A lumisection lasts 25 to 30 ms of wall clock instead of 23.3 s. IPbus timeouts that are negligible in a real lumisection are not here: scenario 4 needs a 10 ms timeout, and the supervisor occasionally misses a lumisection there, which it reports as an alarm.
