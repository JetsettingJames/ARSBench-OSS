"""Integration modules for writing benchmark results to various destinations."""

from arsbench.integration.result_writer import (
    FileWriter,
    DatabaseWriter,
    ResultWriter,
    MultiDestinationWriter,
)

__all__ = [
    "ResultWriter",
    "FileWriter",
    "DatabaseWriter",
    "MultiDestinationWriter",
]
