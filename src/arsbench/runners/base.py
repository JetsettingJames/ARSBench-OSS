"""Base runner protocol and artifacts for ARSBench."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Protocol

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from arsbench.config.schemas import Scenario


class TestOutcome(str, Enum):
    """Outcome classification for a test."""

    TASK_PASS = "task_pass"  # Validator says task succeeded
    TASK_FAIL = "task_fail"  # Validator says task failed
    INFRA_FAIL = "infra_fail"  # Infrastructure failure (429, 503, timeouts after retries)


@dataclass
class BenchmarkArtifacts:
    """Artifacts produced by a benchmark execution."""

    trace_path: Path
    summary: dict
    success: bool
    outcome: TestOutcome | None = None  # None for backward compatibility with old traces


class Runner(Protocol):
    """Protocol for runners that execute agents in scenarios."""

    def run(self, scenario: "Scenario", output_dir: Path) -> BenchmarkArtifacts:
        """
        Execute a scenario and return artifacts.

        Args:
            scenario: Scenario to execute
            output_dir: Directory to write trace and summary files

        Returns:
            BenchmarkArtifacts containing trace path, summary, and success status
        """
        ...


