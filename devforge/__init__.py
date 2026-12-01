"""DevForge: practical algorithms and developer utilities."""

from devforge.config import ConfigError, load_config
from devforge.data_inspection import (
    CSVColumnInspection,
    CSVInspection,
    InspectionError,
    JsonInspection,
    inspect_csv,
    inspect_json,
)
from devforge.file_inventory import (
    FileRecord,
    InventoryReport,
    ScanError,
    find_duplicates,
    scan_directory,
)
from devforge.file_operations import (
    BatchResult,
    BatchValidationError,
    FileBatch,
    MoveResult,
    PlannedMove,
)
from devforge.logging_utils import JsonLogFormatter, configure_logging

__version__ = "0.1.0"

__all__ = [
    "BatchResult",
    "BatchValidationError",
    "CSVColumnInspection",
    "CSVInspection",
    "ConfigError",
    "FileBatch",
    "FileRecord",
    "InspectionError",
    "InventoryReport",
    "JsonInspection",
    "JsonLogFormatter",
    "MoveResult",
    "PlannedMove",
    "ScanError",
    "configure_logging",
    "find_duplicates",
    "inspect_csv",
    "inspect_json",
    "load_config",
    "scan_directory",
    "__version__",
]
