"""Source package initialization"""

import logging


def configure_logging(level: int = logging.INFO, fmt: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s") -> None:
	"""Configure the root logger used across the package."""
	logging.basicConfig(level=level, format=fmt, force=True)


def get_logger(name: str | None = None) -> logging.Logger:
	"""Return a logger instance configured for the package."""
	return logging.getLogger(name or __name__)


__all__ = ["configure_logging", "get_logger"]

__version__ = "1.0.0"
