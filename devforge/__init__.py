"""DevForge: practical algorithms and developer utilities."""

from devforge.config import ConfigError, load_config
from devforge.file_inventory import (
    FileRecord,
    InventoryReport,
    ScanError,
    find_duplicates,
    scan_directory,
)
from devforge.logging_utils import JsonLogFormatter, configure_logging

__version__ = "0.1.0"

__all__ = [
    "ConfigError",
    "FileRecord",
    "InventoryReport",
    "JsonLogFormatter",
    "ScanError",
    "configure_logging",
    "find_duplicates",
    "load_config",
    "scan_directory",
    "__version__",
]
