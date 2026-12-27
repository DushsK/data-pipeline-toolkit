"""Optional conversions between toolkit rows and pandas DataFrames."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Mapping, Sequence

if TYPE_CHECKING:
    import pandas as pd


def _require_pandas():
    try:
        import pandas
    except ModuleNotFoundError as exc:
        if exc.name != "pandas":
            raise
        raise ImportError(
            "The pandas adapter requires pandas. Install it with "
            "'python -m pip install pandas'."
        ) from exc
    return pandas


def rows_to_dataframe(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Convert toolkit rows to a DataFrame using pandas' dtype inference."""
    pandas = _require_pandas()
    return pandas.DataFrame.from_records(rows)


def dataframe_to_rows(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert a DataFrame to row dictionaries, excluding its index.

    Values follow pandas' records conversion, including its missing-value
    and dtype conventions.
    """
    _require_pandas()
    return frame.to_dict(orient="records")
