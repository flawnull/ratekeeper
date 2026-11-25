import json
import math
import re
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ratekeeper import lhc

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN = REPO_ROOT / "tests" / "golden" / "lhc_constants.json"
SV_PACKAGE = REPO_ROOT / "rtl" / "src" / "lhc_pkg.sv"
REL_TOL = 1e-12


@pytest.fixture(scope="module")
def golden() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(GOLDEN.read_text())
    return data


def test_integer_constants_match_golden(golden: dict[str, Any]) -> None:
    assert lhc.BX_PER_ORBIT == golden["bx_per_orbit"]
    assert lhc.ORBITS_PER_LS_LOG2 == golden["orbits_per_ls_log2"]
    assert lhc.ORBITS_PER_LS == golden["orbits_per_ls"]
    assert lhc.BX_PER_LS == golden["bx_per_ls"]


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("BUNCH_CLOCK_HZ", "bunch_clock_hz"),
        ("BX_PERIOD_NS", "bx_period_ns"),
        ("ORBIT_HZ", "orbit_hz"),
        ("LS_DURATION_S", "ls_duration_s"),
    ],
)
def test_derived_constants_match_golden(golden: dict[str, Any], name: str, key: str) -> None:
    assert math.isclose(getattr(lhc, name), golden[key], rel_tol=REL_TOL)


def test_lumisection_of_orbit_matches_golden(golden: dict[str, Any]) -> None:
    for case in golden["lumisection_of_orbit"]:
        assert lhc.lumisection_of_orbit(case["orbit_index"]) == case["ls"]


def test_lumisection_of_orbit_rejects_negative() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        lhc.lumisection_of_orbit(-1)


@given(st.integers(min_value=0, max_value=2**40))
def test_each_lumisection_holds_exactly_orbits_per_ls(orbit_index: int) -> None:
    ls = lhc.lumisection_of_orbit(orbit_index)
    first_orbit = (ls - 1) * lhc.ORBITS_PER_LS
    assert first_orbit <= orbit_index < first_orbit + lhc.ORBITS_PER_LS


def test_systemverilog_package_matches_golden(golden: dict[str, Any]) -> None:
    # The RTL cannot read JSON, so check its literal parameters from here.
    text = SV_PACKAGE.read_text()
    params = {
        name: int(value)
        for name, value in re.findall(r"localparam\s+int\s+unsigned\s+(\w+)\s*=\s*(\d+)\s*;", text)
    }
    assert params["BX_PER_ORBIT"] == golden["bx_per_orbit"]
    assert params["ORBITS_PER_LS_LOG2"] == golden["orbits_per_ls_log2"]
