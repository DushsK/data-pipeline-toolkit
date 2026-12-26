"""A tiny pipeline runner that chains extract -> transform -> validate.

Each step is a callable taking and returning ``list[dict]`` rows. The
runner records row counts and timing per step and can stop the run
when schema validation or quality checks fail.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from .config import get_logger
from .quality import QualityReport, run_quality_checks
from .schema import Schema, ValidationError, validate_rows
from .sqlite_target import LoadResult, load_rows

Row = dict[str, Any]
Step = Callable[[list[Row]], list[Row]]


@dataclass
class StepResult:
    name: str
    rows_in: int
    rows_out: int
    seconds: float


@dataclass
class PipelineResult:
    rows: list[Row]
    steps: list[StepResult] = field(default_factory=list)
    validation_errors: list[ValidationError] = field(default_factory=list)
    quality_report: QualityReport | None = None
    load_result: LoadResult | None = None

    @property
    def succeeded(self) -> bool:
        if self.validation_errors:
            return False
        if self.quality_report is not None and not self.quality_report.passed:
            return False
        return True

    def summary(self) -> str:
        lines = ["Pipeline run:"]
        for step in self.steps:
            lines.append(f"  {step.name}: {step.rows_in} -> {step.rows_out} rows "
                         f"({step.seconds:.3f}s)")
        lines.append(f"  validation errors: {len(self.validation_errors)}")
        if self.quality_report is not None:
            lines.append("  quality: " + self.quality_report.summary().replace("\n", "\n  "))
        if self.load_result is not None:
            lines.append(f"  load: {self.load_result.summary()}")
        lines.append(f"  result: {'SUCCESS' if self.succeeded else 'FAILED'}")
        return "\n".join(lines)


class Pipeline:
    """Chain of named transformation steps with optional validation."""

    def __init__(self, name: str = "pipeline"):
        self.name = name
        self._steps: list[tuple[str, Step]] = []
        self._schema: Schema | None = None
        self._quality_kwargs: dict[str, Any] = {}
        self._load_kwargs: dict[str, Any] | None = None
        self._logger = get_logger(f"pipeline.{name}")

    def add_step(self, name: str, func: Step) -> "Pipeline":
        self._steps.append((name, func))
        return self

    def with_schema(self, schema: Schema) -> "Pipeline":
        self._schema = schema
        return self

    def with_quality_checks(self, **kwargs: Any) -> "Pipeline":
        self._quality_kwargs = kwargs
        return self

    def load_to_sqlite(self, db_path: str, table: str, **kwargs: Any) -> "Pipeline":
        """After the steps, load rows into SQLite (see sqlite_target).

        Extra kwargs (``primary_key``, ``reject_path``) are passed to
        :func:`load_rows`; the pipeline schema is used for validation
        unless ``schema`` is given explicitly.
        """
        self._load_kwargs = {"db_path": db_path, "table": table, **kwargs}
        return self

    def run(self, rows: Sequence[Mapping[str, Any]]) -> PipelineResult:
        current: list[Row] = [dict(r) for r in rows]
        result = PipelineResult(rows=current)
        self._logger.info("starting %s with %d rows", self.name, len(current))
        for name, func in self._steps:
            started = time.perf_counter()
            rows_in = len(current)
            current = func(current)
            elapsed = time.perf_counter() - started
            result.steps.append(StepResult(name, rows_in, len(current), elapsed))
            self._logger.info("step %s: %d -> %d rows", name, rows_in, len(current))
        result.rows = current
        if self._schema is not None:
            result.validation_errors = validate_rows(current, self._schema)
        if self._quality_kwargs:
            result.quality_report = run_quality_checks(current, **self._quality_kwargs)
        if self._load_kwargs is not None:
            load_kwargs = dict(self._load_kwargs)
            load_kwargs.setdefault("schema", self._schema)
            result.load_result = load_rows(rows=current, **load_kwargs)
        self._logger.info("finished %s: %s", self.name,
                          "SUCCESS" if result.succeeded else "FAILED")
        return result
