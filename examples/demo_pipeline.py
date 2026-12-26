"""Runnable demo: clean the sample orders file end to end.

Run from the project root:
    python3 examples/demo_pipeline.py

It reads sample_data/orders.csv, trims, casts types, parses dates,
dedupes on order_id, validates against a schema, runs data-quality
checks (including a referential check against customers.json), writes
the cleaned output to examples/output/orders_clean.csv, and prints a
summary. The sample data intentionally contains one duplicate row and
one missing amount so the checks have something real to report.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from data_pipeline_toolkit import (  # noqa: E402
    Column, Pipeline, Schema, cast_types, dedupe, parse_dates,
    read_csv, read_json, write_csv,
)
from data_pipeline_toolkit.transform import trim_strings  # noqa: E402


def main() -> int:
    orders = read_csv(ROOT / "sample_data" / "orders.csv")
    customers = read_json(ROOT / "sample_data" / "customers.json")
    customer_ids = [c["customer_id"] for c in customers]

    schema = Schema(columns=[
        Column("order_id", "int", nullable=False, unique=True),
        Column("customer_id", "str", nullable=False),
        Column("order_date", "date", nullable=False),
        Column("amount", "float", nullable=True, min_value=0),
        Column("status", "str", nullable=False,
               allowed_values=["pending", "shipped", "delivered", "cancelled"]),
    ])

    pipeline = (
        Pipeline("orders-clean")
        .add_step("trim", trim_strings)
        .add_step("cast", lambda rows: cast_types(
            rows, {"order_id": "int", "amount": "float"}, on_error="null"))
        .add_step("parse_dates", lambda rows: parse_dates(rows, ["order_date"]))
        .add_step("dedupe", lambda rows: dedupe(rows, ["order_id"], keep="last"))
        .with_schema(schema)
        .with_quality_checks(
            not_null_columns=["order_id", "customer_id"],
            key_columns=["order_id"],
            ranges={"amount": (0, 100000)},
            references={"customer_id": customer_ids},
        )
    )

    result = pipeline.run(orders)
    print(result.summary())

    out_path = ROOT / "examples" / "output" / "orders_clean.csv"
    write_csv(result.rows, out_path,
              fieldnames=["order_id", "customer_id", "order_date", "amount", "status"])
    print(f"\nwrote {len(result.rows)} cleaned rows -> {out_path.relative_to(ROOT)}")

    total = sum(r["amount"] or 0 for r in result.rows if r["status"] != "cancelled")
    print(f"total non-cancelled order value: {total:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
