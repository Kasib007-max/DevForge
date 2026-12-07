# Practical Workflows and Performance Notes

This guide combines DevForge utilities into small, realistic workflows. All
examples use the public API and Python standard library; optional development
tools are not required at runtime.

## 1. Inspect a data drop before processing it

Start with a read-only inventory, then profile a CSV file. Review scan errors
before treating the inventory as complete.

```python
from pathlib import Path

from devforge import inspect_csv, scan_directory

incoming = Path("./incoming")
inventory = scan_directory(incoming)

print(f"{len(inventory.files)} files, {inventory.total_size_bytes:,} bytes")
if inventory.errors:
    for error in inventory.errors:
        print(f"Could not inspect {error.path}: {error.message}")

for record in inventory.files:
    print(record.path.relative_to(inventory.root), record.size_bytes)

csv_path = incoming / "customers.csv"
if csv_path.is_file():
    profile = inspect_csv(csv_path)
    print(f"{profile.row_count} rows, {len(profile.headers)} columns")
    for column in profile.columns:
        print(
            f"{column.name}: {column.inferred_type}; "
            f"{column.missing_values} missing"
        )
```

Both operations are read-only. Inventory hashing reads file content in chunks;
CSV inspection processes one record at a time and retains per-column counters.

## 2. Load settings and emit structured logs

Keep defaults in code, environment-specific values in a JSON file, and secrets
out of committed configuration files. Environment variables override the JSON
file, which overrides defaults.

```python
from devforge import configure_logging, load_config

defaults = {
    "service": {"name": "import-worker", "debug": False},
    "batch": {"size": 500},
}

settings = load_config(
    "settings.json",
    defaults=defaults,
    env_prefix="IMPORTER",
)
logger = configure_logging(
    logger_name="import-worker",
    level="DEBUG" if settings["service"]["debug"] else "INFO",
)

logger.info(
    "Configuration loaded",
    extra={
        "service": settings["service"]["name"],
        "batch_size": settings["batch"]["size"],
    },
)
```

For example, `IMPORTER__BATCH__SIZE=1000` overrides the nested batch size.
Values that look like JSON scalars are parsed as their corresponding types.
The defaults mapping defines allowed keys and expected types; unknown keys and
type mismatches raise `ConfigError`.

## 3. Preview file moves before applying them

Use a batch to prepare a reorganization, inspect the complete plan, and only
then execute it. Destination directories must already exist.

```python
from devforge import FileBatch

batch = FileBatch("./incoming")
batch.add_move("customers.csv", "processed/customers.csv")
batch.add_move("orders.csv", "processed/orders.csv")

preview = batch.execute()  # dry-run is the default
for operation in preview.operations:
    print(operation.status, operation.source, "->", operation.destination)

# After reviewing the preview and ensuring backups are available:
# result = batch.execute(dry_run=False)
```

The operation is deliberately not executed in this example. Existing
destinations, invalid paths, and duplicate requests are rejected during
planning. A batch is not a filesystem-wide transaction: completed moves are
not automatically rolled back if a later I/O operation fails.

## 4. Use the command line for quick checks

After installing DevForge (for example, `python -m pip install -e .`):

```console
devforge --help
devforge sort 8 3 5 1
devforge search 5 1 3 5 8
devforge inspect-json settings.json
devforge inspect-csv incoming/customers.csv
```

Binary search requires the input values to be sorted in ascending order.
Use `devforge search --linear TARGET VALUES...` when the input is not sorted.

## Performance reference

Let *n* be the number of values or records, *m* the number of planned file
moves, *B* the total bytes read or copied, and *c* the number of CSV columns.

| Operation | Typical time | Additional memory | Notes |
|---|---:|---:|---|
| Linear search | O(n) | O(1) | Works with unsorted input |
| Binary search | O(log n) | O(1) | Requires ascending sorted input |
| Merge sort | O(n log n) | O(n) | Stable; allocates merge buffers |
| CSV inspection | O(B) | O(c) | Streams records; counters per column |
| JSON inspection | O(B + n) | O(n) | Decoder loads the document; iterative summary walk |
| File inventory | O(B + n log n) | O(n + chunk size) | Hashes bytes incrementally, then sorts records |
| Batch planning | O(m) | O(m) | Validates all requested moves before execution |
| Applying file moves | O(B) | O(1) buffer per file | Streams file contents; destination must not exist |

These are algorithmic growth rates, not timing guarantees. Actual performance
depends on storage, filesystem metadata latency, file sizes, Python version,
and available memory. For large datasets, measure with representative input
on the target machine rather than extrapolating from tiny examples.

## Development checks

From the repository root, install the optional development tools and run:

```bash
python -m pip install -e ".[dev]"
ruff check .
ruff format --check .
python -m unittest discover -s tests -v
coverage run -m unittest discover -s tests -v
coverage report --show-missing
```

See [CI and code quality](CI.md), [coverage](COVERAGE.md), and
[releasing](RELEASING.md) for the automated workflows.
