"""Read a Zenodo record's metadata and file list from the REST API."""

import json
import urllib.request
from dataclasses import dataclass
from typing import Any, Final

from ratekeeper.data.checksum import Checksum

API_BASE: Final = "https://zenodo.org/api/records"
TIMEOUT_S: Final = 60.0


class RecordError(ValueError):
    """The API response is not the record we asked for, or lacks a field we need."""


@dataclass(frozen=True, slots=True)
class RemoteFile:
    """One file in a Zenodo record."""

    key: str
    size_bytes: int
    checksum: Checksum
    url: str


@dataclass(frozen=True, slots=True)
class Record:
    """The parts of a Zenodo record the fetcher needs."""

    record_id: int
    doi: str
    title: str
    version: str
    license_id: str
    files: tuple[RemoteFile, ...]


def record_url(record_id: int) -> str:
    """Return the API URL of a record."""
    return f"{API_BASE}/{record_id}"


def _require(obj: dict[str, Any], key: str, where: str) -> Any:
    if key not in obj:
        msg = f"Zenodo record is missing '{key}' in {where}"
        raise RecordError(msg)
    return obj[key]


def parse_record(record_id: int, payload: dict[str, Any]) -> Record:
    """Validate an API response and pull out the record's identity and files.

    The DOI check guards against a redirect or typo silently fetching a
    different record: a published Zenodo version has a DOI of the form
    10.5281/zenodo.<record id>, and its files never change.
    """
    doi = str(_require(payload, "doi", "record"))
    expected_doi = f"10.5281/zenodo.{record_id}"
    if doi != expected_doi:
        msg = f"asked for record {record_id} but the API returned DOI {doi}"
        raise RecordError(msg)
    metadata = _require(payload, "metadata", "record")
    license_id = str(_require(_require(metadata, "license", "metadata"), "id", "license"))
    files: list[RemoteFile] = []
    for entry in _require(payload, "files", "record"):
        key = str(_require(entry, "key", "file"))
        if "/" in key or key.startswith("."):
            msg = f"refusing file name {key!r}: it could write outside the data directory"
            raise RecordError(msg)
        files.append(
            RemoteFile(
                key=key,
                size_bytes=int(_require(entry, "size", key)),
                checksum=Checksum.parse(str(_require(entry, "checksum", key))),
                url=str(_require(_require(entry, "links", key), "self", key)),
            )
        )
    if not files:
        msg = f"record {record_id} lists no files"
        raise RecordError(msg)
    return Record(
        record_id=record_id,
        doi=doi,
        title=str(_require(metadata, "title", "metadata")),
        version=str(metadata.get("version", "")),
        license_id=license_id,
        files=tuple(sorted(files, key=lambda f: f.key)),
    )


def fetch_record(record_id: int) -> Record:
    """Query the Zenodo API for a record."""
    request = urllib.request.Request(record_url(record_id), headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
        payload: dict[str, Any] = json.load(response)
    return parse_record(record_id, payload)
