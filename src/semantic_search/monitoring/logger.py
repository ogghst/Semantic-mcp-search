"""
Structured logging system with JSON formatting and contextual logging.

Provides:
- JSON-formatted logs for machine parsing
- Multiple log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- Contextual logging with request_id, component, operation
- Performance metrics tracking (duration, memory)
- Sensitive data redaction
"""

import json
import logging
import os
import sys
import time
import traceback
import uuid
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from memory_profiler import memory_usage

from ..config import get_settings


class SensitiveDataFilter:
    """Filter to redact sensitive information from logs."""

    SENSITIVE_PATTERNS = [
        ("api_key", r"['\"]?api_?key['\"]?\s*[:=]\s*['\"]?([^'\"]+)['\"]?"),
        ("token", r"['\"]?token['\"]?\s*[:=]\s*['\"]?([^'\"]+)['\"]?"),
        ("password", r"['\"]?password['\"]?\s*[:=]\s*['\"]?([^'\"]+)['\"]?"),
        ("secret", r"['\"]?secret['\"]?\s*[:=]\s*['\"]?([^'\"]+)['\"]?"),
        ("bearer", r"Bearer\s+([A-Za-z0-9\-._~+/]+=*)"),
    ]

    @classmethod
    def redact(cls, message: str) -> str:
        """Redact sensitive information from a message."""
        import re

        redacted = message
        for field_name, pattern in cls.SENSITIVE_PATTERNS:
            redacted = re.sub(
                pattern,
                lambda m: f"[REDACTED {field_name}]",
                redacted,
                flags=re.IGNORECASE
            )
        return redacted


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": SensitiveDataFilter.redact(record.getMessage()),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add extra fields from record
        if hasattr(record, "request_id"):
            log_data["request_id"] = record.request_id
        if hasattr(record, "component"):
            log_data["component"] = record.component
        if hasattr(record, "operation"):
            log_data["operation"] = record.operation
        if hasattr(record, "duration_ms"):
            log_data["duration_ms"] = record.duration_ms
        if hasattr(record, "memory_mb"):
            log_data["memory_mb"] = record.memory_mb

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": SensitiveDataFilter.redact(str(record.exc_info[1])),
                "traceback": SensitiveDataFilter.redact(
                    "".join(traceback.format_exception(*record.exc_info))
                ),
            }

        return json.dumps(log_data)


class StructuredLogger:
    """Structured logger with context management."""

    def __init__(
        self,
        name: str,
        level: Union[str, int] = logging.INFO,
        log_file: Optional[Path] = None,
        enable_console: bool = True,
    ):
        """Initialize structured logger.

        Args:
            name: Logger name
            level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_file: Optional file path for log output
            enable_console: Enable console output
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)

        # Remove existing handlers
        self.logger.handlers.clear()

        # Create JSON formatter
        formatter = JSONFormatter()

        # Console handler
        if enable_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            self.logger.addHandler(console_handler)

        # File handler
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

    def _log_with_context(
        self,
        level: int,
        message: str,
        **context
    ) -> None:
        """Log a message with additional context."""
        extra = {}
        if "request_id" in context:
            extra["request_id"] = context["request_id"]
        if "component" in context:
            extra["component"] = context["component"]
        if "operation" in context:
            extra["operation"] = context["operation"]
        if "duration_ms" in context:
            extra["duration_ms"] = context["duration_ms"]
        if "memory_mb" in context:
            extra["memory_mb"] = context["memory_mb"]

        self.logger.log(level, message, extra=extra)

    def debug(self, message: str, **context) -> None:
        """Log debug message."""
        self._log_with_context(logging.DEBUG, message, **context)

    def info(self, message: str, **context) -> None:
        """Log info message."""
        self._log_with_context(logging.INFO, message, **context)

    def warning(self, message: str, **context) -> None:
        """Log warning message."""
        self._log_with_context(logging.WARNING, message, **context)

    def error(self, message: str, **context) -> None:
        """Log error message."""
        self._log_with_context(logging.ERROR, message, **context)

    def critical(self, message: str, **context) -> None:
        """Log critical message."""
        self._log_with_context(logging.CRITICAL, message, **context)

    def exception(self, message: str, **context) -> None:
        """Log exception with traceback."""
        self.logger.exception(message, extra={"extra": context})


class LoggerContext:
    """Context manager for adding logging context."""

    def __init__(
        self,
        logger: StructuredLogger,
        component: Optional[str] = None,
        operation: Optional[str] = None,
        request_id: Optional[str] = None,
        enable_profiling: bool = False,
    ):
        """Initialize logger context.

        Args:
            logger: Logger instance
            component: Component name (e.g., "indexer", "search")
            operation: Operation name (e.g., "index_file", "search_query")
            request_id: Unique request identifier
            enable_profiling: Enable performance profiling
        """
        self.logger = logger
        self.component = component
        self.operation = operation
        self.request_id = request_id or str(uuid.uuid4())
        self.enable_profiling = enable_profiling
        self.start_time = None
        self.start_memory = None

    def __enter__(self):
        """Enter context and start profiling."""
        self.start_time = time.time()

        if self.enable_profiling:
            # Track initial memory usage
            self.start_memory = memory_usage(-1, interval=0.1, timeout=1)[0]

        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context and log performance metrics."""
        duration_ms = (time.time() - self.start_time) * 1000

        context = {
            "request_id": self.request_id,
            "component": self.component,
            "operation": self.operation,
            "duration_ms": round(duration_ms, 2),
        }

        # Add memory usage if profiling enabled
        if self.enable_profiling and self.start_memory:
            end_memory = memory_usage(-1, interval=0.1, timeout=1)[0]
            context["memory_mb"] = round(end_memory - self.start_memory, 2)

        if exc_type is not None:
            # Log exception
            self.logger.error(
                f"{self.operation} failed",
                **context,
                exception_type=exc_type.__name__,
                exception_message=str(exc_val),
            )
        else:
            # Log completion
            self.logger.info(
                f"{self.operation} completed",
                **context,
            )


# Global logger registry
_loggers: Dict[str, StructuredLogger] = {}


def get_logger(
    name: str,
    component: Optional[str] = None,
) -> StructuredLogger:
    """Get or create a structured logger.

    Args:
        name: Logger name
        component: Optional component name for context

    Returns:
        StructuredLogger instance
    """
    if name not in _loggers:
        settings = get_settings()

        # Determine log file path
        log_file = None
        if settings.paths.logs_dir:
            log_file = Path(settings.paths.logs_dir) / f"{name}.jsonl"

        # Create logger
        _loggers[name] = StructuredLogger(
            name=name,
            level=getattr(logging, settings.log_level.upper()),
            log_file=log_file,
            enable_console=True,
        )

    return _loggers[name]


def log_duration(logger: Optional[StructuredLogger] = None):
    """Decorator to log function execution duration.

    Args:
        logger: Logger instance (uses get_logger if None)

    Example:
        @log_duration()
        def my_function():
            ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            nonlocal logger
            if logger is None:
                logger = get_logger(func.__module__)

            start_time = time.time()
            start_memory = None

            try:
                # Profile memory if available
                start_memory = memory_usage(-1, interval=0.1, timeout=1)[0]
            except Exception:
                pass

            try:
                result = func(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000

                context = {
                    "component": func.__module__,
                    "operation": func.__name__,
                    "duration_ms": round(duration_ms, 2),
                }

                if start_memory:
                    end_memory = memory_usage(-1, interval=0.1, timeout=1)[0]
                    context["memory_mb"] = round(end_memory - start_memory, 2)

                logger.info(f"{func.__name__} completed", **context)
                return result

            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                logger.error(
                    f"{func.__name__} failed",
                    component=func.__module__,
                    operation=func.__name__,
                    duration_ms=round(duration_ms, 2),
                    error=str(e),
                )
                raise

        return wrapper
    return decorator


@contextmanager
def log_context(
    logger: StructuredLogger,
    operation: str,
    component: Optional[str] = None,
    **kwargs
):
    """Context manager for logging operation lifecycle.

    Args:
        logger: Logger instance
        operation: Operation name
        component: Component name
        **kwargs: Additional context

    Example:
        with log_context(logger, "index_file", component="indexer", file_path="test.py"):
            # Do work
            ...
    """
    request_id = str(uuid.uuid4())

    # Log start
    start_time = time.time()
    logger.info(
        f"Starting {operation}",
        request_id=request_id,
        component=component,
        operation=operation,
        **kwargs
    )

    try:
        yield request_id

        # Log success
        duration_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Completed {operation}",
            request_id=request_id,
            component=component,
            operation=operation,
            duration_ms=round(duration_ms, 2),
        )

    except Exception as e:
        # Log failure
        duration_ms = (time.time() - start_time) * 1000
        logger.error(
            f"Failed {operation}",
            request_id=request_id,
            component=component,
            operation=operation,
            duration_ms=round(duration_ms, 2),
            error=str(e),
        )
        raise
