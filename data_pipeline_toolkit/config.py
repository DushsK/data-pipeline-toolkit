"""Configuration and logging helpers."""

from __future__ import annotations

import json
import logging
import os
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .pipeline import Pipeline


def get_logger(name: str = "data_pipeline_toolkit", level: str | int = "INFO") -> logging.Logger:
    """Return a logger with a consistent, timestamped format."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(handler)
        logger.propagate = False
    logger.setLevel(level)
    return logger


class Config:
    """Simple layered config: defaults < JSON file < environment.

    Environment variables use the prefix ``DPT_`` (e.g. ``DPT_OUTPUT_DIR``).
    """

    def __init__(self, defaults: dict[str, Any] | None = None,
                 config_file: str | Path | None = None):
        self._values: dict[str, Any] = dict(defaults or {})
        if config_file and Path(config_file).exists():
            with open(config_file, encoding="utf-8") as fh:
                self._values.update(json.load(fh))
        for key, value in os.environ.items():
            if key.startswith("DPT_"):
                self._values[key[4:].lower()] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self._values.get(key, default)

    def require(self, key: str) -> Any:
        if key not in self._values:
            raise KeyError(f"missing required config key: {key}")
        return self._values[key]

    def as_dict(self) -> dict[str, Any]:
        return dict(self._values)


def load_pipeline_config(path: str | Path) -> Pipeline:
    """Build a pipeline from a JSON object with an optional name and steps.

    Only the four supported transformation operations are accepted. Invalid
    step definitions raise ValueError at load time, before rows are processed.
    File and JSON decoding errors are propagated to the caller.
    """
    # Pipeline imports get_logger from this module, so defer the import.
    from .pipeline import Pipeline
    from .transform import cast_types, dedupe, rename_columns, trim_strings

    with open(path, encoding="utf-8") as fh:
        config = json.load(fh)
    if not isinstance(config, dict):
        raise ValueError("pipeline config must be an object")
    unknown = config.keys() - {"name", "steps"}
    if unknown:
        raise ValueError(f"unknown config field(s): {', '.join(sorted(unknown))}")
    name = config.get("name", "pipeline")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("name must be a non-empty string")
    steps = config.get("steps")
    if not isinstance(steps, list):
        raise ValueError("steps must be a list")

    allowed_fields = {
        "trim": set(),
        "cast_types": {"casts", "on_error"},
        "dedupe": {"key_columns", "keep"},
        "rename_columns": {"mapping"},
    }
    pipeline = Pipeline(name)
    for index, step in enumerate(steps, start=1):
        prefix = f"step {index}"
        if not isinstance(step, dict):
            raise ValueError(f"{prefix}: must be an object")
        op = step.get("op")
        if not isinstance(op, str):
            raise ValueError(f"{prefix}: op must be a string")
        if op not in allowed_fields:
            raise ValueError(f"{prefix}: unknown operation {op!r}")
        unexpected = step.keys() - {"op"} - allowed_fields[op]
        if unexpected:
            raise ValueError(f"{prefix}: unexpected field(s): {', '.join(sorted(unexpected))}")

        if op == "trim":
            func = trim_strings
        elif op == "cast_types":
            casts = step.get("casts")
            if not isinstance(casts, dict) or any(
                    target not in ("str", "int", "float", "bool")
                    for target in casts.values()):
                raise ValueError(f"{prefix}: casts must map columns to str, int, float or bool")
            on_error = step.get("on_error", "raise")
            if on_error not in ("raise", "null"):
                raise ValueError(f"{prefix}: on_error must be 'raise' or 'null'")
            func = partial(cast_types, casts=casts, on_error=on_error)
        elif op == "dedupe":
            key_columns = step.get("key_columns")
            if key_columns is not None and (not isinstance(key_columns, list) or
                                            not all(isinstance(c, str) for c in key_columns)):
                raise ValueError(f"{prefix}: key_columns must be a list of strings or null")
            keep = step.get("keep", "first")
            if keep not in ("first", "last"):
                raise ValueError(f"{prefix}: keep must be 'first' or 'last'")
            func = partial(dedupe, key_columns=key_columns, keep=keep)
        else:  # rename_columns
            mapping = step.get("mapping")
            if not isinstance(mapping, dict) or not all(isinstance(v, str) for v in mapping.values()):
                raise ValueError(f"{prefix}: mapping must map column names to strings")
            func = partial(rename_columns, mapping=mapping)
        pipeline.add_step(op, func)
    return pipeline
