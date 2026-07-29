"""Structured JSON logging for the whole pipeline."""
from __future__ import annotations

import sys

from loguru import logger

from superfood.utils.config import get_settings


def configure_logging() -> None:
    settings = get_settings()
    logger.remove()
    logger.add(
        sys.stdout,
        level=settings.log_level,
        serialize=True,  # JSON lines so it ships nicely to Loki / CloudWatch
        backtrace=False,
        diagnose=False,
        enqueue=True,
    )


__all__ = ["configure_logging", "logger"]
