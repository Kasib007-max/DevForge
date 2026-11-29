"""Tests for directory inventory and duplicate detection."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from devforge.file_inventory import find_duplicates, scan_directory


class ScanDirectoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write(self, relative: str, content: bytes) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_scans_regular_files_and_records_metadata(self) -> None:
        path = self.write("notes.txt", b"hello")
        report = scan_directory(self.root)
        self.assertEqual(len(report.files), 1)
        record = report.files[0]
        self.assertEqual(record.path, path.resolve())
        self.assertEqual(record.size_bytes, 5)
        self.assertEqual(record.sha256, hashlib.sha256(b"hello").hexdigest())
        self.assertGreaterEqual(record.modified_ns, 0)
        self.assertEqual(report.total_size_bytes, 5)

    def test_scans_nested_directories_by_default(self) -> None:
        self.write("nested/deeper/data.bin", b"data")
        report = scan_directory(self.root)
        self.assertEqual([r.path.name for r in report.files], ["data.bin"])

    def test_non_recursive_scan_only_checks_root(self) -> None:
        self.write("top.txt", b"top")
        self.write("nested/child.txt", b"child")
        report = scan_directory(self.root, recursive=False)
        self.assertEqual([r.path.name for r in report.files], ["top.txt"])

    def test_duplicate_files_are_grouped_by_content_not_name(self) -> None:
        self.write("a.txt", b"same bytes")
        self.write("folder/b.bin", b"same bytes")
        self.write("different.txt", b"other bytes")
        report = scan_directory(self.root)
        self.assertEqual(len(report.duplicates), 1)
        group = next(iter(report.duplicates.values()))
        self.assertEqual({record.path.name for record in group}, {"a.txt", "b.bin"})

    def test_same_size_different_content_is_not_duplicate(self) -> None:
        self.write("one.txt", b"cat")
        self.write("two.txt", b"dog")
        self.assertEqual(scan_directory(self.root).duplicates, {})

    def test_empty_files_are_detected_as_duplicates(self) -> None:
        self.write("empty-a", b"")
        self.write("empty-b", b"")
        self.assertEqual(len(scan_directory(self.root).duplicates), 1)

    def test_empty_directory_returns_empty_report(self) -> None:
        report = scan_directory(self.root)
        self.assertEqual(report.files, ())
        self.assertEqual(report.errors, ())
        self.assertEqual(report.total_size_bytes, 0)
        self.assertEqual(report.duplicates, {})

    def test_hidden_files_are_included(self) -> None:
        self.write(".env", b"SECRET=value")
        report = scan_directory(self.root)
        self.assertEqual([record.path.name for record in report.files], [".env"])

    def test_records_are_sorted_by_relative_path(self) -> None:
        self.write("z/file.txt", b"z")
        self.write("a.txt", b"a")
        self.write("m.txt", b"m")
        report = scan_directory(self.root)
        names = [record.path.relative_to(report.root).as_posix() for record in report.files]
        self.assertEqual(names, ["a.txt", "m.txt", "z/file.txt"])

    def test_hashing_uses_configured_chunk_size(self) -> None:
        self.write("large.txt", b"abcdefgh")
        report = scan_directory(self.root, chunk_size=2)
        self.assertEqual(report.files[0].sha256, hashlib.sha256(b"abcdefgh").hexdigest())

    def test_symlinked_files_are_skipped(self) -> None:
        target = self.write("target.txt", b"data")
        link = self.root / "linked.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not supported")
        report = scan_directory(self.root)
        self.assertEqual([record.path.name for record in report.files], ["target.txt"])

    def test_symlinked_directories_are_not_traversed(self) -> None:
        target = self.root / "real"
        target.mkdir()
        (target / "inside.txt").write_text("inside", encoding="utf-8")
        link = self.root / "shortcut"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symbolic links are not supported")
        report = scan_directory(self.root)
        self.assertEqual(len(report.files), 1)
        self.assertEqual(report.files[0].path.parent.name, "real")

    def test_missing_root_raises_file_not_found(self) -> None:
        with self.assertRaises(FileNotFoundError):
            scan_directory(self.root / "missing")

    def test_file_as_root_raises_not_a_directory(self) -> None:
        file_path = self.write("file.txt", b"x")
        with self.assertRaises(NotADirectoryError):
            scan_directory(file_path)

    def test_invalid_chunk_size_is_rejected(self) -> None:
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                scan_directory(self.root, chunk_size=value)

    def test_recursive_must_be_boolean(self) -> None:
        with self.assertRaises(ValueError):
            scan_directory(self.root, recursive=1)

    def test_hash_read_error_is_reported_without_losing_file_record(self) -> None:
        self.write("unreadable.txt", b"content")
        with patch("devforge.file_inventory._hash_file", side_effect=PermissionError("denied")):
            report = scan_directory(self.root)
        self.assertEqual(len(report.files), 1)
        self.assertIsNone(report.files[0].sha256)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("denied", report.errors[0].message)
        self.assertEqual(report.duplicates, {})

    def test_file_changed_during_hash_is_reported(self) -> None:
        path = self.write("changing.txt", b"before")

        def mutate_file(_path: Path, *, chunk_size: int) -> str:
            path.write_bytes(b"after with a different size")
            return hashlib.sha256(b"before").hexdigest()

        with patch("devforge.file_inventory._hash_file", side_effect=mutate_file):
            report = scan_directory(self.root)
        self.assertIsNone(report.files[0].sha256)
        self.assertTrue(any("changed while" in error.message for error in report.errors))

    def test_find_duplicates_ignores_missing_hashes(self) -> None:
        self.write("a.txt", b"same")
        self.write("b.txt", b"same")
        records = list(scan_directory(self.root).files)
        records[0] = replace(records[0], sha256=None)
        self.assertEqual(find_duplicates(records), {})


if __name__ == "__main__":
    unittest.main()
