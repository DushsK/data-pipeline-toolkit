"""Regression tests for the optional quality checks."""
import unittest
from datetime import date, datetime

from data_pipeline_toolkit import Pipeline, run_quality_checks
from data_pipeline_toolkit import quality


class TestFreshness(unittest.TestCase):
    def test_latest_date_on_threshold_passes_regardless_of_order(self):
        for rows in [
            [{"day": "2026-12-01"}, {"day": date(2026, 12, 23)}],
            [{"day": datetime(2026, 12, 23, 8)}, {"day": "2026-12-01"}],
        ]:
            with self.subTest(rows=rows):
                self.assertEqual(quality.check_freshness(rows, "day", max_age_days=3,
                                                as_of="2026-12-26"), [])

    def test_stale_latest_reports_age_and_count(self):
        rows = [{"day": "2026-12-19"}, {"day": date(2026, 12, 20)}, {"day": None}]
        [finding] = quality.check_freshness(rows, "day", max_age_days=3,
                                    as_of=date(2026, 12, 26))
        self.assertEqual((finding.check, finding.column, finding.count), ("freshness", "day", 2))
        self.assertIn("2026-12-20", finding.message)
        self.assertIn("6 day", finding.message)

    def test_missing_data_never_passes_freshness(self):
        for rows in ([], [{"day": None}, {}, {"day": " "}]):
            with self.subTest(rows=rows):
                [finding] = quality.check_freshness(rows, "day", max_age_days=3, as_of="2026-12-26")
                self.assertEqual(finding.check, "freshness")
                self.assertIn("no valid date", finding.message)

    def test_invalid_and_future_dates_are_not_silently_accepted(self):
        rows = [{"day": "2026-12-26"}, {"day": "2026-02-30"},
                {"day": 20261226}, {"day": "2026-12-27"}]
        [finding] = quality.check_freshness(rows, "day", max_age_days=0, as_of="2026-12-26")
        self.assertEqual(finding.count, 3)
        self.assertIn("invalid", finding.message)

    def test_bad_configuration_rejected(self):
        for days in (-1, True, 1.5):
            with self.subTest(days=days), self.assertRaises(ValueError):
                quality.check_freshness([], "day", max_age_days=days, as_of="2026-12-26")
        with self.assertRaises(ValueError):
            quality.check_freshness([], "day", max_age_days=1, as_of="yesterday")
        with self.assertRaises(ValueError):
            run_quality_checks([], freshness={"day": 1})


class TestAllowedValues(unittest.TestCase):
    def test_counts_each_unexpected_value(self):
        rows = [{"state": "ok"}, {"state": "bad"}, {"state": "bad"},
                {"state": 7}, {"state": None}, {}, {"state": " "}]
        [finding] = quality.check_allowed_values(rows, {"state": ["ok"]})
        self.assertEqual((finding.check, finding.column, finding.count),
                         ("allowed_values", "state", 3))
        self.assertIn("'bad': 2", finding.message)
        self.assertIn("7: 1", finding.message)

    def test_pass_empty_and_unhashable_values(self):
        self.assertEqual(quality.check_allowed_values([], {"state": []}), [])
        self.assertEqual(quality.check_allowed_values([{"state": "ok"}, {}], {"state": ["ok"]}), [])
        rows = [{"data": ["a"]}, {"data": ["b"]}, {"data": ["b"]}]
        [finding] = quality.check_allowed_values(rows, {"data": [["a"]]})
        self.assertEqual(finding.count, 2)

    def test_checks_integrate_with_report_and_pipeline(self):
        rows = [{"day": "2026-12-01", "state": "new"}]
        opts = dict(freshness={"day": 3}, as_of="2026-12-26",
                    allowed_values={"state": ["ok"]})
        report = run_quality_checks(rows, **opts)
        self.assertEqual([f.check for f in report.findings], ["freshness", "allowed_values"])
        self.assertFalse(report.passed)
        self.assertIn("FAILED", report.summary())
        self.assertFalse(Pipeline().with_quality_checks(**opts).run(rows).succeeded)


if __name__ == "__main__":
    unittest.main()
