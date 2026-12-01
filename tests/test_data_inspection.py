"""Tests for JSON and CSV inspection helpers."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from devforge import InspectionError, inspect_csv, inspect_json
from devforge.cli import main


class InspectionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def write(self, name: str, content: str, *, encoding: str = "utf-8") -> Path:
        path = self.root / name
        path.write_text(content, encoding=encoding)
        return path


class InspectJsonTests(InspectionTestCase):
    def test_summarizes_nested_document(self) -> None:
        path = self.write(
            "data.json",
            json.dumps({"users": [{"id": 1, "active": True}, {"id": None}], "meta": {}}),
        )
        report = inspect_json(path)
        self.assertEqual(report.root_type, "object")
        self.assertEqual(report.object_count, 4)
        self.assertEqual(report.array_count, 1)
        self.assertEqual(report.scalar_count, 3)
        self.assertEqual(report.null_count, 1)
        self.assertEqual(report.total_nodes, 8)
        self.assertEqual(report.max_depth, 3)
        self.assertEqual(report.keys, ("active", "id", "meta", "users"))
        self.assertEqual(report.unique_key_count, 4)

    def test_accepts_scalar_root(self) -> None:
        path = self.write("scalar.json", "42")
        report = inspect_json(path)
        self.assertEqual(report.root_type, "number")
        self.assertEqual(report.total_nodes, 1)
        self.assertEqual(report.max_depth, 0)

    def test_accepts_utf8_bom(self) -> None:
        path = self.write("bom.json", '{"ok": true}', encoding="utf-8-sig")
        self.assertEqual(inspect_json(path).root_type, "object")

    def test_reports_json_line_and_column(self) -> None:
        path = self.write("broken.json", '{\n  "name": }\n')
        with self.assertRaisesRegex(InspectionError, r"line 2, column"):
            inspect_json(path)

    def test_rejects_non_standard_nan_constant(self) -> None:
        path = self.write("nan.json", '{"value": NaN}')
        with self.assertRaisesRegex(InspectionError, "not a valid JSON value"):
            inspect_json(path)

    def test_enforces_maximum_depth(self) -> None:
        path = self.write("deep.json", '{"a": {"b": 1}}')
        with self.assertRaisesRegex(InspectionError, "maximum depth of 1"):
            inspect_json(path, max_depth=1)

    def test_rejects_invalid_depth_argument(self) -> None:
        path = self.write("valid.json", "null")
        for depth in (-1, True, 1.5):
            with self.subTest(depth=depth), self.assertRaises(ValueError):
                inspect_json(path, max_depth=depth)

    def test_reports_missing_file(self) -> None:
        with self.assertRaisesRegex(InspectionError, "could not inspect JSON"):
            inspect_json(self.root / "missing.json")


class InspectCsvTests(InspectionTestCase):
    def test_profiles_rows_and_columns(self) -> None:
        path = self.write(
            "people.csv",
            "name,age,active,score,note\n"
            "Ada,36,true,98.5,hello\n"
            "Linus,,false,100,\n"
            "Grace,42,true,,  \n",
        )
        report = inspect_csv(path)
        self.assertEqual(report.headers, ("name", "age", "active", "score", "note"))
        self.assertEqual(report.row_count, 3)
        self.assertEqual(len(report.columns), 5)
        self.assertEqual(report.columns[0].inferred_type, "text")
        self.assertEqual(report.columns[1].inferred_type, "integer")
        self.assertEqual(report.columns[1].missing_values, 1)
        self.assertEqual(report.columns[2].inferred_type, "boolean")
        self.assertEqual(report.columns[3].inferred_type, "number")
        self.assertEqual(report.columns[3].missing_values, 1)
        self.assertEqual(report.columns[4].missing_values, 2)
        self.assertEqual(report.columns[4].inferred_type, "text")

    def test_empty_data_rows_are_supported(self) -> None:
        report = inspect_csv(self.write("empty-rows.csv", "a,b\n"))
        self.assertEqual(report.row_count, 0)
        self.assertEqual([column.inferred_type for column in report.columns], ["empty", "empty"])

    def test_does_not_treat_unicode_superscripts_as_integers(self) -> None:
        report = inspect_csv(self.write("unicode.csv", "value\n²\n"))
        self.assertEqual(report.columns[0].inferred_type, "text")

    def test_supports_custom_delimiter(self) -> None:
        report = inspect_csv(self.write("data.tsv", "name\tcount\nA\t2\n"), delimiter="\t")
        self.assertEqual(report.row_count, 1)
        self.assertEqual(report.columns[1].inferred_type, "integer")

    def test_supports_quoted_commas_and_newlines(self) -> None:
        report = inspect_csv(
            self.write("quoted.csv", 'name,note\nAda,"hello, world"\nLinus,"two\nlines"\n')
        )
        self.assertEqual(report.row_count, 2)
        self.assertEqual(report.columns[1].text_values, 2)

    def test_accepts_utf8_bom(self) -> None:
        report = inspect_csv(self.write("bom.csv", "name\nAda\n", encoding="utf-8-sig"))
        self.assertEqual(report.headers, ("name",))

    def test_rejects_empty_file(self) -> None:
        with self.assertRaisesRegex(InspectionError, "is empty"):
            inspect_csv(self.write("empty.csv", ""))

    def test_rejects_blank_header(self) -> None:
        with self.assertRaisesRegex(InspectionError, "empty column"):
            inspect_csv(self.write("blank.csv", "name,,age\nAda,x,2\n"))

    def test_reports_malformed_quoted_header(self) -> None:
        with self.assertRaisesRegex(InspectionError, "invalid CSV"):
            inspect_csv(self.write("broken-header.csv", '"unterminated\n'))

    def test_rejects_duplicate_headers(self) -> None:
        with self.assertRaisesRegex(InspectionError, "duplicate column"):
            inspect_csv(self.write("duplicate.csv", "name,name\nAda,Grace\n"))

    def test_rejects_inconsistent_row_width(self) -> None:
        with self.assertRaisesRegex(InspectionError, "record 2 has 1 fields; expected 2"):
            inspect_csv(self.write("ragged.csv", "a,b\nonly-one\n"))

    def test_rejects_invalid_delimiter(self) -> None:
        path = self.write("valid.csv", "a,b\n1,2\n")
        for delimiter in ("", "::", "\n"):
            with self.subTest(delimiter=delimiter), self.assertRaises(ValueError):
                inspect_csv(path, delimiter=delimiter)

    def test_rejects_unknown_encoding(self) -> None:
        path = self.write("valid.csv", "a,b\n1,2\n")
        with self.assertRaisesRegex(InspectionError, "could not inspect CSV"):
            inspect_csv(path, encoding="not-a-real-encoding")

    def test_reports_missing_file(self) -> None:
        with self.assertRaisesRegex(InspectionError, "could not inspect CSV"):
            inspect_csv(self.root / "missing.csv")


class InspectionCliTests(InspectionTestCase):
    def test_inspect_json_command_prints_summary(self) -> None:
        path = self.write("data.json", '{"items": [1, 2]}')
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main(["inspect-json", str(path)])
        self.assertEqual(result, 0)
        self.assertIn("Root type: object", output.getvalue())
        self.assertIn("Arrays: 1", output.getvalue())

    def test_inspect_csv_command_prints_column_summary(self) -> None:
        path = self.write("data.csv", "name,age\nAda,36\nLinus,\n")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main(["inspect-csv", str(path)])
        self.assertEqual(result, 0)
        self.assertIn("Rows: 2", output.getvalue())
        self.assertIn("age: integer", output.getvalue())
        self.assertIn("missing=1", output.getvalue())


if __name__ == "__main__":
    unittest.main()
