# JSON and CSV Inspection

DevForge provides read-only tools for checking JSON documents and profiling
CSV tables. Both use only the Python standard library.

## JSON quick start

    from devforge import inspect_json

    report = inspect_json("settings.json")
    print(report.root_type)
    print(report.total_nodes)
    print(report.keys)

The report includes the root value type, total nodes, object and array counts,
scalar and null counts, maximum nesting depth, and the sorted set of unique
object keys. The root value has depth zero, so a scalar JSON document has a
maximum depth of zero.

JSON is parsed by Python's standard-library decoder, which loads the document
into memory. The structural summary uses an iterative walk. A configurable
maximum depth prevents unexpectedly deep documents from being accepted:

    report = inspect_json("large-document.json", max_depth=80)

Invalid JSON raises InspectionError with the line and column when the decoder
can provide them. Non-standard constants such as NaN and Infinity are rejected.

## CSV quick start

    from devforge import inspect_csv

    report = inspect_csv("people.csv")
    print(f"Rows: {report.row_count}")
    for column in report.columns:
        print(
            column.name,
            column.inferred_type,
            column.non_empty_values,
            column.missing_values,
        )

CSV files are processed one record at a time. Memory use for the profile is
proportional to the number of columns, not the number of rows. UTF-8 with an
optional byte-order mark is the default encoding.

Use a different one-character delimiter for tab-separated or other delimited
files:

    report = inspect_csv("people.tsv", delimiter="\t")

Each column reports non-empty and missing values, plus counts of integer,
decimal, boolean, and text values. The inferred type is deliberately
conservative:

- integer: all non-empty values are whole numbers
- number: values contain integers and decimals only
- decimal: all non-empty values are decimal numbers
- boolean: all non-empty values are true or false
- text: all non-empty values are text
- mixed: more than one incompatible category is present
- empty: every data cell is empty or whitespace

Empty and whitespace-only cells count as missing. Duplicate or blank headers
and records with a different number of fields raise InspectionError instead
of silently shifting data into the wrong columns. Quoted delimiters and
quoted newlines are supported by Python's CSV parser.

## Command-line usage

After installing the project, inspect a JSON file or CSV table with:

    devforge inspect-json sample.json
    devforge inspect-csv sample.csv
    devforge inspect-csv sample.tsv --delimiter $'\t'

The JSON command prints document structure. The CSV command prints row and
column counts, inferred types, and missing-value totals. The commands never
modify the input files.

## Public API

- inspect_json(path, max_depth=1000) returns JsonInspection.
- inspect_csv(path, delimiter=",", encoding="utf-8-sig") returns CSVInspection.
- InspectionError reports unreadable files, invalid JSON or CSV, malformed
  headers, and inconsistent CSV row widths.
- JsonInspection and CSVInspection are immutable summary records.
- CSVColumnInspection exposes per-column counts and its inferred_type.

Both tools are read-only. JSON inspection has memory proportional to the
document size because it uses the standard-library decoder. CSV inspection
streams rows and keeps only per-column counters, using O(columns) additional
memory. No third-party packages are required.
