# RTL test vectors

`qae_vectors.bin` holds, for every event of the committed fixture (`tests/fixtures/`) plus five hand-made edge events, the 25 quantized inputs of the anomaly-detection autoencoder and the score that the integer reference (`ratekeeper.models.quantized.integer_forward`) computes from `rtl/generated/qae_score/spec.json`.

`make test-rtl` checks the generated Verilog against it; `ml/tests/test_models_quantized.py` checks that the spec and the integer reference still produce it. `make rtl-export` rewrites it together with the Verilog. The format is described in `analysis/export_rtl.py`.

Licence: derived from the CMS 2016 Open Data samples of Zenodo record 10.5281/zenodo.17399948, so CC BY 4.0, like the fixture it comes from. Not a CMS result.
