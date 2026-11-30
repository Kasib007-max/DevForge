"""Preflighted, dry-run-first file moves for small batch workflows."""

from __future__ import annotations

import os
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path


class BatchValidationError(ValueError):
    """Raised when any requested move is unsafe or cannot be planned."""


@dataclass(frozen=True, slots=True)
class PlannedMove:
    """A validated move using absolute paths inside the selected root."""

    source: Path
    destination: Path


@dataclass(frozen=True, slots=True)
class MoveResult:
    """Outcome for one move in a batch."""

    source: Path
    destination: Path
    status: str
    message: str


@dataclass(frozen=True, slots=True)
class BatchResult:
    """Immutable summary returned by :meth:`FileBatch.execute`."""

    dry_run: bool
    operations: tuple[MoveResult, ...]

    @property
    def moved_count(self) -> int:
        """Number of files actually moved."""
        return sum(operation.status == "moved" for operation in self.operations)

    @property
    def failed_count(self) -> int:
        """Number of operations that failed during execution."""
        return sum(operation.status == "failed" for operation in self.operations)

    @property
    def ok(self) -> bool:
        """Whether the batch completed without an execution failure."""
        return self.failed_count == 0


class FileBatch:
    """Plan and execute file moves confined to one existing directory tree.

    Moves are dry-run by default. Every request is validated before the first
    file is changed. Existing destinations are never overwritten, directory
    creation is not implicit, and symbolic links are rejected.
    """

    def __init__(self, root: str | os.PathLike[str]) -> None:
        root_path = Path(root).expanduser()
        if root_path.is_symlink():
            raise BatchValidationError("root must not be a symbolic link")
        try:
            resolved_root = root_path.resolve(strict=True)
        except FileNotFoundError:
            raise FileNotFoundError(root_path) from None
        if not resolved_root.is_dir():
            raise NotADirectoryError(resolved_root)

        self.root = resolved_root
        self._requests: list[tuple[Path, Path]] = []

    def add_move(
        self,
        source: str | os.PathLike[str],
        destination: str | os.PathLike[str],
    ) -> FileBatch:
        """Add a move using paths relative to ``root``; return this batch."""
        self._requests.append(
            (
                self._relative_path(source, "source"),
                self._relative_path(destination, "destination"),
            )
        )
        return self

    @staticmethod
    def _relative_path(value: str | os.PathLike[str], label: str) -> Path:
        path = Path(value)
        if (
            path.is_absolute()
            or path.drive
            or path.root
            or not path.parts
            or any(part == ".." for part in path.parts)
        ):
            raise BatchValidationError(
                f"{label} must be a non-empty relative path without '..': {value!s}"
            )
        if path == Path("."):
            raise BatchValidationError(f"{label} must identify a file: {value!s}")
        return path

    def _check_parent_directories(self, relative: Path, label: str) -> Path:
        if self.root.is_symlink() or not self.root.is_dir():
            raise BatchValidationError("the selected root is no longer a real directory")
        current = self.root
        for part in relative.parts[:-1]:
            current = current / part
            if current.is_symlink():
                raise BatchValidationError(
                    f"{label} path contains a symbolic link: {relative}"
                )
            if not current.exists():
                raise BatchValidationError(
                    f"{label} parent directory does not exist: {current}"
                )
            if not current.is_dir():
                raise BatchValidationError(
                    f"{label} parent is not a directory: {current}"
                )
        return self.root / relative

    def preview(self) -> tuple[PlannedMove, ...]:
        """Validate every request and return the complete move plan.

        A single invalid request rejects the entire plan, so callers can fix
        the batch without risking a partially executed set of known conflicts.
        """
        errors: list[str] = []
        planned: list[PlannedMove] = []
        sources: set[str] = set()
        destinations: set[str] = set()
        requested_sources = {
            os.path.normcase(str(self.root / source)) for source, _ in self._requests
        }
        requested_destinations = {
            os.path.normcase(str(self.root / destination))
            for _, destination in self._requests
        }
        if requested_sources & requested_destinations:
            errors.append(
                "a path cannot be both a source and destination in the same batch; "
                "chained moves and rename cycles are not supported"
            )

        for index, (source_rel, destination_rel) in enumerate(self._requests, start=1):
            try:
                source = self._check_parent_directories(source_rel, "source")
                destination = self._check_parent_directories(
                    destination_rel, "destination"
                )

                if source == destination:
                    raise BatchValidationError("source and destination are identical")
                if source.is_symlink():
                    raise BatchValidationError(
                        f"source is a symbolic link: {source_rel}"
                    )
                try:
                    source_info = source.stat(follow_symlinks=False)
                except FileNotFoundError:
                    raise BatchValidationError(
                        f"source does not exist: {source_rel}"
                    ) from None
                if not stat.S_ISREG(source_info.st_mode):
                    raise BatchValidationError(
                        f"source is not a regular file: {source_rel}"
                    )
                if os.path.lexists(destination):
                    raise BatchValidationError(
                        f"destination already exists: {destination_rel}"
                    )

                source_key = os.path.normcase(str(source))
                destination_key = os.path.normcase(str(destination))
                if source_key in sources:
                    raise BatchValidationError(
                        f"source is requested more than once: {source_rel}"
                    )
                if destination_key in destinations:
                    raise BatchValidationError(
                        "destination is requested more than once: "
                        f"{destination_rel}"
                    )
                sources.add(source_key)
                destinations.add(destination_key)
                planned.append(PlannedMove(source, destination))
            except (BatchValidationError, OSError) as exc:
                errors.append(f"operation {index}: {exc}")

        if errors:
            raise BatchValidationError("Batch was not changed:\n- " + "\n- ".join(errors))
        return tuple(planned)

    @staticmethod
    def _same_file_state(before: os.stat_result, after: os.stat_result) -> bool:
        return (
            before.st_dev == after.st_dev
            and before.st_ino == after.st_ino
            and before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns
        )

    def _move_one(self, move: PlannedMove) -> None:
        """Copy to an exclusively-created destination, then remove the source."""
        self._check_parent_directories(move.source.relative_to(self.root), "source")
        self._check_parent_directories(
            move.destination.relative_to(self.root), "destination"
        )
        if os.path.lexists(move.destination):
            raise FileExistsError(move.destination)

        no_follow = getattr(os, "O_NOFOLLOW", 0)
        source_fd = os.open(move.source, os.O_RDONLY | no_follow)
        destination_fd: int | None = None
        destination_created = False
        try:
            with os.fdopen(source_fd, "rb") as source_stream:
                before = os.fstat(source_stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise OSError(f"source is no longer a regular file: {move.source}")

                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                destination_fd = os.open(move.destination, flags, 0o666)
                destination_created = True
                with os.fdopen(destination_fd, "wb") as destination_stream:
                    destination_fd = None
                    shutil.copyfileobj(source_stream, destination_stream)
                    destination_stream.flush()
                    os.fsync(destination_stream.fileno())

                after = os.fstat(source_stream.fileno())
                if not self._same_file_state(before, after):
                    raise OSError(f"source changed while being copied: {move.source}")

                path_info = move.source.stat(follow_symlinks=False)
                if not self._same_file_state(before, path_info):
                    raise OSError(f"source path changed while being copied: {move.source}")

                shutil.copystat(move.source, move.destination, follow_symlinks=False)
                move.source.unlink()
        except Exception:
            if destination_fd is not None:
                os.close(destination_fd)
            if destination_created:
                try:
                    move.destination.unlink()
                except OSError:
                    pass
            raise

    def execute(self, *, dry_run: bool = True) -> BatchResult:
        """Execute the batch, defaulting to a no-change preview.

        All requests are preflighted before execution. If an unexpected
        filesystem error occurs during execution, the batch stops immediately;
        already completed moves remain completed and later moves are marked
        ``not_attempted`` in the returned result.
        """
        if not isinstance(dry_run, bool):
            raise ValueError("dry_run must be a boolean")

        plan = self.preview()
        if dry_run:
            return BatchResult(
                True,
                tuple(
                    MoveResult(move.source, move.destination, "dry_run", "would move")
                    for move in plan
                ),
            )

        results: list[MoveResult] = []
        for index, move in enumerate(plan):
            try:
                self._move_one(move)
            except (OSError, BatchValidationError) as exc:
                results.append(
                    MoveResult(move.source, move.destination, "failed", str(exc))
                )
                results.extend(
                    MoveResult(
                        pending.source,
                        pending.destination,
                        "not_attempted",
                        "stopped after an earlier operation failed",
                    )
                    for pending in plan[index + 1 :]
                )
                break
            else:
                results.append(
                    MoveResult(move.source, move.destination, "moved", "file moved")
                )

        return BatchResult(False, tuple(results))
