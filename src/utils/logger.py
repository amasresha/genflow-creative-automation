"""Structured logging setup with request tracking"""
import logging
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class RequestIDFilter(logging.Filter):
    """Filter to add request ID to log records"""

    def __init__(self, request_id: str):
        super().__init__()
        self.request_id = request_id

    def filter(self, record):
        record.request_id = self.request_id
        return True


class StructuredFormatter(logging.Formatter):
    """JSON formatter for structured logging"""

    def format(self, record):
        log_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }

        # Add request ID if available
        if hasattr(record, 'request_id'):
            log_data['request_id'] = record.request_id

        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)

        return json.dumps(log_data)


def setup_logger(name: str = "genflow", log_dir: Optional[Path] = None,
                level: str = "INFO") -> logging.Logger:
    """Setup structured logger with console and file handlers"""

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    # Clear existing handlers
    logger.handlers.clear()

    # Console handler with colored output
    console_handler = logging.StreamHandler(sys.stdout)
    console_format = logging.Formatter(
        '\033[36m%(asctime)s\033[0m - \033[32m%(name)s\033[0m - '
        '\033[33m%(levelname)s\033[0m - [\033[35m%(request_id)s\033[0m] - %(message)s',
        datefmt='%H:%M:%S'
    )
    console_handler.setFormatter(console_format)

    # File handler with JSON format
    if log_dir:
        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)

        log_file = log_dir / f"genflow_{datetime.now():%Y%m%d}.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(StructuredFormatter())
        logger.addHandler(file_handler)

    logger.addHandler(console_handler)

    # Prevent duplicate logs from propagating to parent loggers
    logger.propagate = False

    return logger


def get_logger(name: str) -> logging.Logger:
    """Get logger by name"""
    return logging.getLogger(name)