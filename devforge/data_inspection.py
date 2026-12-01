"""Read-only inspection helpers for JSON documents and CSV tables."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class InspectionError(ValueError):
    """Raised when a JSON or CSV file cannot be inspected safely."""


@dataclass(frozen=True, slots=True)
class JsonInspection:
    """A compact structural summary of one JSON document."""

    path: Path
    root_type: str
    total_nodes: int
    object_count: int
    array_count: int
    scalar_count: int
    null_count: int
    max_depth: int
    keys: tuple[str, ...]

    @property
    def unique_key_count(self) -> int:
        """Number of distinct object keys found anywhere in the document."""
        return len(self.keys)


@dataclass(frozen=True, slots=True)
class CSVColumnInspection:
    """Value and missing-data counts for one CSV column."""

    name: str
    non_empty_values: int
    missing_values: int
    integer_values: int
    decimal_values: int
    boolean_values: int
    text_values: int

    @property
    def inferred_type(self) -> str:
        """Return a conservative type inferred from all non-empty cells."""
        present = {
            name
            for name, count in (
                ("integer", self.integer_values),
                ("decimal", self.decimal_values),
                ("boolean", self.boolean_values),
                ("text", self.text_values),
            )
            if count
        }
        if not present:
            return "empty"
        if present <= {"integer", "decimal"}:
            return "integer" if present == {"integer"} else "number"
        if len(present) == 1:
            return next(iter(present))
        return "mixed"


@dataclass(frozen=True, slots=True)
class CSVInspection:
    """Streaming summary of a CSV file and its columns."""

    path: Path
    headers: tuple[str, ...]
    row_count: int
    columns: tuple[CSVColumnInspection, ...]
    delimiter: str
    size_bytes: int


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    return type(value).__name__


def _reject_non_standard_constant(value: str) -> None:
    raise ValueError(f"{value} is not a valid JSON value")


def inspect_json(
    path: str | Path,
    *,
    max_depth: int = 1000,
) -> JsonInspection:
    """Validate and summarize a JSON file without changing it.

    The document is parsed into memory by the standard-library JSON decoder.
    The subsequent structural walk is iterative, so it does not add another
    layer of Python recursion. The root value has depth zero.
    """
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 0:
        raise ValueError("max_depth must be a non-negative integer")

    file_path = Path(path).expanduser()
    try:
        with file_path.open("r", encoding="utf-8-sig") as stream:
            value = json.load(stream, parse_constant=_reject_non_standard_constant)
    except json.JSONDecodeError as exc:
        raise InspectionError(
            f"invalid JSON in {file_path} at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        ) from exc
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise InspectionError(f"could not inspect JSON file {file_path}: {exc}") from exc

    object_count = 0
    array_count = 0
    scalar_count = 0
    null_count = 0
    total_nodes = 0
    actual_max_depth = 0
    keys: set[str] = set()
    pending: list[tuple[Any, int]] = [(value, 0)]

    while pending:
        current, depth = pending.pop()
        if depth > max_depth:
            raise InspectionError(
                f"JSON nesting exceeds the configured maximum depth of {max_depth}"
            )
        total_nodes += 1
        actual_max_depth = max(actual_max_depth, depth)

        if isinstance(current, dict):
            object_count += 1
            keys.update(current)
            pending.extend((child, depth + 1) for child in current.values())
        elif isinstance(current, list):
            array_count += 1
            pending.extend((child, depth + 1) for child in current)
        else:
            scalar_count += 1
            if current is None:
                null_count += 1

    return JsonInspection(
        path=file_path.resolve(),
        root_type=_json_type(value),
        total_nodes=total_nodes,
        object_count=object_count,
        array_count=array_count,
        scalar_count=scalar_count,
        null_count=null_count,
        max_depth=actual_max_depth,
        keys=tuple(sorted(keys)),
    )


def _classify_cell(value: str) -> str:
    token = value.strip()
    if token.casefold() in {"true", "false"}:
        return "boolean"
    try:
        int(token, 10)
    except ValueError:
        pass
    else:
        return "integer"
    try:
        number = float(token)
    except ValueError:
        return "text"
    if math.isfinite(number):
        return "decimal"
    return "text"


def inspect_csv(
    path: str | Path,
    *,
    delimiter: str = ",",
    encoding: str = "utf-8-sig",
) -> CSVInspection:
    """Inspect a CSV file in one pass while keeping memory proportional to columns.

    The first record is treated as the header. Empty cells (including cells
    containing only whitespace) count as missing. Every data record must have
    exactly the same number of fields as the header.
    """
    if not isinstance(delimiter, str) or len(delimiter) != 1 or delimiter in "\r\n":
        raise ValueError("delimiter must be exactly one non-newline character")
    if not isinstance(encoding, str) or not encoding.strip():
        raise ValueError("encoding must be a non-empty string")

    file_path = Path(path).expanduser()
    try:
        with file_path.open("r", encoding=encoding, newline="") as stream:
            reader = csv.reader(stream, delimiter=delimiter, strict=True)
            try:
                headers = next(reader)
            except StopIteration:
                raise InspectionError(f"CSV file {file_path} is empty") from None
            except csv.Error as exc:
                raise InspectionError(
                    f"invalid CSV in {file_path} near line {reader.line_num}: {exc}"
                ) from exc

            if not headers or all(not header.strip() for header in headers):
                raise InspectionError(f"CSV file {file_path} has no header columns")
            blank_headers = [
                str(index + 1) for index, header in enumerate(headers) if not header.strip()
            ]
            if blank_headers:
                raise InspectionError(
                    "CSV header contains empty column name(s) at position(s): "
                    + ", ".join(blank_headers)
                )
            header_counts = Counter(headers)
            duplicates = sorted(
                header for header, count in header_counts.items() if count > 1
            )
            if duplicates:
                raise InspectionError(
                    "CSV header contains duplicate column name(s): "
                    + ", ".join(repr(name) for name in duplicates)
                )

            counts = [
                {
                    "non_empty": 0,
                    "missing": 0,
                    "integer": 0,
                    "decimal": 0,
                    "boolean": 0,
                    "text": 0,
                }
                for _ in headers
            ]
            row_count = 0
            try:
                for row in reader:
                    row_count += 1
                    if len(row) != len(headers):
                        raise InspectionError(
                            f"CSV record {row_count + 1} has {len(row)} fields; "
                            f"expected {len(headers)}"
                        )
                    for index, value in enumerate(row):
                        if not value.strip():
                            counts[index]["missing"] += 1
                            continue
                        category = _classify_cell(value)
                        counts[index]["non_empty"] += 1
                        counts[index][category] += 1
            except csv.Error as exc:
                raise InspectionError(
                    f"invalid CSV in {file_path} near line {reader.line_num}: {exc}"
                ) from exc
    except InspectionError:
        raise
    except (OSError, UnicodeError, LookupError) as exc:
        raise InspectionError(f"could not inspect CSV file {file_path}: {exc}") from exc

    columns = tuple(
        CSVColumnInspection(
            name=header,
            non_empty_values=counts[index]["non_empty"],
            missing_values=counts[index]["missing"],
            integer_values=counts[index]["integer"],
            decimal_values=counts[index]["decimal"],
            boolean_values=counts[index]["boolean"],
            text_values=counts[index]["text"],
        )
        for index, header in enumerate(headers)
    )
    try:
        size_bytes = file_path.stat().st_size
    except OSError as exc:
        raise InspectionError(f"could not read CSV metadata for {file_path}: {exc}") from exc

    return CSVInspection(
        path=file_path.resolve(),
        headers=tuple(headers),
        row_count=row_count,
        columns=columns,
        delimiter=delimiter,
        size_bytes=size_bytes,
    )
