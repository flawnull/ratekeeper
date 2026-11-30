"""Download a Zenodo record's files, verify them, and write data/MANIFEST.json.

Run through the Makefile: ``make data``.

Re-running is safe. A file already on disk is re-hashed and skipped when it
matches the published checksum; a corrupt or truncated file is deleted and
fetched again. Interrupted downloads resume from a ``.part`` file using HTTP
range requests.
"""

import argparse
import http.client
import logging
import re
import sys
import time
import urllib.request
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, Final

from ratekeeper.data.checksum import CHUNK_BYTES, Verdict, Verification, verify_file
from ratekeeper.data.manifest import Manifest, ManifestEntry, read_manifest, write_manifest
from ratekeeper.data.zenodo import TIMEOUT_S, Record, RemoteFile, fetch_record
from ratekeeper.provenance import content_hash, dataset_file_description

log = logging.getLogger("ratekeeper.data.fetch")

MANIFEST_NAME: Final = "MANIFEST.json"
PART_SUFFIX: Final = ".part"
MAX_ATTEMPTS: Final = 4
_CONTENT_RANGE = re.compile(r"bytes (\d+)-\d+/\d+")

RangeGet = Callable[[str, int], AbstractContextManager[tuple[int, BinaryIO]]]
"""Open ``url`` from byte ``offset``; yield (offset the body starts at, body)."""


class DownloadError(RuntimeError):
    """A file could not be fetched and verified within the allowed attempts."""


@contextmanager
def urllib_range_get(url: str, offset: int) -> Iterator[tuple[int, BinaryIO]]:
    """Real HTTP implementation of :data:`RangeGet`.

    A server may ignore the Range header and send the whole file with status
    200, so the start offset is read from the response, never assumed.
    """
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        start = 0
        if response.status == http.HTTPStatus.PARTIAL_CONTENT:
            match = _CONTENT_RANGE.fullmatch(response.headers.get("Content-Range", ""))
            if match is None:
                msg = f"206 response from {url} has no usable Content-Range header"
                raise DownloadError(msg)
            start = int(match.group(1))
        yield start, response


def _part_size(part: Path) -> int:
    return part.stat().st_size if part.is_file() else 0


def _stream_into(part: Path, remote: RemoteFile, get: RangeGet) -> None:
    have = _part_size(part)
    with get(remote.url, have) as (start, body):
        if start not in (0, have):
            msg = f"{remote.key}: asked for byte {have}, server started at {start}"
            raise DownloadError(msg)
        if have and start == 0:
            log.info("%s: server ignored the range request; restarting", remote.key)
        elif start:
            log.info("%s: resuming at byte %d of %d", remote.key, start, remote.size_bytes)
        with part.open("r+b" if start else "wb") as f:
            f.seek(start)
            f.truncate()
            while chunk := body.read(CHUNK_BYTES):
                f.write(chunk)


def download_file(
    remote: RemoteFile,
    dest_dir: Path,
    get: RangeGet,
    sleep: Callable[[float], None] = time.sleep,
    max_attempts: int = MAX_ATTEMPTS,
) -> Verification:
    """Download one file into ``dest_dir`` and verify it before it gets its final name.

    The file only appears under its real name after its checksum matches, so
    a file with the real name is never a partial download.
    """
    final = dest_dir / remote.key
    part = final.with_name(final.name + PART_SUFFIX)
    for attempt in range(1, max_attempts + 1):
        if _part_size(part) > remote.size_bytes:
            part.unlink()
        if _part_size(part) < remote.size_bytes:
            try:
                _stream_into(part, remote, get)
            except (OSError, http.client.HTTPException) as e:
                log.warning("%s: attempt %d failed: %s", remote.key, attempt, e)
                sleep(2.0**attempt)
                continue
        if _part_size(part) < remote.size_bytes:
            log.warning("%s: attempt %d ended early; will resume", remote.key, attempt)
            continue
        result = verify_file(part, remote.checksum, remote.size_bytes)
        if result.verdict is Verdict.OK:
            part.replace(final)
            return result
        log.warning("%s: attempt %d: %s; starting over", remote.key, attempt, result.verdict.value)
        part.unlink()
    msg = f"{remote.key}: not verified after {max_attempts} attempts"
    raise DownloadError(msg)


@dataclass(frozen=True, slots=True)
class FetchReport:
    """What one run did."""

    downloaded: tuple[str, ...]
    skipped: tuple[str, ...]
    manifest: Manifest


def _utc_iso(now: datetime) -> str:
    return now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_all(
    record: Record,
    dest_dir: Path,
    get: RangeGet = urllib_range_get,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    sleep: Callable[[float], None] = time.sleep,
) -> FetchReport:
    """Make ``dest_dir`` hold every file of ``record``, verified, and write the manifest.

    A skipped file keeps the ``downloaded_at`` of its previous manifest entry
    when the content is unchanged, so a run that changes nothing rewrites the
    manifest byte for byte.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = dest_dir / MANIFEST_NAME
    previous = read_manifest(manifest_path)
    entries: list[ManifestEntry] = []
    downloaded: list[str] = []
    skipped: list[str] = []
    for remote in record.files:
        final = dest_dir / remote.key
        result = verify_file(final, remote.checksum, remote.size_bytes)
        if result.verdict is Verdict.OK:
            skipped.append(remote.key)
            old = previous.entry(remote.key) if previous else None
            when = old.downloaded_at if old and old.sha256 == result.sha256 else _utc_iso(now())
            log.info("%s: verified, skipping", remote.key)
        else:
            if result.verdict is not Verdict.MISSING:
                log.warning("%s: %s on disk; re-downloading", remote.key, result.verdict.value)
                final.unlink()
            log.info("%s: downloading %.1f MB", remote.key, remote.size_bytes / 1e6)
            result = download_file(remote, dest_dir, get, sleep=sleep)
            downloaded.append(remote.key)
            when = _utc_iso(now())
        assert result.sha256 is not None
        entries.append(
            ManifestEntry(
                file=remote.key,
                size_bytes=remote.size_bytes,
                checksum=str(remote.checksum),
                sha256=result.sha256,
                downloaded_at=when,
                url=remote.url,
                provenance_hash=content_hash(
                    dataset_file_description(
                        record.doi, remote.key, remote.size_bytes, result.sha256
                    )
                ),
            )
        )
    known = {f.key for f in record.files} | {MANIFEST_NAME}
    for path in sorted(dest_dir.iterdir()):
        if path.name not in known and not path.name.endswith(PART_SUFFIX):
            log.warning("%s: not part of record %d; left alone", path.name, record.record_id)
    manifest = Manifest(
        record_id=record.record_id,
        doi=record.doi,
        title=record.title,
        version=record.version,
        license=record.license_id,
        files=tuple(entries),
    )
    write_manifest(manifest_path, manifest)
    return FetchReport(tuple(downloaded), tuple(skipped), manifest)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--record", type=int, required=True, help="Zenodo record id")
    parser.add_argument("--dest", type=Path, required=True, help="data directory")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        record = fetch_record(args.record)
        report = fetch_all(record, args.dest)
    except (OSError, http.client.HTTPException, ValueError, DownloadError) as e:
        log.error("fetch failed: %s", e)
        return 1
    log.info(
        "record %d: %d files verified, %d downloaded, %d already present",
        record.record_id,
        len(report.manifest.files),
        len(report.downloaded),
        len(report.skipped),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
