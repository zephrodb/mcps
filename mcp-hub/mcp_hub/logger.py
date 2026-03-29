import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(os.environ.get("MCP_LOG_DIR", "/app/logs"))
LOG_LEVEL = os.environ.get("MCP_LOG_LEVEL", "INFO").upper()
LOG_MAX_BYTES = int(os.environ.get("MCP_LOG_MAX_BYTES", 10 * 1024 * 1024))  # 10 MB
LOG_BACKUP_COUNT = int(os.environ.get("MCP_LOG_BACKUP_COUNT", 5))

_FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"
_initialized = False


def _init_logging() -> None:
    global _initialized
    if _initialized:
        return
    _initialized = True

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

    # Console handler — stdout
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(console)

    # Combined log file
    combined = RotatingFileHandler(
        LOG_DIR / "mcp-hub.log",
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
    )
    combined.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(combined)

    # Error-only log file
    errors = RotatingFileHandler(
        LOG_DIR / "mcp-hub-errors.log",
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
    )
    errors.setLevel(logging.ERROR)
    errors.setFormatter(logging.Formatter(_FORMAT))
    root.addHandler(errors)

    # MCP tool calls log file
    tool_handler = RotatingFileHandler(
        LOG_DIR / "mcp-tools.log",
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
    )
    tool_handler.setFormatter(logging.Formatter(_FORMAT))
    tool_logger = logging.getLogger("mcp.tools")
    tool_logger.addHandler(tool_handler)
    tool_logger.setLevel(logging.DEBUG)

    # Test results log file
    test_handler = RotatingFileHandler(
        LOG_DIR / "mcp-tests.log",
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
    )
    test_handler.setFormatter(logging.Formatter(_FORMAT))
    test_logger = logging.getLogger("mcp.tests")
    test_logger.addHandler(test_handler)
    test_logger.setLevel(logging.DEBUG)


def get_logger(name: str) -> logging.Logger:
    _init_logging()
    return logging.getLogger(name)