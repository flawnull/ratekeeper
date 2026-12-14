"""The register map in the RTL and in the docs against tests/golden/registers.json.

The C++ and Go copies have their own tests; the C++ one also checks access
and reset values on the Verilated trigger. The RTL, the Markdown table and
the uHAL address table cannot read JSON, so they are checked from here.
"""

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN = REPO_ROOT / "tests" / "golden" / "registers.json"
TRIGGER_TOP = REPO_ROOT / "rtl" / "src" / "trigger_top.sv"
DOC = REPO_ROOT / "docs" / "registers.md"


@pytest.fixture(scope="module")
def golden() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(GOLDEN.read_text())
    return data


def test_rtl_addresses_match_golden(golden: dict[str, Any]) -> None:
    text = TRIGGER_TOP.read_text()
    rtl = {
        name: int(value, 16)
        for name, value in re.findall(
            r"localparam\s+logic\s+\[7:0\]\s+ADDR_(\w+)\s*=\s*8'h([0-9A-Fa-f]+)\s*;", text
        )
    }
    assert rtl == {r["name"]: r["address"] for r in golden["registers"]}
    width = re.search(r"input\s+logic\s+\[\s*(\d+):0\]\s+bus_addr", text)
    assert width is not None
    assert int(width.group(1)) + 1 == golden["bus_address_bits"]


def test_rtl_constants_match_golden(golden: dict[str, Any]) -> None:
    text = TRIGGER_TOP.read_text()

    def word(name: str) -> int:
        pattern = rf"localparam\s+logic\s+\[31:0\]\s+{name}\s*=\s*32'h([0-9A-Fa-f_]+)\s*;"
        m = re.search(pattern, text)
        assert m is not None, name
        return int(m.group(1).replace("_", ""), 16)

    assert word("MAGIC") == golden["magic"]
    assert golden["magic"].to_bytes(4, "big").decode() == golden["magic_ascii"]
    assert word("VERSION") == golden["version"]


def test_rtl_writable_registers_match_golden(golden: dict[str, Any]) -> None:
    text = TRIGGER_TOP.read_text()
    m = re.search(r"write_ok\s*=\s*([^;]+);", text)
    assert m is not None
    writable = set(re.findall(r"ADDR_(\w+)", m.group(1)))
    assert writable == {r["name"] for r in golden["registers"] if r["access"] == "RW"}


def test_doc_table_matches_golden(golden: dict[str, Any]) -> None:
    row = r"^\| (0x[0-9A-F]{2}) \| `(\w+)` \| (RO|RW) \|"
    rows = re.findall(row, DOC.read_text(), re.MULTILINE)
    assert [(int(a, 16), n, acc) for a, n, acc in rows] == [
        (r["address"], r["name"], r["access"]) for r in golden["registers"]
    ]


ADDRESS_TABLE = REPO_ROOT / "address_table" / "trigger_top.xml"


def test_uhal_address_table_matches_golden(golden: dict[str, Any]) -> None:
    top = ET.parse(ADDRESS_TABLE).getroot()
    nodes = [(int(n.get("address", ""), 16), n.get("id"), n.get("permission")) for n in top]
    permission = {"RO": "r", "RW": "rw"}
    assert nodes == [
        (r["address"], r["name"], permission[r["access"]]) for r in golden["registers"]
    ]
