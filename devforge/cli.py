"""Command-line interface for DevForge."""

import argparse
from collections.abc import Sequence

from devforge.algorithms.searching import binary_search, linear_search
from devforge.algorithms.sorting import merge_sort
from devforge.data_inspection import InspectionError, inspect_csv, inspect_json
from devforge.validation import (
    InputValidationError,
    ensure_sorted_ascending,
    parse_integer,
    parse_integer_list,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="devforge",
        description="Explore practical algorithms and developer utilities.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    sort_parser = commands.add_parser("sort", help="Sort a list of integers.")
    sort_parser.add_argument("values", nargs="+")

    search_parser = commands.add_parser("search", help="Search an integer list.")
    search_parser.add_argument(
        "target", type=lambda raw: parse_integer(raw, field="target")
    )
    search_parser.add_argument("values", nargs="+")
    search_parser.add_argument(
        "--linear",
        action="store_true",
        help="Use linear search instead of binary search.",
    )

    json_parser = commands.add_parser(
        "inspect-json", help="Validate and summarize a JSON document."
    )
    json_parser.add_argument("path", help="Path to a JSON file.")

    csv_parser = commands.add_parser(
        "inspect-csv", help="Summarize rows, columns, and missing CSV values."
    )
    csv_parser.add_argument("path", help="Path to a CSV file.")
    csv_parser.add_argument(
        "--delimiter", default=",", help="One-character field delimiter (default: ',')."
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "inspect-json":
        try:
            report = inspect_json(args.path)
        except InspectionError as exc:
            parser.error(str(exc))
        print(f"JSON: {report.path}")
        print(f"Root type: {report.root_type}")
        print(f"Nodes: {report.total_nodes}")
        print(f"Objects: {report.object_count}")
        print(f"Arrays: {report.array_count}")
        print(f"Scalars: {report.scalar_count}")
        print(f"Null values: {report.null_count}")
        print(f"Maximum depth: {report.max_depth}")
        print(f"Unique keys: {report.unique_key_count}")
        if report.keys:
            print("Keys: " + ", ".join(report.keys))
        return 0

    if args.command == "inspect-csv":
        try:
            report = inspect_csv(args.path, delimiter=args.delimiter)
        except (InspectionError, ValueError) as exc:
            parser.error(str(exc))
        print(f"CSV: {report.path}")
        print(f"Rows: {report.row_count}")
        print(f"Columns: {len(report.headers)}")
        print(f"Size: {report.size_bytes} bytes")
        for column in report.columns:
            print(
                f"{column.name}: {column.inferred_type} "
                f"(non-empty={column.non_empty_values}, "
                f"missing={column.missing_values})"
            )
        return 0

    try:
        values = parse_integer_list(args.values)
    except InputValidationError as exc:
        parser.error(str(exc))

    if args.command == "sort":
        print(*merge_sort(values))
        return 0

    if args.command == "search":
        if args.linear:
            index = linear_search(values, args.target)
        else:
            try:
                ensure_sorted_ascending(values)
            except InputValidationError as exc:
                parser.error(str(exc))
            index = binary_search(values, args.target)

        print(index if index >= 0 else "not found")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
