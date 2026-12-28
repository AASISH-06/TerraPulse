"""
terrapulse.common.logging_config — Structured logging setup.

Call setup_logging() once at pipeline entry (scripts/run_pipeline.py).
All terrapulse modules obtain a logger via logging.getLogger(__name__).
"""

from __future__ import annotations

import logging
import os
import sys


def setup_logging(level: str | None = None) -> None:
    """
    Configure the root logger for the terrapulse package.

    Log level is resolved in this order:
      1. *level* argument (if provided)
      2. LOG_LEVEL environment variable
      3. Default: INFO

    Format: ISO-8601 timestamp | level | module | message
    """
    resolved_level = (level or os.getenv("LOG_LEVEL", "INFO")).upper()
    numeric_level = getattr(logging, resolved_level, logging.INFO)

    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    datefmt = "%Y-%m-%dT%H:%M:%S"

    logging.basicConfig(
        level=numeric_level,
        format=fmt,
        datefmt=datefmt,
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

    # Suppress overly verbose third-party loggers
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
