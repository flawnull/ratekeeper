"""data/MANIFEST.json: what was downloaded, from where, and when.

The manifest is written with sorted keys, sorted files and a trailing
newline, so re-running the fetch on unchanged data rewrites identical bytes.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Final, Self

SCHEMA_VERSION: Final = 1


class ManifestError(ValueError):
    """A manifest file does not match the schema."""


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    """One verified file."""

    file: str
    size_bytes: int
    checksum: str
    """Checksum as published by Zenodo, e.g. ``md5:<hex>``."""
    sha256: str
    """SHA-256 computed locally; the conditions DB keys datasets by it."""
    downloaded_at: str
    """UTC time the file was first verified, ISO 8601 with a ``Z`` suffix."""
    url: str


@dataclass(frozen=True, slots=True)
class Manifest:
    """Every file of one Zenodo record, as verified on this machine."""

    record_id: int
    doi: str
    title: str
    version: str
    license: str
    files: tuple[ManifestEntry, ...]
    schema_version: int = SCHEMA_VERSION

    def to_json(self) -> str:
        """Serialise deterministically."""
        data = asdict(self)
        data["files"] = sorted(data["files"], key=lambda f: f["file"])
        return json.dumps(data, indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Self:
        """Parse and validate a manifest."""
        data: Any = json.loads(text)
        if not isinstance(data, dict):
            msg = "manifest must be a JSON object"
            raise ManifestError(msg)
        if data.get("schema_version") != SCHEMA_VERSION:
            msg = f"unsupported manifest schema_version {data.get('schema_version')!r}"
            raise ManifestError(msg)
        try:
            entries = tuple(ManifestEntry(**f) for f in data["files"])
            return cls(
                record_id=int(data["record_id"]),
                doi=str(data["doi"]),
                title=str(data["title"]),
                version=str(data["version"]),
                license=str(data["license"]),
                files=entries,
                schema_version=int(data["schema_version"]),
            )
        except (KeyError, TypeError) as e:
            msg = f"manifest does not match schema version {SCHEMA_VERSION}: {e}"
            raise ManifestError(msg) from e

    def entry(self, file: str) -> ManifestEntry | None:
        """Return the entry for a file name, if present."""
        return next((e for e in self.files if e.file == file), None)


def read_manifest(path: Path) -> Manifest | None:
    """Read a manifest, or return None if there is none yet."""
    if not path.is_file():
        return None
    return Manifest.from_json(path.read_text())


def write_manifest(path: Path, manifest: Manifest) -> None:
    """Write atomically, so an interrupted run never leaves half a manifest."""
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(manifest.to_json())
    tmp.replace(path)
