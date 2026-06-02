"""Result writer abstraction for writing benchmark results."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from arsbench.tracing.benchmark_result import BenchmarkResult


class ResultWriter(ABC):
    """Abstract base class for writing benchmark results."""

    @abstractmethod
    def write_run(
        self,
        run_record: BenchmarkResult,
        trace_path: Path | None = None,
        output_dir: Path | None = None,
    ) -> dict[str, Any]:
        """
        Write a complete run record to the sink.

        Args:
            run_record: The run record to write
            trace_path: Optional path to trace.jsonl file
            output_dir: Optional output directory (for local file sinks)

        Returns:
            Dictionary with metadata about the write operation (e.g., run_id, paths)
        """
        pass


class FileWriter(ResultWriter):
    """Writes results to local filesystem (current default behavior)."""

    def write_run(
        self,
        run_record: BenchmarkResult,
        trace_path: Path | None = None,
        output_dir: Path | None = None,
    ) -> dict[str, Any]:
        """
        Write run record to local filesystem.

        Args:
            run_record: The run record to write
            trace_path: Path to trace.jsonl (already written by runner)
            output_dir: Output directory (required for this sink)

        Returns:
            Dictionary with local file paths
        """
        if output_dir is None:
            raise ValueError("output_dir is required for FileWriter")

        import json

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Write run_record.json
        run_record_path = output_dir / "run_record.json"
        with open(run_record_path, "w", encoding="utf-8") as f:
            json.dump(run_record.model_dump(), f, indent=2, default=str)

        return {
            "sink": "local_file",
            "run_record_path": str(run_record_path),
            "trace_path": str(trace_path) if trace_path else None,
            "output_dir": str(output_dir),
        }


class DatabaseWriter(ResultWriter):
    """Writes results to Supabase database."""

    def __init__(self, supabase_client: Any):
        """
        Initialize database writer.

        Args:
            supabase_client: Supabase client instance (from supabase-py)
        """
        self.client = supabase_client
        self._supabase_module = None

    def _get_supabase_module(self):
        """Lazy import to avoid circular dependencies."""
        if self._supabase_module is None:
            from arsbench.integration.supabase import SupabaseIntegration

            self._supabase_module = SupabaseIntegration(self.client)
        return self._supabase_module

    def write_run(
        self,
        run_record: BenchmarkResult,
        trace_path: Path | None = None,
        output_dir: Path | None = None,
    ) -> dict[str, Any]:
        """
        Write run record to Supabase.

        Args:
            run_record: The run record to write
            trace_path: Optional path to trace.jsonl for event extraction
            output_dir: Not used for database writer

        Returns:
            Dictionary with Supabase run_id and metadata
        """
        integration = self._get_supabase_module()

        # Write to Supabase (main entry point)
        run_id = integration.write_run_record(run_record, trace_path)

        return {
            "sink": "supabase",
            "run_id": str(run_id),
            "trace_path": str(trace_path) if trace_path else None,
        }


class MultiDestinationWriter(ResultWriter):
    """Writes results to multiple destinations (e.g., local files + database)."""

    def __init__(self, *writers: ResultWriter):
        """
        Initialize multi-destination writer.

        Args:
            *writers: One or more ResultWriter instances to write to
        """
        self.writers = writers

    def write_run(
        self,
        run_record: BenchmarkResult,
        trace_path: Path | None = None,
        output_dir: Path | None = None,
    ) -> dict[str, Any]:
        """
        Write run record to all configured writers.

        Args:
            run_record: The run record to write
            trace_path: Optional path to trace.jsonl
            output_dir: Optional output directory (for local file writers)

        Returns:
            Dictionary with results from all writers
        """
        results = {}
        for i, writer in enumerate(self.writers):
            try:
                writer_result = writer.write_run(run_record, trace_path, output_dir)
                results[f"writer_{i}_{writer.__class__.__name__}"] = writer_result
            except Exception as e:
                # Log error but continue with other writers
                results[f"writer_{i}_{writer.__class__.__name__}_error"] = str(e)

        return {
            "sink": "composite",
            "results": results,
        }
