"""Directory inventory and content-based duplicate detection."""

from __future__ import annotations

import hashlib
import os
import stat
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class FileRecord:
    """Metadata and SHA-256 digest for one regular file."""

    path: Path
    size_bytes: int
    modified_ns: int
    sha256: str | None


@dataclass(frozen=True, slots=True)
class ScanError:
    """A non-fatal filesystem error encountered while scanning."""

    path: Path
    message: str


@dataclass(frozen=True, slots=True)
class InventoryReport:
    """Immutable results from a directory scan."""

    root: Path
    files: tuple[FileRecord, ...]
    errors: tuple[ScanError, ...]

    @property
    def total_size_bytes(self) -> int:
        """Return the combined size of files successfully inspected."""
        return sum(record.size_bytes for record in self.files)

    @property
    def duplicates(self) -> dict[str, tuple[FileRecord, ...]]:
        """Return SHA-256 groups containing two or more files."""
        return find_duplicates(self.files)


def _hash_file(path: Path, *, chunk_size: int) -> str:
    """Hash a file incrementally so large files need constant extra memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_duplicates(
    files: Iterable[FileRecord],
) -> dict[str, tuple[FileRecord, ...]]:
    """Group records with the same available SHA-256 digest.

    Records whose digest is ``None`` are excluded because their content could
    not be read reliably during the scan.
    """
    groups: dict[str, list[FileRecord]] = defaultdict(list)
    for record in files:
        if record.sha256 is not None:
            groups[record.sha256].append(record)

    return {
        digest: tuple(records)
        for digest, records in sorted(groups.items())
        if len(records) > 1
    }


def scan_directory(
    root: str | os.PathLike[str],
    *,
    recursive: bool = True,
    chunk_size: int = 1024 * 1024,
) -> InventoryReport:
    """Inventory regular files and identify byte-for-byte duplicates.

    Paths in the report are absolute. Symbolic links are skipped (including
    directory links), preventing scans from escaping the requested tree or
    looping through linked directories. Hidden files are included.

    Files are hashed with SHA-256 in chunks. A file that cannot be read, or
    that changes while it is being hashed, remains in the inventory with a
    ``None`` digest and a corresponding non-fatal error. Directory traversal
    errors are also collected so one inaccessible location does not discard
    the rest of the report.

    ``FileNotFoundError`` is raised when *root* does not exist and
    ``NotADirectoryError`` is raised when it is not a directory.
    """
    if not isinstance(recursive, bool):
        raise ValueError("recursive must be a boolean")
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")

    root_path = Path(root).expanduser().resolve()
    if not root_path.exists():
        raise FileNotFoundError(root_path)
    if not root_path.is_dir():
        raise NotADirectoryError(root_path)

    records: list[FileRecord] = []
    errors: list[ScanError] = []

    def record_walk_error(error: OSError) -> None:
        error_path = Path(error.filename) if error.filename else root_path
        errors.append(ScanError(error_path, str(error)))

    for current, dirnames, filenames in os.walk(
        root_path, topdown=True, onerror=record_walk_error, followlinks=False
    ):
        current_path = Path(current)
        dirnames[:] = sorted(
            name for name in dirnames if not (current_path / name).is_symlink()
        )

        for filename in sorted(filenames):
            path = current_path / filename
            try:
                before = path.stat(follow_symlinks=False)
            except OSError as exc:
                errors.append(ScanError(path, str(exc)))
                continue

            if not stat.S_ISREG(before.st_mode):
                continue

            digest: str | None
            try:
                digest = _hash_file(path, chunk_size=chunk_size)
                after = path.stat(follow_symlinks=False)
                unchanged = (
                    before.st_size == after.st_size
                    and before.st_mtime_ns == after.st_mtime_ns
                    and before.st_dev == after.st_dev
                    and before.st_ino == after.st_ino
                )
                if not unchanged:
                    raise OSError("file changed while it was being hashed")
            except OSError as exc:
                digest = None
                errors.append(ScanError(path, str(exc)))

            records.append(
                FileRecord(
                    path=path,
                    size_bytes=before.st_size,
                    modified_ns=before.st_mtime_ns,
                    sha256=digest,
                )
            )

        if not recursive:
            break

    records.sort(key=lambda record: record.path.relative_to(root_path).as_posix())
    errors.sort(key=lambda error: str(error.path))
    return InventoryReport(root_path, tuple(records), tuple(errors))
