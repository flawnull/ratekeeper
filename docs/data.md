# Data

## Source

| | |
|---|---|
| Record | Datasets for Self-Driving Trigger Study at L1 |
| DOI | [10.5281/zenodo.17399948](https://doi.org/10.5281/zenodo.17399948) (version v0; all versions: 10.5281/zenodo.17399947) |
| Creator, as listed on Zenodo | Emami, Shaghayegh (University of Michigan) |
| Published | January 2026 |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Underlying data | CMS 2016 Open Data |
| Paper | "Towards a Self-Driving Trigger at the LHC", [arXiv:2601.08910](https://arxiv.org/abs/2601.08910) |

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

The schema of every file (keys, shapes, dtypes, event counts, and whether per-event run and lumisection numbers exist) is added in F2b.

## Open questions

- Which CMS Open Data records (opendata.cern.ch) the samples were derived from. Those records have their own DOIs and terms of use, and the attribution should cite them too. The Zenodo record does not list them; check the paper and the file metadata in F2b.
- What "Trigger_food" means in the file names (presumably the training samples), and how `Trigger_food_Data.h5` relates to the two `data_Run_2016_*` files. Check against the paper in F2b.
