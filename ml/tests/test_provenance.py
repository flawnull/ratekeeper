import hashlib
import json
import struct
from pathlib import Path
from typing import Any

import pytest
import rfc8785
from hypothesis import given
from hypothesis import strategies as st

from ratekeeper.provenance import (
    CanonicalizationError,
    canonicalize,
    canonicalize_json_text,
    content_hash,
    dataset_file_description,
    parse_json,
)
from ratekeeper.provenance.jcs import MAX_SAFE_INTEGER

GOLDEN = Path(__file__).resolve().parents[2] / "tests" / "golden" / "provenance"


def cases(name: str) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads((GOLDEN / name).read_text())["cases"]
    assert data, f"{name} has no cases"
    return data


# ------------------------------------------------------------------ golden vectors


@pytest.mark.parametrize("case", cases("numbers.json"), ids=lambda c: c["ieee_hex"])
def test_rfc8785_appendix_b_numbers(case: dict[str, Any]) -> None:
    (x,) = struct.unpack(">d", bytes.fromhex(case["ieee_hex"]))
    assert canonicalize(x).decode() == case["canonical"]


@pytest.mark.parametrize("case", cases("canonical.json"), ids=lambda c: c["name"])
def test_golden_canonical_form(case: dict[str, Any]) -> None:
    canonical = canonicalize_json_text(case["input_json"])
    assert canonical.decode() == case["canonical"]
    assert hashlib.sha256(canonical).hexdigest() == case["sha256"]


@pytest.mark.parametrize("case", cases("invalid.json"), ids=lambda c: c["name"])
def test_golden_invalid_inputs_are_rejected(case: dict[str, Any]) -> None:
    with pytest.raises(CanonicalizationError):
        canonicalize_json_text(case["input_json"])


@pytest.mark.parametrize(
    "case", cases("dataset_files.json"), ids=lambda c: c["description"]["file"]
)
def test_golden_dataset_file_hashes(case: dict[str, Any]) -> None:
    d = case["description"]
    rebuilt = dataset_file_description(d["doi"], d["file"], d["size_bytes"], d["sha256"])
    assert rebuilt == d
    assert canonicalize(rebuilt).decode() == case["canonical"]
    assert content_hash(rebuilt) == case["content_hash"]


# ------------------------------------------------------------------ properties

# I-JSON values: no lone surrogates, finite doubles, integers exact as doubles.
ijson_text = st.text(st.characters(exclude_categories=["Cs"]))
ijson = st.recursive(
    st.none()
    | st.booleans()
    | st.integers(min_value=-MAX_SAFE_INTEGER, max_value=MAX_SAFE_INTEGER)
    | st.floats(allow_nan=False, allow_infinity=False)
    | ijson_text,
    lambda children: (
        st.lists(children, max_size=5) | st.dictionaries(ijson_text, children, max_size=5)
    ),
    max_leaves=25,
)


@given(ijson)
def test_matches_independent_implementation(value: object) -> None:
    # rfc8785 (Trail of Bits) is a dev-only oracle; ratekeeper never imports it.
    assert canonicalize(value) == rfc8785.dumps(value)  # type: ignore[arg-type]


@given(ijson)
def test_canonical_form_is_a_fixed_point(value: object) -> None:
    once = canonicalize(value)
    assert canonicalize(parse_json(once.decode())) == once


@given(st.dictionaries(ijson_text, st.integers(min_value=0, max_value=9), min_size=2, max_size=8))
def test_hash_ignores_member_order(d: dict[str, int]) -> None:
    reordered = dict(reversed(list(d.items())))
    assert content_hash(reordered) == content_hash(d)


# ------------------------------------------------------------------ rejections


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), -float("inf"), b"bytes", {1: "int key"}, {"a": {1.5}}],
    ids=["nan", "inf", "-inf", "bytes", "int_key", "set"],
)
def test_rejects_non_json_values(value: object) -> None:
    with pytest.raises(CanonicalizationError):
        canonicalize(value)


def test_rejects_numpy_scalars() -> None:
    np = pytest.importorskip("numpy")
    with pytest.raises(CanonicalizationError, match="not a JSON type"):
        canonicalize({"n": np.int64(3)})


def test_python_ints_beyond_2_53_are_rejected_not_rounded() -> None:
    with pytest.raises(CanonicalizationError, match="not exactly representable"):
        canonicalize(2**53)
    assert canonicalize(2**53 - 1) == b"9007199254740991"


def test_json_text_constants_are_rejected() -> None:
    with pytest.raises(CanonicalizationError):
        parse_json("[NaN]")


def test_content_hash_format() -> None:
    h = content_hash({"kind": "test"})
    assert h.startswith("sha256:")
    assert len(h) == len("sha256:") + 64


def test_kind_separates_artifact_types() -> None:
    d = dataset_file_description("10.5281/zenodo.1", "f.h5", 1, "0" * 64)
    assert isinstance(d, dict)
    other = {**d, "kind": "model"}
    assert content_hash(d) != content_hash(other)
