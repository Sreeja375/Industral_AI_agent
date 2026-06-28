"""
IndustrialBrain AI — Logging Setup (Loguru)
"""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

from backend.config import settings


def setup_logging() -> None:
    """Configure loguru logger for the application."""
    logger.remove()  # Remove default handler

    # Console handler — coloured
    logger.add(
        sys.stderr,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> — "
            "<level>{message}</level>"
        ),
        level=settings.LOG_LEVEL,
        colorize=True,
    )

    # File handler — JSON-like rotation
    log_path = settings.log_path
    logger.add(
        str(log_path),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} — {message}",
        level=settings.LOG_LEVEL,
        rotation="10 MB",
        retention="30 days",
        compression="zip",
    )

    logger.info(f"Logging initialised → {log_path}")
