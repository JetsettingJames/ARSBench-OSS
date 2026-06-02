"""Tests for OpenAI provider."""

from pathlib import Path

import pytest


def test_openai_provider_file_exists():
    """Test that OpenAIProvider file exists."""
    provider_path = Path(__file__).parent.parent.parent / "src/arsbench/runners/providers/openai_provider.py"
    assert provider_path.exists(), "OpenAIProvider file should exist"


@pytest.mark.skip(reason="Requires OpenAI SDK which has SSL import issues in sandbox")
def test_openai_provider_implements_base_provider():
    """Test that OpenAIProvider implements BaseProvider (integration test)."""
    # This will be tested via integration tests with the full runner
    pass
