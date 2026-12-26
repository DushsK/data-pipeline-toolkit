"""Tests for the SQLite load target and aggregation helpers.

Run: python3 -m unittest discover -s tests -v
"""

import csv
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_pipeline_toolkit import (  # noqa: E402
    Column, Pipeline, Schema, group_by_aggregate, load_rows,
)
from data_pipeline_toolkit.cli import main as cli_main  # noqa: E402
from data_pipeline_toolkit.ingestion import write_csv  # noqa: E402

SCHEMA = Schema([
    Column("order_id", "int", nullable=False, unique=True),
    Column("customer", "str", nullable=False),
    Column("amount", "float", nullable=False, min_value=0),
])

ROWS = [
    {"order_id": 1, "customer": "Asha", "amount": 499.0},
    {"order_id": 2, "customer": "Rohan", "amount": 1250.5},
    {"order_id": 3, "customer": "Meera", "amount": 299.0},
]


class TestSqliteTarget(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "app.db"

    def tearDown(self):
        self.tmp.cleanup()

    def fetch(self, sql):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def test_insert_creates_table_from_schema(self):
        result = load_rows(self.db, "orders", ROWS, schema=SCHEMA)
        self.assertEqual((result.inserted, result.updated, result.rejected),
                         (3, 0, 0))
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders"), [(3,)])
        self.assertEqual(
            self.fetch("SELECT customer FROM orders WHERE order_id = 2"),
            [("Rohan",)])

    def test_insert_infers_types_without_schema(self):
        result = load_rows(self.db, "t", [{"id": 1, "name": "x", "score": 1.5}])
        self.assertEqual(result.inserted, 1)
        cols = {r[1]: r[2] for r in self.fetch("PRAGMA table_info(t)")}
        self.assertEqual(cols, {"id": "INTEGER", "name": "TEXT",
                                "score": "REAL"})

    def test_upsert_updates_existing_key(self):
        load_rows(self.db, "orders", ROWS, schema=SCHEMA,
                  primary_key="order_id")
        changed = [dict(ROWS[0], amount=599.0),
                   {"order_id": 4, "customer": "Kiran", "amount": 100.0}]
        result = load_rows(self.db, "orders", changed, schema=SCHEMA,
                           primary_key="order_id")
        self.assertEqual((result.inserted, result.updated), (1, 1))
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders"), [(4,)])
        self.assertEqual(
            self.fetch("SELECT amount FROM orders WHERE order_id = 1"),
            [(599.0,)])

    def test_rejects_written_with_reason(self):
        rows = ROWS + [
            {"order_id": 4, "customer": "Bad", "amount": -50.0},
            {"order_id": 5, "customer": None, "amount": 10.0},
        ]
        reject_path = self.dir / "rejects.csv"
        result = load_rows(self.db, "orders", rows, schema=SCHEMA,
                           primary_key="order_id", reject_path=reject_path)
        self.assertEqual((result.inserted, result.rejected), (3, 2))
        self.assertEqual(self.fetch("SELECT COUNT(*) FROM orders"), [(3,)])
        with reject_path.open(newline="") as fh:
            rejects = list(csv.DictReader(fh))
        self.assertEqual(len(rejects), 2)
        self.assertIn("below minimum", rejects[0]["_reject_reason"])
        self.assertIn("null value", rejects[1]["_reject_reason"])
        self.assertEqual(rejects[0]["customer"], "Bad")

    def test_rejects_counted_without_reject_file(self):
        rows = [{"order_id": 1, "customer": "Asha", "amount": -1.0}]
        result = load_rows(self.db, "orders", rows, schema=SCHEMA)
        self.assertEqual((result.inserted, result.rejected), (0, 1))
        self.assertIsNone(result.reject_path)

    def test_pipeline_load_step(self):
        result = (Pipeline("orders")
                  .with_schema(SCHEMA)
                  .load_to_sqlite(str(self.db), "orders",
                                  primary_key="order_id",
                                  reject_path=str(self.dir / "r.csv"))
                  .run(ROWS + [{"order_id": 9, "customer": "X",
                                "amount": -5.0}]))
        self.assertIsNotNone(result.load_result)
        self.assertEqual(result.load_result.inserted, 3)
        self.assertEqual(result.load_result.rejected, 1)
        self.assertIn("load:", result.summary())

    def test_cli_load_command(self):
        csv_path = write_csv(
            [{"order_id": "1", "customer": "Asha", "amount": "499"}],
            self.dir / "in.csv")
        rc = cli_main(["load", str(csv_path), str(self.db), "orders",
                       "--primary-key", "order_id"])
        self.assertEqual(rc, 0)
        self.assertEqual(self.fetch("SELECT customer FROM orders"),
                         [("Asha",)])


class TestGroupByAggregate(unittest.TestCase):
    ROWS = [
        {"city": "Pune", "amount": 100.0},
        {"city": "Pune", "amount": 300.0},
        {"city": "Delhi", "amount": 200.0},
        {"city": "Delhi", "amount": None},
    ]

    def test_sum_count_avg(self):
        out = group_by_aggregate(self.ROWS, ["city"],
                                 {"amount": "sum", "*": "count"})
        self.assertEqual(out[0], {"city": "Pune", "amount_sum": 400.0,
                                  "count": 2})
        self.assertEqual(out[1]["amount_sum"], 200.0)
        avg = group_by_aggregate(self.ROWS, ["city"], {"amount": "avg"})
        self.assertEqual(avg[0]["amount_avg"], 200.0)
        self.assertEqual(avg[1]["amount_avg"], 200.0)  # null skipped

    def test_min_max_and_bad_aggregation(self):
        out = group_by_aggregate(self.ROWS, ["city"], {"amount": "max"})
        self.assertEqual(out[0]["amount_max"], 300.0)
        with self.assertRaises(ValueError):
            group_by_aggregate(self.ROWS, ["city"], {"amount": "median"})


if __name__ == "__main__":
    unittest.main()
