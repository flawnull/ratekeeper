import hashlib
from pathlib import Path

import pytest

from ratekeeper.data.checksum import Checksum, ChecksumError, Verdict, file_digests, verify_file

CONTENT = b"lumisection" * 1000


def md5_of(data: bytes) -> Checksum:
    return Checksum("md5", hashlib.md5(data).hexdigest())


@pytest.fixture
def sample(tmp_path: Path) -> Path:
    path = tmp_path / "sample.h5"
    path.write_bytes(CONTENT)
    return path


def test_parse_zenodo_md5() -> None:
    c = Checksum.parse("md5:9F13500AEBF2573096FF385003D5E6B3")
    assert c == Checksum("md5", "9f13500aebf2573096ff385003d5e6b3")
    assert str(c) == "md5:9f13500aebf2573096ff385003d5e6b3"


@pytest.mark.parametrize(
    "text",
    [
        "9f13500aebf2573096ff385003d5e6b3",  # no prefix
        "crc32:deadbeef",  # unsupported algorithm
        "md5:9f13",  # too short
        "md5:" + "g" * 32,  # not hex
        "sha256:" + "a" * 32,  # md5 length under a sha256 label
    ],
)
def test_parse_rejects_malformed(text: str) -> None:
    with pytest.raises(ChecksumError):
        Checksum.parse(text)


def test_file_digests_match_hashlib(sample: Path) -> None:
    digests = file_digests(sample, ("md5", "sha256"))
    assert digests["md5"] == hashlib.md5(CONTENT).hexdigest()
    assert digests["sha256"] == hashlib.sha256(CONTENT).hexdigest()


def test_verify_ok_also_returns_sha256(sample: Path) -> None:
    result = verify_file(sample, md5_of(CONTENT), len(CONTENT))
    assert result.verdict is Verdict.OK
    assert result.sha256 == hashlib.sha256(CONTENT).hexdigest()


def test_verify_missing(tmp_path: Path) -> None:
    result = verify_file(tmp_path / "absent.h5", md5_of(CONTENT), len(CONTENT))
    assert result.verdict is Verdict.MISSING


def test_verify_truncated_file_is_wrong_size(sample: Path) -> None:
    sample.write_bytes(CONTENT[:-1])
    assert verify_file(sample, md5_of(CONTENT), len(CONTENT)).verdict is Verdict.WRONG_SIZE


def test_verify_same_size_corruption_is_bad_checksum(sample: Path) -> None:
    corrupt = bytearray(CONTENT)
    corrupt[len(corrupt) // 2] ^= 0x01  # one flipped bit
    sample.write_bytes(bytes(corrupt))
    result = verify_file(sample, md5_of(CONTENT), len(CONTENT))
    assert result.verdict is Verdict.BAD_CHECKSUM
    assert result.sha256 is None


def test_verify_with_sha256_checksum(sample: Path) -> None:
    expected = Checksum("sha256", hashlib.sha256(CONTENT).hexdigest())
    assert verify_file(sample, expected, len(CONTENT)).verdict is Verdict.OK
