"""Configuration and logging helpers."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any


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
