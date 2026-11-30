# Test fixture

A small, seeded subsample of every file of Zenodo record [10.5281/zenodo.17399948](https://doi.org/10.5281/zenodo.17399948). CI runs every data-dependent test on these files and never downloads the full 1.5 GB.

- **What changed from the source:** each file keeps every dataset with the same name and dtype, but only a random subset of rows: 6,000 per real-data run, 4,000 for `Trigger_food_Data.h5`, 2,000 per group elsewhere. Rows of equal-length datasets in one file are selected together and kept in source order, so the real-data runs stay time-ordered. Files are rewritten with gzip compression instead of Blosc, so reading them needs no HDF5 plugin.
- **Rebuild:** `make fixture`, after `make data`. Selection is seeded (`FIXTURE_SEED` in `ml/src/ratekeeper/data/fixture.py`), so a rebuild reproduces the same values and the same `FIXTURE.json`.
- **Integrity:** `FIXTURE.json` lists the SHA-256 of every dataset's values and a content hash per file and for the whole fixture. The test suite recomputes them from the files.
- **Licence:** derived from CMS 2016 Open Data as released on Zenodo under CC BY 4.0; these files remain under CC BY 4.0. Not a CMS result. See [docs/data.md](../../docs/data.md).
