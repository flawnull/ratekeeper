"""Content hashes: ``sha256:`` + SHA-256 of the canonical JSON."""

import hashlib
from typing import Final

from ratekeeper.provenance.jcs import JSONValue, canonicalize

HASH_PREFIX: Final = "sha256:"


def content_hash(description: object) -> str:
    """Hash a JSON description of an artifact."""
    return HASH_PREFIX + hashlib.sha256(canonicalize(description)).hexdigest()


def dataset_file_description(doi: str, file: str, size_bytes: int, sha256: str) -> JSONValue:
    """Describe one dataset file by what it contains, not where or when it was fetched.

    ``kind`` keeps descriptions of different artifact types from colliding.
    """
    return {
        "kind": "dataset_file",
        "doi": doi,
        "file": file,
        "size_bytes": size_bytes,
        "sha256": sha256,
    }
