"""Tests for safe, dry-run-first batch file operations."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from devforge.file_operations import BatchValidationError, FileBatch


class FileBatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        (self.root / "archive").mkdir()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write(self, name: str, content: bytes = b"content") -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_default_execution_is_a_dry_run(self) -> None:
        source = self.write("draft.txt")
        result = FileBatch(self.root).add_move(
            "draft.txt", "archive/draft.txt"
        ).execute()
        self.assertTrue(result.dry_run)
        self.assertTrue(result.ok)
        self.assertEqual(result.moved_count, 0)
        self.assertEqual(result.operations[0].status, "dry_run")
        self.assertTrue(source.exists())
        self.assertFalse((self.root / "archive/draft.txt").exists())

    def test_preview_returns_absolute_paths_without_changing_files(self) -> None:
        source = self.write("draft.txt")
        plan = FileBatch(self.root).add_move(
            "draft.txt", "archive/draft.txt"
        ).preview()
        self.assertEqual(len(plan), 1)
        self.assertEqual(plan[0].source, source)
        self.assertEqual(plan[0].destination, self.root / "archive/draft.txt")
        self.assertTrue(source.exists())

    def test_apply_moves_file_and_preserves_content(self) -> None:
        source = self.write("draft.txt", b"important data")
        result = FileBatch(self.root).add_move(
            "draft.txt", "archive/draft.txt"
        ).execute(dry_run=False)
        destination = self.root / "archive/draft.txt"
        self.assertFalse(result.dry_run)
        self.assertEqual(result.moved_count, 1)
        self.assertTrue(result.ok)
        self.assertFalse(source.exists())
        self.assertEqual(destination.read_bytes(), b"important data")

    def test_apply_moves_multiple_files(self) -> None:
        self.write("one.txt", b"one")
        self.write("two.txt", b"two")
        batch = FileBatch(self.root)
        batch.add_move("one.txt", "archive/one.txt")
        batch.add_move("two.txt", "archive/two.txt")
        result = batch.execute(dry_run=False)
        self.assertEqual(result.moved_count, 2)
        self.assertEqual((self.root / "archive/one.txt").read_bytes(), b"one")
        self.assertEqual((self.root / "archive/two.txt").read_bytes(), b"two")

    def test_all_requests_are_validated_before_any_move(self) -> None:
        source = self.write("valid.txt")
        batch = FileBatch(self.root)
        batch.add_move("valid.txt", "archive/valid.txt")
        batch.add_move("missing.txt", "archive/missing.txt")
        with self.assertRaisesRegex(BatchValidationError, "source does not exist"):
            batch.execute(dry_run=False)
        self.assertTrue(source.exists())
        self.assertFalse((self.root / "archive/valid.txt").exists())

    def test_existing_destination_is_never_overwritten(self) -> None:
        source = self.write("source.txt", b"keep source")
        destination = self.write("archive/destination.txt", b"keep destination")
        with self.assertRaisesRegex(BatchValidationError, "destination already exists"):
            FileBatch(self.root).add_move(
                "source.txt", "archive/destination.txt"
            ).execute(dry_run=False)
        self.assertEqual(source.read_bytes(), b"keep source")
        self.assertEqual(destination.read_bytes(), b"keep destination")

    def test_missing_source_is_rejected(self) -> None:
        with self.assertRaisesRegex(BatchValidationError, "source does not exist"):
            FileBatch(self.root).add_move(
                "missing.txt", "archive/missing.txt"
            ).preview()

    def test_directory_source_is_rejected(self) -> None:
        (self.root / "folder").mkdir()
        with self.assertRaisesRegex(BatchValidationError, "not a regular file"):
            FileBatch(self.root).add_move("folder", "archive/folder").preview()

    def test_absolute_paths_are_rejected(self) -> None:
        with self.assertRaisesRegex(BatchValidationError, "relative path"):
            FileBatch(self.root).add_move(
                self.root / "source.txt", "archive/source.txt"
            )

    def test_parent_traversal_is_rejected(self) -> None:
        with self.assertRaisesRegex(BatchValidationError, "without '..'"):
            FileBatch(self.root).add_move(
                "../outside.txt", "archive/outside.txt"
            )

    def test_missing_destination_parent_is_rejected(self) -> None:
        self.write("source.txt")
        with self.assertRaisesRegex(
            BatchValidationError, "parent directory does not exist"
        ):
            FileBatch(self.root).add_move(
                "source.txt", "missing/destination.txt"
            ).preview()

    def test_symbolic_link_source_is_rejected(self) -> None:
        target = self.write("target.txt")
        link = self.root / "link.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not supported")
        with self.assertRaisesRegex(BatchValidationError, "symbolic link"):
            FileBatch(self.root).add_move("link.txt", "archive/link.txt").preview()

    def test_symbolic_link_parent_is_rejected(self) -> None:
        self.write("source.txt")
        link = self.root / "linked_archive"
        try:
            link.symlink_to(self.root / "archive", target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not supported")
        with self.assertRaisesRegex(BatchValidationError, "symbolic link"):
            FileBatch(self.root).add_move(
                "source.txt", "linked_archive/moved.txt"
            ).preview()

    def test_symbolic_link_root_is_rejected(self) -> None:
        link = self.root.parent / f"{self.root.name}-link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not supported")
        try:
            with self.assertRaisesRegex(BatchValidationError, "root must not"):
                FileBatch(link)
        finally:
            link.unlink(missing_ok=True)

    def test_duplicate_sources_are_rejected(self) -> None:
        self.write("source.txt")
        batch = FileBatch(self.root)
        batch.add_move("source.txt", "archive/one.txt")
        batch.add_move("source.txt", "archive/two.txt")
        with self.assertRaisesRegex(BatchValidationError, "more than once"):
            batch.preview()

    def test_duplicate_destinations_are_rejected(self) -> None:
        self.write("one.txt")
        self.write("two.txt")
        batch = FileBatch(self.root)
        batch.add_move("one.txt", "archive/same.txt")
        batch.add_move("two.txt", "archive/same.txt")
        with self.assertRaisesRegex(
            BatchValidationError, "destination is requested more than once"
        ):
            batch.preview()

    def test_chained_moves_are_rejected(self) -> None:
        self.write("one.txt")
        self.write("two.txt")
        batch = FileBatch(self.root)
        batch.add_move("one.txt", "two.txt")
        batch.add_move("two.txt", "archive/two.txt")
        with self.assertRaisesRegex(BatchValidationError, "chained moves"):
            batch.preview()

    def test_source_and_destination_cannot_be_identical(self) -> None:
        self.write("same.txt")
        with self.assertRaisesRegex(BatchValidationError, "identical"):
            FileBatch(self.root).add_move("same.txt", "same.txt").preview()

    def test_dry_run_must_be_boolean(self) -> None:
        with self.assertRaisesRegex(ValueError, "dry_run must be a boolean"):
            FileBatch(self.root).execute(dry_run=1)

    def test_destination_created_after_preview_is_not_overwritten(self) -> None:
        source = self.write("source.txt", b"source")
        destination = self.root / "archive/destination.txt"
        batch = FileBatch(self.root).add_move(
            "source.txt", "archive/destination.txt"
        )
        original_move = FileBatch._move_one

        def create_conflict(move):
            move.destination.write_bytes(b"external")
            return original_move(batch, move)

        with patch.object(FileBatch, "_move_one", side_effect=create_conflict):
            result = batch.execute(dry_run=False)
        self.assertEqual(result.failed_count, 1)
        self.assertTrue(source.exists())
        self.assertEqual(destination.read_bytes(), b"external")

    def test_symlinked_ancestor_added_after_preview_is_rejected(self) -> None:
        source = self.write("source.txt")
        nested = self.root / "archive/nested"
        nested.mkdir()
        batch = FileBatch(self.root).add_move(
            "source.txt", "archive/nested/moved.txt"
        )
        original_move = FileBatch._move_one

        def insert_symlink(batch_instance, move):
            real_directory = self.root / "archive/real"
            nested.rename(real_directory)
            try:
                nested.symlink_to(real_directory, target_is_directory=True)
            except (OSError, NotImplementedError):
                real_directory.rename(nested)
                self.skipTest("symbolic links are not supported")
            return original_move(batch_instance, move)

        with patch.object(
            FileBatch,
            "_move_one",
            side_effect=lambda move: insert_symlink(batch, move),
        ):
            result = batch.execute(dry_run=False)
        self.assertEqual(result.failed_count, 1)
        self.assertTrue(source.exists())
        self.assertFalse((self.root / "archive/real/moved.txt").exists())

    def test_copy_error_removes_partial_destination_and_keeps_source(self) -> None:
        source = self.write("source.txt", b"keep me")
        batch = FileBatch(self.root).add_move(
            "source.txt", "archive/destination.txt"
        )
        with patch(
            "devforge.file_operations.shutil.copyfileobj",
            side_effect=OSError("disk full"),
        ):
            result = batch.execute(dry_run=False)
        self.assertEqual(result.failed_count, 1)
        self.assertTrue(source.exists())
        self.assertFalse((self.root / "archive/destination.txt").exists())

    def test_execution_stops_after_unexpected_failure(self) -> None:
        self.write("one.txt")
        self.write("two.txt")
        self.write("three.txt")
        batch = FileBatch(self.root)
        batch.add_move("one.txt", "archive/one.txt")
        batch.add_move("two.txt", "archive/two.txt")
        batch.add_move("three.txt", "archive/three.txt")
        original_move = FileBatch._move_one
        calls = 0

        def fail_second(move):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated disk error")
            return original_move(batch, move)

        with patch.object(FileBatch, "_move_one", side_effect=fail_second):
            result = batch.execute(dry_run=False)
        self.assertEqual(
            [item.status for item in result.operations],
            ["moved", "failed", "not_attempted"],
        )
        self.assertTrue((self.root / "archive/one.txt").exists())
        self.assertTrue((self.root / "two.txt").exists())
        self.assertTrue((self.root / "three.txt").exists())


if __name__ == "__main__":
    unittest.main()
