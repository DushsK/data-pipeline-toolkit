"""Declarative schema definition and row validation.

A schema is a list of :class:`Column` definitions. Validation checks
presence, nullability, type and simple value constraints, collecting
every problem instead of failing on the first one - the way an ETL
reject report should behave.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Iterable, Mapping, Sequence

_TYPE_CHECKS = {
    "str": lambda v: isinstance(v, str),
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "float": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "bool": lambda v: isinstance(v, bool),
    "date": lambda v: isinstance(v, (date, datetime)),
    "any": lambda v: True,
}


@dataclass
class ValidationError:
    """One validation problem, tied to a row and column."""

    row_index: int
    column: str
    message: str

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"row {self.row_index}, column {self.column!r}: {self.message}"


@dataclass
class Column:
    """Definition of one expected column."""

    name: str
    type: str = "any"
    nullable: bool = True
    unique: bool = False
    min_value: float | None = None
    max_value: float | None = None
    allowed_values: Sequence[Any] | None = None
    pattern: str | None = None

    def __post_init__(self) -> None:
        if self.type not in _TYPE_CHECKS:
            raise ValueError(
                f"Unknown type {self.type!r}; expected one of {sorted(_TYPE_CHECKS)}"
            )


@dataclass
class Schema:
    """An ordered collection of columns, plus strictness options."""

    columns: list[Column] = field(default_factory=list)
    allow_extra_columns: bool = True

    @property
    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]

    def column(self, name: str) -> Column | None:
        for col in self.columns:
            if col.name == name:
                return col
        return None


def _is_null(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def validate_rows(rows: Iterable[Mapping[str, Any]], schema: Schema) -> list[ValidationError]:
    """Validate rows against a schema and return all problems found."""
    errors: list[ValidationError] = []
    seen_unique: dict[str, set[Any]] = {c.name: set() for c in schema.columns if c.unique}

    for idx, row in enumerate(rows):
        if not schema.allow_extra_columns:
            for key in row:
                if schema.column(key) is None:
                    errors.append(ValidationError(idx, key, "unexpected column"))
        for col in schema.columns:
            if col.name not in row:
                errors.append(ValidationError(idx, col.name, "column missing"))
                continue
            value = row[col.name]
            if _is_null(value):
                if not col.nullable:
                    errors.append(ValidationError(idx, col.name, "null value not allowed"))
                continue
            if not _TYPE_CHECKS[col.type](value):
                errors.append(
                    ValidationError(idx, col.name, f"expected {col.type}, got {type(value).__name__}")
                )
                continue
            if col.allowed_values is not None and value not in col.allowed_values:
                errors.append(ValidationError(idx, col.name, f"value {value!r} not in allowed set"))
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if col.min_value is not None and value < col.min_value:
                    errors.append(ValidationError(idx, col.name, f"value {value} below minimum {col.min_value}"))
                if col.max_value is not None and value > col.max_value:
                    errors.append(ValidationError(idx, col.name, f"value {value} above maximum {col.max_value}"))
            if col.pattern is not None and isinstance(value, str):
                if not re.fullmatch(col.pattern, value):
                    errors.append(ValidationError(idx, col.name, f"value {value!r} does not match pattern"))
            if col.unique:
                bucket = seen_unique[col.name]
                if value in bucket:
                    errors.append(ValidationError(idx, col.name, f"duplicate value {value!r} for unique column"))
                bucket.add(value)
    return errors
