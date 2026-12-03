# Data

## Event time: what the files contain

**Real data has per-event time; simulation does not.**

- **Real-data runs:** `data_Run_2016_283408_longest.h5` (run 283408) and `data_Run_2016_283876.h5` (run 283876) store `run`, `lumiBlock`, `orbit`, `bx` and `evt` for every event. Events are sorted by orbit, and `lumiBlock == (orbit >> 18) + 1` holds for every event. That is `ratekeeper.lhc.lumisection_of_orbit`. The event-time model for these runs can use real lumisections and orbit times instead of a synthetic clock.
- **Simulation and derived files:** `HToAATo4B`, `MinBias_1`, `MinBias_2`, `TT_1` and both `Trigger_food_*` files have no time information. They have NPV only (`PV_npvsGood` and two smeared copies, or `Npv`).

What the time model has to handle:

- **Sparse stream:** a median of 719 (run 283408) and 930 (run 283876) recorded events per lumisection, about 31 and 40 Hz over 23.3 s. This is the "sparse open-data" regime of study 4.
- **Gaps:** 15 lumisections are missing in run 283408 and 3 in run 283876 (212 to 214). The tables below list them.
- **No pileup at the start of run 283876:** every event in lumisections 1 to 20 has `PV_npvsGood == 0`, against 15% of events later in the run. A controller ordered or driven by NPV must treat these as missing, not as zero pileup.

## Source

| | |
|---|---|
| Record | Datasets for Self-Driving Trigger Study at L1 |
| DOI | [10.5281/zenodo.17399948](https://doi.org/10.5281/zenodo.17399948) (version v0; all versions: 10.5281/zenodo.17399947) |
| Creator, as listed on Zenodo | Emami, Shaghayegh (University of Michigan) |
| Published | January 2026 |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Underlying data | CMS 2016 Open Data |
| Paper | S. Emami et al., "Towards a Self-Driving Trigger at the LHC: Adaptive Response in Real Time", [arXiv:2601.08910](https://arxiv.org/abs/2601.08910) |

ratekeeper pins version v0 by its record id. A published Zenodo version never changes its files, and the fetcher refuses an API response whose DOI is not the one it asked for.

## Attribution

Every figure, table and derived file that uses this data credits it like this:

> Data: CMS 2016 Open Data, as released in "Datasets for Self-Driving Trigger Study at L1", S. Emami, Zenodo, 2026, doi:10.5281/zenodo.17399948, licensed under CC BY 4.0. Processed by ratekeeper; not a CMS result.

CC BY 4.0 asks for three things, and this is how ratekeeper meets them:

- **Credit**: the line above, and the paper citation wherever results are compared with it.
- **Licence link**: this page and [NOTICE](../NOTICE).
- **Indicate changes**: any derived file, such as the F2b test fixture, says how it was derived and that it stays under CC BY 4.0.

The full files are never committed or redistributed. `make data` fetches them from Zenodo.

## How to fetch

```bash
make data
```

This downloads about 1.49 GB into `data/`, which git ignores. The first run took about 8 minutes on a cloud VM. Then:

- **Verification**: each file's size and MD5 are checked against the values the Zenodo API publishes. A file only gets its final name after it passes.
- **Resume**: an interrupted download continues from its `.part` file using an HTTP range request.
- **Re-running**: every file on disk is re-hashed, and verified files are skipped. A corrupt or truncated file is deleted and fetched again. A run that finds everything intact downloads nothing, rewrites `data/MANIFEST.json` byte for byte, and takes a few seconds.

`data/MANIFEST.json` records, for each file: name, size in bytes, the Zenodo checksum, the SHA-256 computed locally (the conditions DB keys datasets by SHA-256; [DESIGN.md](DESIGN.md) section 11), the UTC time it was first verified, and its download URL. A file that is re-downloaded gets a new time.

The code is `ml/src/ratekeeper/data/` (`zenodo.py` reads the record, `fetch.py` downloads, `checksum.py` verifies, `manifest.py` writes the manifest). Its tests run without network access.

## Files

From the Zenodo API on 26 Nov 2026. `data/MANIFEST.json` is the authoritative list on any machine.

| File | Size (MB) | MD5 |
|---|---:|---|
| `HToAATo4B.h5` | 70.9 | `a6f1715c8131b0281d31f225d270552a` |
| `MinBias_1.h5` | 354.0 | `5995b5398bec101fcfb761f0d0714215` |
| `MinBias_2.h5` | 368.1 | `74a61c014e059d9c791c3b3f230cdbea` |
| `TT_1.h5` | 175.7 | `0c8bc9ab99d262b4a0256e86a4941509` |
| `Trigger_food_Data.h5` | 79.8 | `91c1c11564aafff4cd829063793becc9` |
| `Trigger_food_MC.h5` | 210.1 | `e738921e081738834319e16e8dd3dcad` |
| `data_Run_2016_283408_longest.h5` | 173.1 | `03f651934244b83f7aed77a374742aaa` |
| `data_Run_2016_283876.h5` | 55.4 | `9f13500aebf2573096ff385003d5e6b3` |

## Fixture

`tests/fixtures/` holds a seeded random subset of every file, 1.8 MB in total, and CI uses nothing else. Rows of equal-length datasets are selected together and kept in source order. `FIXTURE.json` records a value hash per dataset and a content hash per file; the test suite recomputes them. Content hash of the whole fixture: `sha256:62f586f0eb1e16fdac91bb5d1f4c11b2a901f4d4fa3121db034b4b4c75ec9faf`. See [tests/fixtures/README.md](../tests/fixtures/README.md).

## Provenance hashes

Each file's provenance hash is the content hash of `{"kind": "dataset_file", "doi", "file", "size_bytes", "sha256"}`: SHA-256 over its RFC 8785 canonical JSON (`ml/src/ratekeeper/provenance/`). `data/MANIFEST.json` records it per file, and [tests/golden/provenance/dataset_files.json](../tests/golden/provenance/dataset_files.json) pins all eight for the Go and C++ implementations.

## What the files are

Checked against the full data, not assumed:

- **Jets:** up to eight jets per event (`j0` to `j7`), with absent slots stored as zeros. Every jet pT is a multiple of 0.5 GeV, and pT stops at 1023.5 GeV. That is consistent with Level-1 jets carrying a 10-bit pT field in 0.5 GeV steps, which is an interpretation. Jets are not stored in pT order: `j0Pt >= j1Pt >= ... >= j7Pt` holds for only 19% of events in run 283876.
- **HT:** the stored `ht` column is not the sum of the eight stored jets' pT for any simple cut tried. With no cut, it matches 30% of events; with pT > 30 GeV and |η| < 2.4, it matches 12%. The paper defines HT as the sum over jets with pT > 20 GeV and |η| < 2.5 (§1), and ratekeeper recomputes it that way (`ratekeeper.trigger.ht`).
- **`Trigger_food_MC.h5`:** the three simulated samples with their first event dropped. `aa_*` rows equal `HToAATo4B.h5[1:]`, `tt_*` equal `TT_1.h5[1:]` and `bkg_*` equal `MinBias_2.h5[1:]`. `*_Npv` is `PV_npvsGood_smr1`, `*_ht` is `ht`, and `*_njet` counts jets with pT > 0. `*_score02` is the anomaly score of the authors' d = 2 autoencoder (their scoring code names the column `score{d:02d}`): the mean squared reconstruction error over the 25 inputs. The data-file model was trained on run 283876, the MC-file model on simulated background.
- **`Trigger_food_Data.h5`:** run 283408 as the authors used it. `bkg_ht` and `bkg_Npv` equal, event for event, run 283408 with HT recomputed by the paper's definition, the 325,701 events with NPV = 0 removed, and the first remaining event dropped (checked by `make reproduce-ht`). `aa_*` and `tt_*` are simulated signal events matched to each data event by equal NPV; where no signal event has that NPV, the next higher one is used, which is why `aa_Npv` differs from `bkg_Npv` on 4 rows.

## Schema

Generated by `make inspect` from the full data; do not edit by hand. Statistics use all events. "Zero frac." is the fraction of exact zeros, which for jets means empty slots. `make inspect-fixture` prints the same tables for the fixture.

<!-- BEGIN GENERATED SCHEMA: make inspect -->

### `HToAATo4B.h5`

70.9 MB, 28 datasets, events: 1,102,413.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `PV_npvsGood` | 1,102,413 | int32 | blosc | 1 | 55 | 16.2046 | 5.65681 | 0.000 | 0 |
| `PV_npvsGood_smr1` | 1,102,413 | float32 | blosc | -1.13564 | 53.4993 | 16.1921 | 5.74612 | 0.000 | 0 |
| `PV_npvsGood_smr3` | 1,102,413 | float32 | blosc | -7.04752 | 57.3953 | 16.2052 | 6.38927 | 0.000 | 0 |
| `ht` | 1,102,413 | float32 | blosc | 0 | 4228.5 | 152.399 | 147.531 | 0.014 | 0 |
| `j0Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | 0.00292312 | 1.5536 | 0.014 | 0 |
| `j0Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 3.09801 | 1.84199 | 0.014 | 0 |
| `j0Pt` | 1,102,413 | float32 | blosc | 0 | 1023.5 | 62.7778 | 72.0781 | 0.014 | 0 |
| `j1Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | -0.000701828 | 1.56821 | 0.072 | 0 |
| `j1Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 2.92093 | 1.92739 | 0.072 | 0 |
| `j1Pt` | 1,102,413 | float32 | blosc | 0 | 1023.5 | 39.5446 | 42.6004 | 0.072 | 0 |
| `j2Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | 0.00978645 | 1.45146 | 0.198 | 0 |
| `j2Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 2.52529 | 2.05273 | 0.198 | 0 |
| `j2Pt` | 1,102,413 | float32 | blosc | 0 | 1023.5 | 22.342 | 22.2829 | 0.198 | 0 |
| `j3Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | -0.0068205 | 1.26585 | 0.375 | 0 |
| `j3Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 1.9641 | 2.09043 | 0.375 | 0 |
| `j3Pt` | 1,102,413 | float32 | blosc | 0 | 1023.5 | 12.923 | 15.0119 | 0.375 | 0 |
| `j4Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | 0.0103461 | 1.03725 | 0.560 | 0 |
| `j4Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 1.38542 | 1.97228 | 0.560 | 0 |
| `j4Pt` | 1,102,413 | float32 | blosc | 0 | 260.5 | 7.28645 | 10.6311 | 0.560 | 0 |
| `j5Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | -0.00221959 | 0.821093 | 0.717 | 0 |
| `j5Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 0.892103 | 1.71718 | 0.717 | 0 |
| `j5Pt` | 1,102,413 | float32 | blosc | 0 | 175.5 | 3.95387 | 7.59024 | 0.717 | 0 |
| `j6Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | 0.002633 | 0.614033 | 0.835 | 0 |
| `j6Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 0.517851 | 1.37944 | 0.835 | 0 |
| `j6Pt` | 1,102,413 | float32 | blosc | 0 | 117.5 | 2.00715 | 5.27477 | 0.835 | 0 |
| `j7Eta` | 1,102,413 | float32 | blosc | -5.06145 | 5.06145 | -0.00101142 | 0.438812 | 0.914 | 0 |
| `j7Phi` | 1,102,413 | float32 | blosc | 0 | 6.23955 | 0.270756 | 1.02952 | 0.914 | 0 |
| `j7Pt` | 1,102,413 | float32 | blosc | 0 | 86 | 0.941194 | 3.51735 | 0.914 | 0 |

### `MinBias_1.h5`

354.0 MB, 28 datasets, events: 9,417,500.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `PV_npvsGood` | 9,417,500 | int32 | blosc | 0 | 70 | 14.896 | 5.60369 | 0.000 | 0 |
| `PV_npvsGood_smr1` | 9,417,500 | float32 | blosc | -2.90222 | 69.9464 | 14.8948 | 5.69172 | 0.000 | 0 |
| `PV_npvsGood_smr3` | 9,417,500 | float32 | blosc | -10.7136 | 67.858 | 14.894 | 6.35512 | 0.000 | 0 |
| `ht` | 9,417,500 | float32 | blosc | 0 | 2261.5 | 28.3892 | 33.3667 | 0.261 | 0 |
| `j0Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | 0.00082137 | 1.2736 | 0.261 | 0 |
| `j0Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 2.32446 | 2.08513 | 0.261 | 0 |
| `j0Pt` | 9,417,500 | float32 | blosc | 0 | 1023.5 | 14.9273 | 13.1891 | 0.261 | 0 |
| `j1Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | -0.00060973 | 1.02703 | 0.533 | 0 |
| `j1Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 1.46743 | 1.99958 | 0.533 | 0 |
| `j1Pt` | 9,417,500 | float32 | blosc | 0 | 1023.5 | 7.13363 | 9.52559 | 0.533 | 0 |
| `j2Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | 0.0058389 | 0.758001 | 0.734 | 0 |
| `j2Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 0.837124 | 1.6755 | 0.734 | 0 |
| `j2Pt` | 9,417,500 | float32 | blosc | 0 | 282.5 | 3.4216 | 6.54721 | 0.734 | 0 |
| `j3Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | -0.00140186 | 0.55074 | 0.858 | 0 |
| `j3Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 0.445431 | 1.292 | 0.858 | 0 |
| `j3Pt` | 9,417,500 | float32 | blosc | 0 | 153 | 1.60868 | 4.47266 | 0.858 | 0 |
| `j4Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | 0.00242676 | 0.385293 | 0.929 | 0 |
| `j4Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 0.22392 | 0.942085 | 0.929 | 0 |
| `j4Pt` | 9,417,500 | float32 | blosc | 0 | 114.5 | 0.735431 | 2.98427 | 0.929 | 0 |
| `j5Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | -0.000179254 | 0.269214 | 0.966 | 0 |
| `j5Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 0.108411 | 0.665241 | 0.966 | 0 |
| `j5Pt` | 9,417,500 | float32 | blosc | 0 | 67.5 | 0.328113 | 1.95518 | 0.966 | 0 |
| `j6Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | 0.000481302 | 0.183233 | 0.984 | 0 |
| `j6Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 0.0504251 | 0.457147 | 0.984 | 0 |
| `j6Pt` | 9,417,500 | float32 | blosc | 0 | 57.5 | 0.14144 | 1.25653 | 0.984 | 0 |
| `j7Eta` | 9,417,500 | float32 | blosc | -5.06145 | 5.06145 | -4.4641e-05 | 0.122388 | 0.993 | 0 |
| `j7Phi` | 9,417,500 | float32 | blosc | 0 | 6.23955 | 0.0219918 | 0.302359 | 0.993 | 0 |
| `j7Pt` | 9,417,500 | float32 | blosc | 0 | 48 | 0.0584636 | 0.79092 | 0.993 | 0 |

### `MinBias_2.h5`

368.1 MB, 28 datasets, events: 9,794,100.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `PV_npvsGood` | 9,794,100 | int32 | blosc | 0 | 61 | 14.8953 | 5.60255 | 0.000 | 0 |
| `PV_npvsGood_smr1` | 9,794,100 | float32 | blosc | -2.87602 | 61.5661 | 14.8941 | 5.69094 | 0.000 | 0 |
| `PV_npvsGood_smr3` | 9,794,100 | float32 | blosc | -10.7136 | 58.5366 | 14.8944 | 6.35445 | 0.000 | 0 |
| `ht` | 9,794,100 | float32 | blosc | 0 | 2546 | 28.3878 | 33.3683 | 0.261 | 0 |
| `j0Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | 0.000334917 | 1.27248 | 0.261 | 0 |
| `j0Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 2.32603 | 2.08553 | 0.261 | 0 |
| `j0Pt` | 9,794,100 | float32 | blosc | 0 | 1023.5 | 14.9288 | 13.2039 | 0.261 | 0 |
| `j1Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | -0.000924967 | 1.02531 | 0.534 | 0 |
| `j1Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 1.46741 | 1.99997 | 0.534 | 0 |
| `j1Pt` | 9,794,100 | float32 | blosc | 0 | 1023.5 | 7.13294 | 9.54071 | 0.534 | 0 |
| `j2Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | 0.00552567 | 0.757678 | 0.734 | 0 |
| `j2Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 0.8369 | 1.67528 | 0.734 | 0 |
| `j2Pt` | 9,794,100 | float32 | blosc | 0 | 486.5 | 3.4204 | 6.54587 | 0.734 | 0 |
| `j3Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | -0.00141476 | 0.550925 | 0.858 | 0 |
| `j3Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 0.445511 | 1.29205 | 0.858 | 0 |
| `j3Pt` | 9,794,100 | float32 | blosc | 0 | 164 | 1.61022 | 4.47405 | 0.858 | 0 |
| `j4Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | 0.00236203 | 0.385417 | 0.929 | 0 |
| `j4Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 0.224375 | 0.94344 | 0.929 | 0 |
| `j4Pt` | 9,794,100 | float32 | blosc | 0 | 91.5 | 0.735909 | 2.98148 | 0.929 | 0 |
| `j5Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | -0.000249581 | 0.268426 | 0.966 | 0 |
| `j5Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 0.108291 | 0.665271 | 0.966 | 0 |
| `j5Pt` | 9,794,100 | float32 | blosc | 0 | 70.5 | 0.326429 | 1.94763 | 0.966 | 0 |
| `j6Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | 0.00043194 | 0.18283 | 0.984 | 0 |
| `j6Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 0.0500784 | 0.455708 | 0.984 | 0 |
| `j6Pt` | 9,794,100 | float32 | blosc | 0 | 59 | 0.140428 | 1.2514 | 0.984 | 0 |
| `j7Eta` | 9,794,100 | float32 | blosc | -5.06145 | 5.06145 | -0.000104649 | 0.121796 | 0.993 | 0 |
| `j7Phi` | 9,794,100 | float32 | blosc | 0 | 6.23955 | 0.0220605 | 0.303538 | 0.993 | 0 |
| `j7Pt` | 9,794,100 | float32 | blosc | 0 | 50 | 0.0582775 | 0.790525 | 0.993 | 0 |

### `TT_1.h5`

175.7 MB, 28 datasets, events: 2,234,000.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `PV_npvsGood` | 2,234,000 | int32 | blosc | 1 | 63 | 16.0192 | 5.65893 | 0.000 | 0 |
| `PV_npvsGood_smr1` | 2,234,000 | float32 | blosc | -1.91672 | 64.2426 | 16.02 | 5.74701 | 0.000 | 0 |
| `PV_npvsGood_smr3` | 2,234,000 | float32 | blosc | -7.73466 | 67.309 | 15.994 | 6.40386 | 0.000 | 0 |
| `ht` | 2,234,000 | float32 | blosc | 0 | 4451 | 441.926 | 224.165 | 0.000 | 0 |
| `j0Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | 0.00248155 | 1.25457 | 0.000 | 0 |
| `j0Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 3.1402 | 1.8148 | 0.000 | 0 |
| `j0Pt` | 2,234,000 | float32 | blosc | 0 | 1023.5 | 136.472 | 114.123 | 0.000 | 0 |
| `j1Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | 0.00450778 | 1.32445 | 0.000 | 0 |
| `j1Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 3.14407 | 1.81415 | 0.000 | 0 |
| `j1Pt` | 2,234,000 | float32 | blosc | 0 | 1023.5 | 96.0266 | 55.9181 | 0.000 | 0 |
| `j2Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | 0.00299313 | 1.38924 | 0.001 | 0 |
| `j2Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 3.13899 | 1.81689 | 0.001 | 0 |
| `j2Pt` | 2,234,000 | float32 | blosc | 0 | 1023.5 | 69.6639 | 31.0195 | 0.001 | 0 |
| `j3Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | -0.00142091 | 1.48444 | 0.010 | 0 |
| `j3Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 3.11203 | 1.83164 | 0.010 | 0 |
| `j3Pt` | 2,234,000 | float32 | blosc | 0 | 1023.5 | 51.7173 | 23.8295 | 0.010 | 0 |
| `j4Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | 0.0107252 | 1.53538 | 0.049 | 0 |
| `j4Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 2.9902 | 1.8953 | 0.049 | 0 |
| `j4Pt` | 2,234,000 | float32 | blosc | 0 | 440.5 | 36.4602 | 20.3893 | 0.049 | 0 |
| `j5Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | 0.000404594 | 1.50494 | 0.148 | 0 |
| `j5Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 2.67889 | 2.01341 | 0.148 | 0 |
| `j5Pt` | 2,234,000 | float32 | blosc | 0 | 283.5 | 24.1672 | 17.5616 | 0.148 | 0 |
| `j6Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | 0.00763693 | 1.31078 | 0.340 | 0 |
| `j6Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 2.07885 | 2.09672 | 0.340 | 0 |
| `j6Pt` | 2,234,000 | float32 | blosc | 0 | 195.5 | 14.1174 | 14.2809 | 0.340 | 0 |
| `j7Eta` | 2,234,000 | float32 | blosc | -5.06145 | 5.06145 | -0.00488421 | 1.0527 | 0.562 | 0 |
| `j7Phi` | 2,234,000 | float32 | blosc | 0 | 6.23955 | 1.379 | 1.96995 | 0.562 | 0 |
| `j7Pt` | 2,234,000 | float32 | blosc | 0 | 186 | 7.47836 | 10.7125 | 0.562 | 0 |

### `Trigger_food_Data.h5`

79.8 MB, 12 datasets, events: 1,662,241.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `aa_Npv` | 1,662,241 | float32 | none | 1 | 55 | 16.9293 | 6.01138 | 0.000 | 0 |
| `aa_ht` | 1,662,241 | float32 | none | 0 | 4228.5 | 116.086 | 142.902 | 0.115 | 0 |
| `aa_njet` | 1,662,241 | float32 | none | 0 | 8 | 2.20974 | 1.48297 | 0.115 | 0 |
| `aa_score02` | 1,662,241 | float32 | none | 0.664816 | 126653 | 186.188 | 1110.83 | 0.000 | 0 |
| `bkg_Npv` | 1,662,241 | float32 | none | 1 | 60 | 16.9293 | 6.0114 | 0.000 | 0 |
| `bkg_ht` | 1,662,241 | float32 | none | 0 | 1498.5 | 46.2856 | 40.6461 | 0.214 | 0 |
| `bkg_njet` | 1,662,241 | float32 | none | 0 | 8 | 1.60232 | 1.27505 | 0.214 | 0 |
| `bkg_score02` | 1,662,241 | float32 | none | 0.664816 | 5903.96 | 29.0543 | 41.3724 | 0.000 | 0 |
| `tt_Npv` | 1,662,241 | float32 | none | 1 | 63 | 16.9293 | 6.01144 | 0.000 | 0 |
| `tt_ht` | 1,662,241 | float32 | none | 0 | 4197 | 396.987 | 225.4 | 0.001 | 0 |
| `tt_njet` | 1,662,241 | float32 | none | 0 | 8 | 5.24645 | 1.45026 | 0.001 | 0 |
| `tt_score02` | 1,662,241 | float32 | none | 0.664816 | 126716 | 914.678 | 1965.2 | 0.000 | 0 |

### `Trigger_food_MC.h5`

210.1 MB, 12 datasets, events: 1,102,412, 2,233,999, 9,794,099.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `aa_Npv` | 1,102,412 | float32 | none | -1.13564 | 53.4993 | 16.1921 | 5.74613 | 0.000 | 0 |
| `aa_ht` | 1,102,412 | float32 | none | 0 | 4228.5 | 152.399 | 147.531 | 0.014 | 0 |
| `aa_njet` | 1,102,412 | float32 | none | 0 | 8 | 4.31603 | 2.01057 | 0.014 | 0 |
| `aa_score02` | 1,102,412 | float32 | none | 0.738726 | 91067.2 | 173.497 | 1071.07 | 0.000 | 0 |
| `bkg_Npv` | 9,794,099 | float32 | none | -2.87602 | 61.5661 | 14.8941 | 5.69094 | 0.000 | 0 |
| `bkg_ht` | 9,794,099 | float32 | none | 0 | 2546 | 28.3878 | 33.3683 | 0.261 | 0 |
| `bkg_njet` | 9,794,099 | float32 | none | 0 | 8 | 1.74199 | 1.66112 | 0.261 | 0 |
| `bkg_score02` | 9,794,099 | float32 | none | 0.736452 | 48164.9 | 9.77423 | 45.6617 | 0.000 | 0 |
| `tt_Npv` | 2,233,999 | float32 | none | -1.91672 | 64.2426 | 16.02 | 5.74701 | 0.000 | 0 |
| `tt_ht` | 2,233,999 | float32 | none | 0 | 4451 | 441.926 | 224.166 | 0.000 | 0 |
| `tt_njet` | 2,233,999 | float32 | none | 0 | 8 | 6.89038 | 1.23966 | 0.000 | 0 |
| `tt_score02` | 2,233,999 | float32 | none | 0.811839 | 91387.3 | 710.04 | 1855.97 | 0.000 | 0 |

### `data_Run_2016_283408_longest.h5`

173.1 MB, 33 datasets, events: 1,987,943.

Per-event time: run 283408, lumisections 1 to 2541 (2526 present; missing: 28, 79, 2089-2097, 2535, 2538-2540). Events per lumisection: min 1, median 719, max 1031. Sorted by orbit: yes. `lumiBlock == lumisection_of_orbit(orbit)` for 100% of events. Bunch crossing range 1 to 3564.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `PV_npvsGood` | 1,987,943 | int32 | blosc | 0 | 60 | 14.1556 | 8.33543 | 0.164 | 0 |
| `PV_npvsGood_smr1` | 1,987,943 | float32 | blosc | -4.25716 | 58.7812 | 14.1551 | 8.39618 | 0.000 | 0 |
| `PV_npvsGood_smr3` | 1,987,943 | float32 | blosc | -13.2976 | 62.491 | 14.1608 | 8.85872 | 0.000 | 0 |
| `bx` | 1,987,943 | int32 | blosc | 1 | 3564 | 1245.54 | 1134.97 | 0.000 | 0 |
| `evt` | 1,987,943 | uint64 | blosc | 7174 | 4.3496e+09 | 2.2316e+09 | 1.20019e+09 | 0.000 | 0 |
| `ht` | 1,987,943 | float32 | blosc | 0 | 1669 | 140.43 | 102.068 | 0.068 | 0 |
| `j0Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.00896491 | 1.29343 | 0.068 | 0 |
| `j0Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 2.8575 | 1.92214 | 0.068 | 0 |
| `j0Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 19.0348 | 11.7334 | 0.068 | 0 |
| `j1Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.025537 | 1.30664 | 0.104 | 0 |
| `j1Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 2.75723 | 1.96068 | 0.104 | 0 |
| `j1Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 15.4312 | 10.2378 | 0.104 | 0 |
| `j2Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.0074338 | 1.28492 | 0.137 | 0 |
| `j2Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 2.66296 | 1.99387 | 0.137 | 0 |
| `j2Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 14.0902 | 10.1301 | 0.137 | 0 |
| `j3Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.0104849 | 1.24812 | 0.180 | 0 |
| `j3Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 2.52887 | 2.02797 | 0.180 | 0 |
| `j3Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 13.236 | 10.604 | 0.180 | 0 |
| `j4Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.010114 | 1.20661 | 0.237 | 0 |
| `j4Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 2.35332 | 2.05966 | 0.237 | 0 |
| `j4Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 12.2496 | 10.7588 | 0.237 | 0 |
| `j5Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.0100805 | 1.15019 | 0.306 | 0 |
| `j5Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 2.14089 | 2.07631 | 0.306 | 0 |
| `j5Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 11.0913 | 10.777 | 0.306 | 0 |
| `j6Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.00891702 | 1.09071 | 0.382 | 0 |
| `j6Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 1.90481 | 2.0698 | 0.382 | 0 |
| `j6Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 9.82372 | 10.7269 | 0.382 | 0 |
| `j7Eta` | 1,987,943 | float32 | blosc | -4.97419 | 4.97419 | 0.00696253 | 1.01946 | 0.461 | 0 |
| `j7Phi` | 1,987,943 | float32 | blosc | 0 | 6.23955 | 1.66386 | 2.03599 | 0.461 | 0 |
| `j7Pt` | 1,987,943 | float32 | blosc | 0 | 1023.5 | 8.51141 | 10.481 | 0.461 | 0 |
| `lumiBlock` | 1,987,943 | int32 | blosc | 1 | 2541 | 1304.57 | 697.244 | 0.000 | 0 |
| `orbit` | 1,987,943 | int32 | blosc | 1096 | 6.66004e+08 | 3.41855e+08 | 1.82778e+08 | 0.000 | 0 |
| `run` | 1,987,943 | int32 | blosc | 283408 | 283408 | 283408 | 0 | 0.000 | 0 |

### `data_Run_2016_283876.h5`

55.4 MB, 33 datasets, events: 664,475.

Per-event time: run 283876, lumisections 1 to 724 (721 present; missing: 212-214). Events per lumisection: min 97, median 930, max 1034. Sorted by orbit: yes. `lumiBlock == lumisection_of_orbit(orbit)` for 100% of events. Bunch crossing range 1 to 3564.

| Dataset | Shape | dtype | Filter | Min | Max | Mean | Std | Zero frac. | Non-finite |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `PV_npvsGood` | 664,475 | int32 | blosc | 0 | 63 | 17.5666 | 9.39594 | 0.173 | 0 |
| `PV_npvsGood_smr1` | 664,475 | float32 | blosc | -4.52129 | 62.9807 | 17.5624 | 9.45264 | 0.000 | 0 |
| `PV_npvsGood_smr3` | 664,475 | float32 | blosc | -12.0901 | 62.5283 | 17.5732 | 9.86133 | 0.000 | 0 |
| `bx` | 664,475 | int32 | blosc | 1 | 3564 | 1316.87 | 1127.38 | 0.000 | 0 |
| `evt` | 664,475 | uint64 | blosc | 75 | 1.17598e+09 | 5.41441e+08 | 3.55576e+08 | 0.000 | 0 |
| `ht` | 664,475 | float32 | blosc | 0 | 1702 | 197.075 | 127.116 | 0.117 | 0 |
| `j0Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.00984342 | 1.35251 | 0.117 | 0 |
| `j0Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.70449 | 1.98044 | 0.117 | 0 |
| `j0Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 20.1704 | 13.1454 | 0.117 | 0 |
| `j1Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.0367737 | 1.37723 | 0.142 | 0 |
| `j1Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.64215 | 2.00035 | 0.142 | 0 |
| `j1Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 15.9539 | 10.8991 | 0.142 | 0 |
| `j2Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.00912051 | 1.37124 | 0.153 | 0 |
| `j2Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.60776 | 2.0091 | 0.153 | 0 |
| `j2Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 14.574 | 10.6756 | 0.153 | 0 |
| `j3Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.0160333 | 1.35885 | 0.163 | 0 |
| `j3Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.58334 | 2.01589 | 0.163 | 0 |
| `j3Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 14.2317 | 10.9909 | 0.163 | 0 |
| `j4Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.0131698 | 1.34907 | 0.176 | 0 |
| `j4Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.54125 | 2.02567 | 0.176 | 0 |
| `j4Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 14.0179 | 11.1101 | 0.176 | 0 |
| `j5Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.0132946 | 1.3251 | 0.195 | 0 |
| `j5Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.48267 | 2.04071 | 0.195 | 0 |
| `j5Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 13.6331 | 11.2876 | 0.195 | 0 |
| `j6Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.0140182 | 1.29876 | 0.222 | 0 |
| `j6Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.39993 | 2.05434 | 0.222 | 0 |
| `j6Pt` | 664,475 | float32 | blosc | 0 | 1023.5 | 13.114 | 11.1961 | 0.222 | 0 |
| `j7Eta` | 664,475 | float32 | blosc | -4.97419 | 4.97419 | 0.0115114 | 1.25952 | 0.257 | 0 |
| `j7Phi` | 664,475 | float32 | blosc | 0 | 6.23955 | 2.29259 | 2.06606 | 0.257 | 0 |
| `j7Pt` | 664,475 | float32 | blosc | 0 | 239 | 12.4129 | 11.1015 | 0.257 | 0 |
| `lumiBlock` | 664,475 | int32 | blosc | 1 | 724 | 363.507 | 209.013 | 0.000 | 0 |
| `orbit` | 664,475 | int32 | blosc | 411 | 1.89669e+08 | 9.51602e+07 | 5.47916e+07 | 0.000 | 0 |
| `run` | 664,475 | int32 | blosc | 283876 | 283876 | 283876 | 0 | 0.000 | 0 |

<!-- END GENERATED SCHEMA -->

## Open questions

Answered in F3a and F3b and moved to "What the files are": how `Trigger_food_Data.h5` was built, how HT is defined, and what `score02` is. Open questions about the paper itself are in [RESULTS.md](RESULTS.md).

- Which CMS Open Data records (opendata.cern.ch) the samples were derived from. Those records have their own DOIs and terms of use, and the attribution should cite them too. The Zenodo record does not list them; check the paper and the file metadata in F2b.
- What the two smeared NPV columns (`PV_npvsGood_smr1`, `PV_npvsGood_smr3`) model, and why `Trigger_food_MC.h5` uses `smr1`. Check against the paper.
- Why `Trigger_food_MC.h5` drops the first event of each sample. It is harmless for rates but matters for any event-by-event comparison.
