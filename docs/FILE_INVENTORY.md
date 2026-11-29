# File Inventory and Duplicate Detection

DevForge can inspect a directory tree, record metadata for regular files, and
find byte-for-byte duplicates without changing or deleting anything.

## Quick start

```python
from devforge import scan_directory

report = scan_directory("./downloads")

print(f"Files: {len(report.files)}")
print(f"Total size: {report.total_size_bytes:,} bytes")

for record in report.files:
    relative_path = record.path.relative_to(report.root)
    print(f"{record.size_bytes:>10}  {relative_path}")

for digest, duplicates in report.duplicates.items():
    print(f"Duplicate group ({digest[:12]}…):")
    for record in duplicates:
        print(f"  {record.path.relative_to(report.root)}")
```

Use `recursive=False` to inspect only the requested directory, or set
`chunk_size` to tune the amount of data read at a time:

```python
report = scan_directory("./project", recursive=False, chunk_size=64 * 1024)
```

## Public API

- `scan_directory(root, recursive=True, chunk_size=1048576)` returns an
  `InventoryReport`. The root must exist and be a directory.
- `FileRecord` stores an absolute path, byte size, nanosecond modification
  timestamp, and SHA-256 digest.
- `InventoryReport.files` is a deterministic tuple sorted by path relative
  to the scan root.
- `InventoryReport.total_size_bytes` sums the sizes of inventoried files.
- `InventoryReport.duplicates` maps each repeated digest to its matching
  `FileRecord` objects.
- `find_duplicates(records)` can group any iterable of file records.
- `ScanError` records a path and a readable message for a non-fatal scan
  problem.

A file that could not be hashed is still included in `files`, but its
`sha256` is `None`. Such a file is excluded from duplicate groups. Check
`report.errors` before relying on a report as complete.

## Safety and behavior

- The scanner is read-only: it never renames, moves, or deletes files.
- SHA-256 is calculated incrementally, so hashing a large file does not load
  the whole file into memory.
- Symbolic links to files and directories are skipped. This prevents a scan
  from following links outside the selected tree or looping through linked
  directories.
- Hidden files are included; non-regular filesystem entries are skipped.
- A file that changes while it is being hashed is reported with no digest,
  rather than being treated as a reliable duplicate candidate.
- File read and directory traversal errors are collected in `report.errors`
  so other accessible files can still be inventoried.
- A missing root raises `FileNotFoundError`; a non-directory root raises
  `NotADirectoryError`.

## Complexity

For *n* files containing *B* total bytes, scanning takes O(B + n log n) time:
the bytes are read once for hashing, then records are sorted for stable output.
The inventory and digest groups use O(n) memory, while the hash buffer uses
O(chunk_size) memory. Duplicate detection after scanning is O(n) average time.

This utility identifies duplicate content; it deliberately does not decide
which copy should be removed. Destructive cleanup belongs in a separate,
explicitly confirmed workflow.
