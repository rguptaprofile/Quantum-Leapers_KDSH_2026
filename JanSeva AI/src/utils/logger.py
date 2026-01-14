from __future__ import annotations

import logging
import os
import sys
from logging.config import dictConfig
from typing import Optional

try:
    from loguru import logger as _loguru_logger  # type: ignore
    LOGURU_AVAILABLE = True
except ImportError:  # pragma: no cover
    _loguru_logger = None
    LOGURU_AVAILABLE = False

_DEFAULT_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s - %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_CONFIGURED = False

if not LOGURU_AVAILABLE:
    logging.basicConfig(level=logging.INFO, format=_DEFAULT_FORMAT, datefmt=_DATE_FORMAT)

def configure_logging(log_dir: str = "logs") -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return

    os.makedirs(log_dir, exist_ok=True)

    if LOGURU_AVAILABLE:
        _loguru_logger.remove()
        _loguru_logger.add(
            sys.stdout,
            format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
                   "<level>{level: <8}</level> | "
                   "<cyan>{name}</cyan>:<cyan>{function}</cyan> - "
                   "<level>{message}</level>",
            level="INFO",
        )
        _loguru_logger.add(
            os.path.join(log_dir, "app.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
            level="INFO",
            rotation="500 MB",
            retention="10 days",
        )
        _loguru_logger.add(
            os.path.join(log_dir, "error.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
            level="ERROR",
            rotation="500 MB",
            retention="10 days",
        )
    else:
        dictConfig(
            {
                "version": 1,
                "disable_existing_loggers": False,
                "formatters": {
                    "plain": {
                        "format": _DEFAULT_FORMAT,
                        "datefmt": _DATE_FORMAT,
                    }
                },
                "handlers": {
                    "console": {
                        "class": "logging.StreamHandler",
                        "formatter": "plain",
                        "level": "INFO",
                        "stream": "ext://sys.stdout",
                    },
                    "app_file": {
                        "class": "logging.handlers.RotatingFileHandler",
                        "formatter": "plain",
                        "level": "INFO",
                        "filename": os.path.join(log_dir, "app.log"),
                        "maxBytes": 524288000,
                        "backupCount": 5,
                    },
                    "error_file": {
                        "class": "logging.handlers.RotatingFileHandler",
                        "formatter": "plain",
                        "level": "ERROR",
                        "filename": os.path.join(log_dir, "error.log"),
                        "maxBytes": 524288000,
                        "backupCount": 5,
                    },
                },
                "root": {"level": "INFO", "handlers": ["console", "app_file", "error_file"]},
            }
        )
    _CONFIGURED = True

def get_logger(name: Optional[str] = None):
    if LOGURU_AVAILABLE:
        return _loguru_logger
    return logging.getLogger(name or "JanSevaAI")