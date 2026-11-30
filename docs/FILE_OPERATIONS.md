# Safe Batch File Operations

`FileBatch` plans and applies multiple file moves inside one selected directory
root. It is designed for cleanup and reorganization scripts where seeing the
full plan before changing files is important.

## Quick start

```python
from devforge import FileBatch

batch = FileBatch("./downloads")
batch.add_move("report.pdf", "archive/report.pdf")
batch.add_move("photo-01.jpg", "photos/2026/photo-01.jpg")

# Preview is the default: no files are changed.
preview = batch.execute()
for operation in preview.operations:
    print(operation.status, operation.source, "->", operation.destination)

# Apply only after reviewing the preview.
result = batch.execute(dry_run=False)
print(f"Moved {result.moved_count} file(s)")
if not result.ok:
    for operation in result.operations:
        if operation.status == "failed":
            print("Failed:", operation.source, operation.message)
```

All destination parent directories must already exist. Create them yourself
before planning the batch; `FileBatch` never creates directories implicitly.

## Public API

- `FileBatch(root)` requires an existing directory and rejects a symbolic-link
  root.
- `add_move(source, destination)` adds one move and returns the batch so calls
  can be chained. Both paths must be relative to `root`.
- `preview()` validates every request and returns immutable `PlannedMove`
  objects containing absolute source and destination paths.
- `execute(dry_run=True)` returns a `BatchResult`. The default is a dry run;
  pass `dry_run=False` to apply the plan.
- `BatchResult.operations` contains one `MoveResult` per requested operation.
  Status is `dry_run`, `moved`, `failed`, or `not_attempted`.
- `moved_count`, `failed_count`, and `ok` summarize the result.
- `BatchValidationError` explains why a plan was rejected before execution.

## Safety rules

- Every path must remain relative to the selected root. Absolute paths and
  parent traversal (`..`) are rejected.
- Only regular files can be moved. Symbolic links in source paths, destination
  parent paths, and the root are rejected.
- Existing destinations are never overwritten. Destination creation uses
  exclusive-create semantics, so a file that appears after preview is also
  treated as a conflict.
- Every requested move is checked before the first move begins. A missing
  source, duplicate source/destination, invalid path, or existing destination
  rejects the entire plan without changing any file.
- Chained moves and rename cycles are not supported. Use distinct source and
  destination paths for each operation.
- Files are copied in chunks to the destination and the source is removed only
  after the copy and source-stability checks succeed. Standard file metadata is
  copied where the platform supports it.
- If an unexpected I/O error occurs during application, execution stops. Moves
  already completed remain completed; the failed operation is marked `failed`
  and later ones are marked `not_attempted`. A batch is not a filesystem-wide
  transaction, so keep backups for important data.

The tool protects against common path mistakes and destination conflicts, but
it cannot prevent another process from changing the same files concurrently.
Avoid running two file-management jobs against the same tree at once.

## Example: bulk renaming

A rename is a move whose destination is in the same directory:

```python
batch = FileBatch("./photos")
for old_name, new_name in [
    ("IMG_1001.jpg", "trip-001.jpg"),
    ("IMG_1002.jpg", "trip-002.jpg"),
]:
    batch.add_move(old_name, new_name)

print(batch.execute())  # preview only
# batch.execute(dry_run=False)  # uncomment after checking the plan
```

## Complexity

Planning takes O(m) filesystem checks for *m* requested moves, plus O(m)
additional memory for the plan and conflict sets. Applying moves takes O(B)
time for *B* total bytes copied and O(1) application memory per file because
content is streamed rather than loaded in full.
