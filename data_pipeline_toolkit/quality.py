"""Data-quality checks: nulls, duplicates, ranges, referential integrity.

Each check returns structured findings so a pipeline can log, report
or fail on them. This mirrors the checks a data engineer runs after a
load into a warehouse table.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence


@dataclass
class QualityFinding:
    check: str
    column: str | None
    message: str
    count: int = 0


@dataclass
class QualityReport:
    row_count: int
    findings: list[QualityFinding] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.findings

    def summary(self) -> str:
        if self.passed:
            return f"OK: {self.row_count} rows, no quality findings"
        lines = [f"FAILED: {self.row_count} rows, {len(self.findings)} finding(s)"]
        lines += [f"  [{f.check}] {f.column or '-'}: {f.message} (count={f.count})"
                  for f in self.findings]
        return "\n".join(lines)


def _is_null(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def check_nulls(rows: Sequence[Mapping[str, Any]], columns: Iterable[str],
                *, max_null_ratio: float = 0.0) -> list[QualityFinding]:
    """Flag columns whose null ratio exceeds ``max_null_ratio``."""
    findings = []
    total = len(rows)
    for col in columns:
        nulls = sum(1 for r in rows if _is_null(r.get(col)))
        ratio = (nulls / total) if total else 0.0
        if ratio > max_null_ratio:
            findings.append(QualityFinding(
                "nulls", col,
                f"{nulls}/{total} nulls ({ratio:.1%}) exceeds allowed {max_null_ratio:.1%}",
                nulls))
    return findings


def check_duplicates(rows: Sequence[Mapping[str, Any]], key_columns: Sequence[str]
                     ) -> list[QualityFinding]:
    """Flag duplicated combinations of ``key_columns``."""
    keys = [tuple(r.get(c) for c in key_columns) for r in rows]
    dupes = {k: n for k, n in Counter(keys).items() if n > 1}
    if not dupes:
        return []
    extra = sum(n - 1 for n in dupes.values())
    return [QualityFinding(
        "duplicates", ",".join(key_columns),
        f"{len(dupes)} duplicated key(s), {extra} extra row(s)", extra)]


def check_ranges(rows: Sequence[Mapping[str, Any]],
                 ranges: Mapping[str, tuple[float | None, float | None]]
                 ) -> list[QualityFinding]:
    """Flag numeric values outside ``(min, max)`` per column."""
    findings = []
    for col, (low, high) in ranges.items():
        bad = 0
        for r in rows:
            value = r.get(col)
            if _is_null(value) or not isinstance(value, (int, float)):
                continue
            if (low is not None and value < low) or (high is not None and value > high):
                bad += 1
        if bad:
            findings.append(QualityFinding(
                "range", col, f"{bad} value(s) outside [{low}, {high}]", bad))
    return findings


def check_referential(rows: Sequence[Mapping[str, Any]], column: str,
                      reference_values: Iterable[Any]) -> list[QualityFinding]:
    """Flag values in ``column`` that are missing from a reference set."""
    reference = set(reference_values)
    orphans = [r.get(column) for r in rows
               if not _is_null(r.get(column)) and r.get(column) not in reference]
    if not orphans:
        return []
    return [QualityFinding(
        "referential", column,
        f"{len(orphans)} value(s) not found in reference set "
        f"(e.g. {sorted({str(o) for o in orphans})[:3]})", len(orphans))]


def check_row_count(rows: Sequence[Mapping[str, Any]], *, min_rows: int = 1
                    ) -> list[QualityFinding]:
    if len(rows) < min_rows:
        return [QualityFinding("row_count", None,
                               f"expected at least {min_rows} row(s), got {len(rows)}",
                               len(rows))]
    return []


def run_quality_checks(
    rows: Sequence[Mapping[str, Any]],
    *,
    not_null_columns: Iterable[str] = (),
    key_columns: Sequence[str] = (),
    ranges: Mapping[str, tuple[float | None, float | None]] | None = None,
    references: Mapping[str, Iterable[Any]] | None = None,
    min_rows: int = 1,
) -> QualityReport:
    """Run the standard battery of checks and return one report."""
    findings: list[QualityFinding] = []
    findings += check_row_count(rows, min_rows=min_rows)
    findings += check_nulls(rows, not_null_columns)
    if key_columns:
        findings += check_duplicates(rows, key_columns)
    if ranges:
        findings += check_ranges(rows, ranges)
    for col, ref in (references or {}).items():
        findings += check_referential(rows, col, ref)
    return QualityReport(row_count=len(rows), findings=findings)
