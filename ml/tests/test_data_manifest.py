import json
from pathlib import Path

import pytest

from ratekeeper.data.manifest import (
    SCHEMA_VERSION,
    Manifest,
    ManifestEntry,
    ManifestError,
    read_manifest,
    write_manifest,
)
from ratekeeper.provenance import content_hash, dataset_file_description


def entry(name: str) -> ManifestEntry:
    return ManifestEntry(
        file=name,
        size_bytes=123,
        checksum="md5:" + "0" * 32,
        sha256="1" * 64,
        downloaded_at="2026-11-26T10:00:00Z",
        url=f"https://zenodo.org/api/records/17399948/files/{name}/content",
        provenance_hash=content_hash(
            dataset_file_description("10.5281/zenodo.17399948", name, 123, "1" * 64)
        ),
    )


def manifest(*names: str) -> Manifest:
    return Manifest(
        record_id=17399948,
        doi="10.5281/zenodo.17399948",
        title="Datasets for Self-Driving Trigger Study at L1",
        version="v0",
        license="cc-by-4.0",
        files=tuple(entry(n) for n in names),
    )


def test_round_trip() -> None:
    m = manifest("b.h5", "a.h5")
    back = Manifest.from_json(m.to_json())
    assert back.to_json() == m.to_json()
    assert back.entry("a.h5") == entry("a.h5")
    assert back.entry("missing.h5") is None


def test_serialisation_is_independent_of_file_order() -> None:
    assert manifest("a.h5", "b.h5").to_json() == manifest("b.h5", "a.h5").to_json()


def test_format_has_every_field() -> None:
    data = json.loads(manifest("a.h5").to_json())
    assert data["schema_version"] == SCHEMA_VERSION
    assert set(data) == {
        "schema_version",
        "record_id",
        "doi",
        "title",
        "version",
        "license",
        "files",
    }
    assert set(data["files"][0]) == {
        "file",
        "size_bytes",
        "checksum",
        "sha256",
        "downloaded_at",
        "url",
        "provenance_hash",
    }


def test_serialisation_ends_with_newline_and_sorts_keys() -> None:
    text = manifest("a.h5").to_json()
    assert text.endswith("}\n")
    keys = list(json.loads(text))
    assert keys == sorted(keys)


def test_rejects_unknown_schema_version() -> None:
    data = json.loads(manifest("a.h5").to_json())
    data["schema_version"] = SCHEMA_VERSION + 1
    with pytest.raises(ManifestError, match="schema_version"):
        Manifest.from_json(json.dumps(data))


def test_rejects_missing_field() -> None:
    data = json.loads(manifest("a.h5").to_json())
    del data["files"][0]["sha256"]
    with pytest.raises(ManifestError):
        Manifest.from_json(json.dumps(data))


def test_rejects_non_object() -> None:
    with pytest.raises(ManifestError):
        Manifest.from_json("[]")


def test_write_and_read(tmp_path: Path) -> None:
    path = tmp_path / "MANIFEST.json"
    assert read_manifest(path) is None
    write_manifest(path, manifest("a.h5"))
    assert read_manifest(path) == manifest("a.h5")
    assert not path.with_suffix(".json.tmp").exists()


def test_version_1_manifest_is_migrated_with_its_download_times() -> None:
    data = json.loads(manifest("a.h5").to_json())
    data["schema_version"] = 1
    for f in data["files"]:
        del f["provenance_hash"]
    migrated = Manifest.from_json(json.dumps(data))
    assert migrated == manifest("a.h5")
    assert migrated.schema_version == SCHEMA_VERSION
