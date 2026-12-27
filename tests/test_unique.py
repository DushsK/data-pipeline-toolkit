"""Regression tests for SQL-like uniqueness checks."""
import unittest

from data_pipeline_toolkit import Pipeline, check_unique, run_quality_checks
from data_pipeline_toolkit.quality import check_duplicates


class TestUnique(unittest.TestCase):
    def test_reports_each_repeated_composite_key_and_occurrence_count(self):
        rows = [
            {"region": "W", "code": 1}, {"region": "E", "code": 1},
            {"region": "W", "code": 1}, {"region": "W", "code": 2},
            {"region": "E", "code": 1}, {"region": "W", "code": 1},
        ]
        findings = check_unique(rows, ["region", "code"])
        self.assertEqual([(f.check, f.column, f.count) for f in findings],
                         [("unique", "region,code", 3), ("unique", "region,code", 2)])
        self.assertIn("('W', 1)", findings[0].message)
        self.assertIn("('E', 1)", findings[1].message)

    def test_distinct_combinations_and_empty_inputs(self):
        rows = [{"a": 1, "b": 2}, {"a": 1, "b": 3}, {"a": 2, "b": 2}]
        self.assertEqual(check_unique(rows, ["a", "b"]), [])
        self.assertEqual(check_unique([], ["a"]), [])
        self.assertEqual(check_unique(rows, []), [])

    def test_null_components_are_skipped_but_falsy_values_are_not(self):
        rows = [{"a": "x", "b": value} for value in (None, None, "", "", " ", " ")]
        rows += [{"a": "x"}, {"a": "x"}, {"b": 1}, {"b": 1}]
        rows += [{"a": "", "b": 2}, {"a": "", "b": 2}]
        self.assertEqual(check_unique(rows, ["a", "b"]), [])
        rows += [{"a": "x", "b": 0}, {"a": "x", "b": 0},
                 {"a": "y", "b": False}, {"a": "y", "b": False}]
        self.assertEqual([f.count for f in check_unique(rows, ["a", "b"])], [2, 2])

    def test_single_column_and_legacy_duplicates_are_distinct(self):
        rows = [{"id": "A"}, {"id": "A"}, {}, {"id": None}]
        [unique] = check_unique(rows, ["id"])
        self.assertEqual((unique.column, unique.count), ("id", 2))
        self.assertIn("('A',)", unique.message)
        [legacy] = check_duplicates(rows, ["id"])
        self.assertEqual((legacy.check, legacy.count), ("duplicates", 2))

    def test_report_and_pipeline_opt_in(self):
        rows = [{"id": 1}, {"id": 1}, {}, {"id": None}]
        self.assertTrue(run_quality_checks(rows).passed)
        report = run_quality_checks(rows, unique_columns=["id"], not_null_columns=["id"])
        self.assertEqual([(f.check, f.count) for f in report.findings],
                         [("nulls", 2), ("unique", 2)])
        self.assertFalse(report.passed)
        self.assertFalse(Pipeline().with_quality_checks(unique_columns=["id"]).run(rows).succeeded)
        self.assertTrue(Pipeline().with_quality_checks(unique_columns=["id"]).run([{}, {}]).succeeded)
        self.assertEqual([f.check for f in run_quality_checks(
            rows, key_columns=["id"], unique_columns=["id"]).findings],
            ["duplicates", "unique"])

    def test_unhashable_keys_are_not_silently_coerced(self):
        with self.assertRaises(TypeError):
            check_unique([{"id": ["A"]}], ["id"])


if __name__ == "__main__":
    unittest.main()
