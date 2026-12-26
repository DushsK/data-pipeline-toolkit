"""Small, safe SQL builder helpers.

Identifiers are validated and quoted; values are always returned as
bind parameters, never interpolated - the same discipline used when
generating load SQL for a warehouse such as Snowflake.
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")


def quote_identifier(name: str) -> str:
    """Validate and double-quote a table/column identifier."""
    if not _IDENT.match(name):
        raise ValueError(f"unsafe SQL identifier: {name!r}")
    return ".".join(f'"{part}"' for part in name.split("."))


class SelectQuery:
    """Fluent builder for a parameterised SELECT statement."""

    def __init__(self, table: str, columns: Sequence[str] = ("*",)):
        self._table = table
        self._columns = list(columns)
        self._where: list[str] = []
        self._params: list[Any] = []
        self._order_by: list[str] = []
        self._limit: int | None = None
        self._joins: list[str] = []

    def where(self, column: str, operator: str, value: Any) -> "SelectQuery":
        if operator not in ("=", "!=", "<", "<=", ">", ">=", "LIKE"):
            raise ValueError(f"unsupported operator {operator!r}")
        self._where.append(f"{quote_identifier(column)} {operator} ?")
        self._params.append(value)
        return self

    def where_in(self, column: str, values: Sequence[Any]) -> "SelectQuery":
        if not values:
            raise ValueError("where_in needs at least one value")
        placeholders = ", ".join("?" for _ in values)
        self._where.append(f"{quote_identifier(column)} IN ({placeholders})")
        self._params.extend(values)
        return self

    def where_between(self, column: str, low: Any, high: Any) -> "SelectQuery":
        self._where.append(f"{quote_identifier(column)} BETWEEN ? AND ?")
        self._params.extend([low, high])
        return self

    def join(self, table: str, left: str, right: str, *, kind: str = "INNER") -> "SelectQuery":
        if kind.upper() not in ("INNER", "LEFT", "RIGHT", "FULL"):
            raise ValueError(f"unsupported join kind {kind!r}")
        self._joins.append(
            f"{kind.upper()} JOIN {quote_identifier(table)} "
            f"ON {quote_identifier(left)} = {quote_identifier(right)}")
        return self

    def order_by(self, column: str, *, descending: bool = False) -> "SelectQuery":
        self._order_by.append(quote_identifier(column) + (" DESC" if descending else " ASC"))
        return self

    def limit(self, count: int) -> "SelectQuery":
        if count < 0:
            raise ValueError("limit must be non-negative")
        self._limit = count
        return self

    def build(self) -> tuple[str, list[Any]]:
        cols = ", ".join("*" if c == "*" else quote_identifier(c) for c in self._columns)
        sql = f"SELECT {cols} FROM {quote_identifier(self._table)}"
        if self._joins:
            sql += " " + " ".join(self._joins)
        if self._where:
            sql += " WHERE " + " AND ".join(self._where)
        if self._order_by:
            sql += " ORDER BY " + ", ".join(self._order_by)
        if self._limit is not None:
            sql += f" LIMIT {int(self._limit)}"
        return sql, list(self._params)


def build_insert(table: str, rows: Sequence[Mapping[str, Any]],
                 columns: Sequence[str] | None = None) -> tuple[str, list[Any]]:
    """Build a multi-row parameterised INSERT for ``rows``."""
    if not rows:
        raise ValueError("build_insert needs at least one row")
    cols = list(columns) if columns else list(rows[0].keys())
    col_sql = ", ".join(quote_identifier(c) for c in cols)
    one = "(" + ", ".join("?" for _ in cols) + ")"
    sql = f"INSERT INTO {quote_identifier(table)} ({col_sql}) VALUES " + ", ".join(
        one for _ in rows)
    params: list[Any] = []
    for row in rows:
        params.extend(row.get(c) for c in cols)
    return sql, params


def build_merge_hint(target: str, source: str, key_columns: Sequence[str],
                     update_columns: Sequence[str]) -> str:
    """Return a Snowflake-style MERGE skeleton for an upsert load.

    This is a template for review, not executed SQL - bind values and
    column lists must be checked before running it in a warehouse.
    """
    on = " AND ".join(
        f"t.{quote_identifier(k)} = s.{quote_identifier(k)}" for k in key_columns)
    updates = ", ".join(
        f"t.{quote_identifier(c)} = s.{quote_identifier(c)}" for c in update_columns)
    insert_cols = ", ".join(quote_identifier(c) for c in list(key_columns) + list(update_columns))
    insert_vals = ", ".join(
        f"s.{quote_identifier(c)}" for c in list(key_columns) + list(update_columns))
    return (
        f"MERGE INTO {quote_identifier(target)} t\n"
        f"USING {quote_identifier(source)} s\n"
        f"ON {on}\n"
        f"WHEN MATCHED THEN UPDATE SET {updates}\n"
        f"WHEN NOT MATCHED THEN INSERT ({insert_cols}) VALUES ({insert_vals});"
    )
