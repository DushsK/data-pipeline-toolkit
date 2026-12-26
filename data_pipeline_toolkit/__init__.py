"""Data Pipeline Toolkit - a personal ETL utility library.

Original code written by Vivek Bhamboo. Started December 2026.
Standard-library only: ingestion, schema validation, data-quality
checks, transformations, SQL building, and incremental-load tracking.
"""

from .ingestion import read_csv, read_json, read_json_lines, write_csv, write_json
from .schema import Column, Schema, ValidationError, validate_rows
from .quality import QualityReport, run_quality_checks
from .transform import dedupe, cast_types, parse_dates, rename_columns, filter_rows
from .sql_builder import SelectQuery, build_insert, quote_identifier
from .watermark import WatermarkStore
from .pipeline import Pipeline, PipelineResult

__version__ = "0.1.0"

__all__ = [
    "read_csv", "read_json", "read_json_lines", "write_csv", "write_json",
    "Column", "Schema", "ValidationError", "validate_rows",
    "QualityReport", "run_quality_checks",
    "dedupe", "cast_types", "parse_dates", "rename_columns", "filter_rows",
    "SelectQuery", "build_insert", "quote_identifier",
    "WatermarkStore", "Pipeline", "PipelineResult",
    "__version__",
]
