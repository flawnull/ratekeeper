"""File checksums in Zenodo's ``<algorithm>:<hex digest>`` form."""

import hashlib
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Final, Self

CHUNK_BYTES: Final = 1 << 20

# Digest lengths in hex characters, for the algorithms we accept.
_HEX_LENGTH: Final = {"md5": 32, "sha256": 64}


class ChecksumError(ValueError):
    """A checksum string is malformed or names an unsupported algorithm."""


@dataclass(frozen=True, slots=True)
class Checksum:
    """A digest and the algorithm that produced it."""

    algorithm: str
    hex_digest: str

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse ``"md5:9f13..."``, the format the Zenodo API returns."""
        algorithm, sep, hex_digest = text.partition(":")
        algorithm = algorithm.lower()
        hex_digest = hex_digest.lower()
        if not sep:
            msg = f"checksum {text!r} has no '<algorithm>:' prefix"
            raise ChecksumError(msg)
        if algorithm not in _HEX_LENGTH:
            msg = f"unsupported checksum algorithm {algorithm!r} in {text!r}"
            raise ChecksumError(msg)
        if len(hex_digest) != _HEX_LENGTH[algorithm] or any(
            c not in "0123456789abcdef" for c in hex_digest
        ):
            msg = f"checksum {text!r} is not a valid {algorithm} hex digest"
            raise ChecksumError(msg)
        return cls(algorithm, hex_digest)

    def __str__(self) -> str:
        """Return the ``<algorithm>:<hex digest>`` form."""
        return f"{self.algorithm}:{self.hex_digest}"


def file_digests(path: Path, algorithms: tuple[str, ...]) -> dict[str, str]:
    """Hash a file once, feeding every requested algorithm from the same read."""
    hashers = {name: hashlib.new(name) for name in algorithms}
    with path.open("rb") as f:
        while chunk := f.read(CHUNK_BYTES):
            for h in hashers.values():
                h.update(chunk)
    return {name: h.hexdigest() for name, h in hashers.items()}


class Verdict(Enum):
    """Outcome of checking a local file against its expected size and checksum."""

    OK = "ok"
    MISSING = "missing"
    WRONG_SIZE = "wrong_size"
    BAD_CHECKSUM = "bad_checksum"


@dataclass(frozen=True, slots=True)
class Verification:
    """A verdict, plus the SHA-256 of the file when it was hashed."""

    verdict: Verdict
    sha256: str | None = None


def verify_file(path: Path, expected: Checksum, size_bytes: int) -> Verification:
    """Check a file's size, then its checksum.

    The size check runs first because it is free and catches truncated
    downloads. SHA-256 is computed in the same pass: the conditions DB keys
    datasets by SHA-256 (docs/DESIGN.md, section 11), whatever Zenodo uses.
    """
    if not path.is_file():
        return Verification(Verdict.MISSING)
    if path.stat().st_size != size_bytes:
        return Verification(Verdict.WRONG_SIZE)
    algorithms = tuple(dict.fromkeys((expected.algorithm, "sha256")))
    digests = file_digests(path, algorithms)
    if digests[expected.algorithm] != expected.hex_digest:
        return Verification(Verdict.BAD_CHECKSUM)
    return Verification(Verdict.OK, sha256=digests["sha256"])
