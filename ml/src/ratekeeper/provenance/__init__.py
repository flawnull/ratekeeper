"""Content hashes for every artifact: datasets, models, RTL builds and menus.

A content hash is ``sha256:<hex>`` of the RFC 8785 (JCS) canonical JSON of a
description of the artifact. The same rule is implemented in Go and C++ and
checked against tests/golden/provenance/.
"""

from ratekeeper.provenance.hashing import content_hash, dataset_file_description
from ratekeeper.provenance.jcs import (
    CanonicalizationError,
    canonicalize,
    canonicalize_json_text,
    parse_json,
)

__all__ = [
    "CanonicalizationError",
    "canonicalize",
    "canonicalize_json_text",
    "content_hash",
    "dataset_file_description",
    "parse_json",
]
