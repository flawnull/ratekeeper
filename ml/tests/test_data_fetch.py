import hashlib
import io
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ratekeeper.data.checksum import Checksum, Verdict
from ratekeeper.data.fetch import (
    MANIFEST_NAME,
    DownloadError,
    download_file,
    fetch_all,
)
from ratekeeper.data.zenodo import Record, RecordError, RemoteFile, parse_record
from ratekeeper.provenance import content_hash, dataset_file_description

FIXTURES = Path(__file__).parent / "fixtures"
FIRST_RUN = datetime(2026, 11, 26, 9, 0, tzinfo=UTC)
SECOND_RUN = datetime(2026, 11, 27, 9, 0, tzinfo=UTC)


def no_sleep(_seconds: float) -> None:
    pass


class FakeServer:
    """In-memory file server. Records every request; can misbehave on demand."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self.files = files
        self.requests: list[tuple[str, int]] = []
        self.honour_range = True
        self.cut_after: int | None = None  # bytes to send before the connection "drops"
        self.corrupt_next = 0  # number of upcoming responses with a flipped byte

    @contextmanager
    def get(self, url: str, offset: int) -> Iterator[tuple[int, BinaryIO]]:
        self.requests.append((url, offset))
        data = self.files[url.rsplit("/", 2)[-2]]
        if self.corrupt_next:
            self.corrupt_next -= 1
            data = bytes([data[0] ^ 0xFF]) + data[1:]
        start = offset if self.honour_range else 0
        body = data[start:]
        if self.cut_after is not None:
            body, self.cut_after = body[: self.cut_after], None
        yield start, io.BytesIO(body)


def remote(name: str, data: bytes) -> RemoteFile:
    return RemoteFile(
        key=name,
        size_bytes=len(data),
        checksum=Checksum("md5", hashlib.md5(data).hexdigest()),
        url=f"https://zenodo.org/api/records/1/files/{name}/content",
    )


def record(files: dict[str, bytes]) -> Record:
    return Record(
        record_id=1,
        doi="10.5281/zenodo.1",
        title="test record",
        version="v0",
        license_id="cc-by-4.0",
        files=tuple(remote(n, d) for n, d in sorted(files.items())),
    )


FILES = {"a.h5": b"A" * 5000 + b"tail-a", "b.h5": bytes(range(256)) * 40}


# ------------------------------------------------------------------ parse_record


def test_parse_real_record_fixture() -> None:
    payload = json.loads((FIXTURES / "zenodo_record_17399948.json").read_text())
    rec = parse_record(17399948, payload)
    assert rec.doi == "10.5281/zenodo.17399948"
    assert rec.license_id == "cc-by-4.0"
    assert len(rec.files) == 8
    assert [f.key for f in rec.files] == sorted(f.key for f in rec.files)
    run = next(f for f in rec.files if f.key == "data_Run_2016_283876.h5")
    assert run.size_bytes == 55395693
    assert str(run.checksum) == "md5:9f13500aebf2573096ff385003d5e6b3"


def test_parse_rejects_other_record() -> None:
    payload = json.loads((FIXTURES / "zenodo_record_17399948.json").read_text())
    with pytest.raises(RecordError, match="DOI"):
        parse_record(17399949, payload)


@pytest.mark.parametrize("bad_key", ["../escape.h5", "sub/dir.h5", ".hidden"])
def test_parse_rejects_unsafe_file_names(bad_key: str) -> None:
    payload = json.loads((FIXTURES / "zenodo_record_17399948.json").read_text())
    payload["files"][0]["key"] = bad_key
    with pytest.raises(RecordError, match="refusing"):
        parse_record(17399948, payload)


def test_parse_rejects_missing_checksum() -> None:
    payload = json.loads((FIXTURES / "zenodo_record_17399948.json").read_text())
    del payload["files"][0]["checksum"]
    with pytest.raises(RecordError, match="checksum"):
        parse_record(17399948, payload)


# ------------------------------------------------------------------ download_file


def test_download_verifies_and_renames(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    result = download_file(remote("a.h5", FILES["a.h5"]), tmp_path, server.get, sleep=no_sleep)
    assert result.verdict is Verdict.OK
    assert (tmp_path / "a.h5").read_bytes() == FILES["a.h5"]
    assert not (tmp_path / "a.h5.part").exists()


def test_download_resumes_after_dropped_connection(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    server.cut_after = 1234
    download_file(remote("a.h5", FILES["a.h5"]), tmp_path, server.get, sleep=no_sleep)
    assert (tmp_path / "a.h5").read_bytes() == FILES["a.h5"]
    assert [offset for _, offset in server.requests] == [0, 1234]


def test_download_restarts_when_server_ignores_range(tmp_path: Path) -> None:
    (tmp_path / "a.h5.part").write_bytes(FILES["a.h5"][:100])
    server = FakeServer(FILES)
    server.honour_range = False
    download_file(remote("a.h5", FILES["a.h5"]), tmp_path, server.get, sleep=no_sleep)
    assert (tmp_path / "a.h5").read_bytes() == FILES["a.h5"]


def test_download_discards_oversized_part(tmp_path: Path) -> None:
    (tmp_path / "a.h5.part").write_bytes(FILES["a.h5"] + b"junk")
    server = FakeServer(FILES)
    download_file(remote("a.h5", FILES["a.h5"]), tmp_path, server.get, sleep=no_sleep)
    assert (tmp_path / "a.h5").read_bytes() == FILES["a.h5"]
    assert server.requests[0][1] == 0


def test_download_retries_after_corrupt_transfer(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    server.corrupt_next = 1
    download_file(remote("a.h5", FILES["a.h5"]), tmp_path, server.get, sleep=no_sleep)
    assert (tmp_path / "a.h5").read_bytes() == FILES["a.h5"]
    assert len(server.requests) == 2


def test_download_gives_up_and_leaves_no_final_file(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    server.corrupt_next = 100
    with pytest.raises(DownloadError, match="not verified"):
        download_file(
            remote("a.h5", FILES["a.h5"]), tmp_path, server.get, sleep=no_sleep, max_attempts=3
        )
    assert not (tmp_path / "a.h5").exists()
    assert len(server.requests) == 3


@settings(max_examples=50, deadline=None)
@given(cut=st.integers(min_value=0, max_value=len(FILES["b.h5"]) - 1))
def test_resume_from_any_byte_gives_identical_file(cut: int) -> None:
    import tempfile  # noqa: PLC0415 (hypothesis forbids function-scoped tmp_path)

    with tempfile.TemporaryDirectory() as d:
        dest = Path(d)
        (dest / "b.h5.part").write_bytes(FILES["b.h5"][:cut])
        server = FakeServer(FILES)
        download_file(remote("b.h5", FILES["b.h5"]), dest, server.get, sleep=no_sleep)
        assert (dest / "b.h5").read_bytes() == FILES["b.h5"]
        assert server.requests == [(remote("b.h5", b"").url, cut)]


# ------------------------------------------------------------------ fetch_all


def test_second_run_downloads_nothing_and_keeps_manifest_bytes(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    first = fetch_all(record(FILES), tmp_path, server.get, now=lambda: FIRST_RUN, sleep=no_sleep)
    assert first.downloaded == ("a.h5", "b.h5")
    manifest_bytes = (tmp_path / MANIFEST_NAME).read_bytes()
    n_requests = len(server.requests)

    second = fetch_all(record(FILES), tmp_path, server.get, now=lambda: SECOND_RUN, sleep=no_sleep)
    assert second.downloaded == ()
    assert second.skipped == ("a.h5", "b.h5")
    assert len(server.requests) == n_requests
    assert (tmp_path / MANIFEST_NAME).read_bytes() == manifest_bytes


def test_corrupt_file_on_disk_is_refetched(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    fetch_all(record(FILES), tmp_path, server.get, now=lambda: FIRST_RUN, sleep=no_sleep)
    corrupt = bytearray(FILES["b.h5"])
    corrupt[7] ^= 0x01
    (tmp_path / "b.h5").write_bytes(bytes(corrupt))

    report = fetch_all(record(FILES), tmp_path, server.get, now=lambda: SECOND_RUN, sleep=no_sleep)
    assert report.downloaded == ("b.h5",)
    assert (tmp_path / "b.h5").read_bytes() == FILES["b.h5"]
    entry = report.manifest.entry("b.h5")
    assert entry is not None
    assert entry.downloaded_at == "2026-11-27T09:00:00Z"
    a_entry = report.manifest.entry("a.h5")
    assert a_entry is not None
    assert a_entry.downloaded_at == "2026-11-26T09:00:00Z"


def test_manifest_records_both_checksums(tmp_path: Path) -> None:
    server = FakeServer(FILES)
    report = fetch_all(record(FILES), tmp_path, server.get, now=lambda: FIRST_RUN, sleep=no_sleep)
    entry = report.manifest.entry("a.h5")
    assert entry is not None
    assert entry.checksum == str(remote("a.h5", FILES["a.h5"]).checksum)
    assert entry.sha256 == hashlib.sha256(FILES["a.h5"]).hexdigest()
    assert entry.size_bytes == len(FILES["a.h5"])
    assert entry.provenance_hash == content_hash(
        dataset_file_description("10.5281/zenodo.1", "a.h5", len(FILES["a.h5"]), entry.sha256)
    )


def test_stray_files_are_left_alone(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("mine")
    server = FakeServer(FILES)
    fetch_all(record(FILES), tmp_path, server.get, now=lambda: FIRST_RUN, sleep=no_sleep)
    assert (tmp_path / "notes.txt").read_text() == "mine"
