"""Tests for benchmark runner."""

from pathlib import Path

import pytest


def test_benchmark_runner_file_exists():
    """Test that BenchmarkRunner file exists."""
    runner_path = Path(__file__).parent.parent.parent / "src/arsbench/runners/benchmark_runner.py"
    assert runner_path.exists(), "BenchmarkRunner file should exist"
    
    # Read file and check for BenchmarkRunner class
    with open(runner_path) as f:
        content = f.read()
        assert "class BenchmarkRunner" in content
        assert "def run" in content
        assert "def _create_tools" in content


@pytest.mark.skip(reason="Requires full SDK imports")
def test_benchmark_runner_integration():
    """Test BenchmarkRunner with real providers (integration test)."""
    pass
