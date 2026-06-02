"""Tests for Anthropic provider."""

from pathlib import Path

import pytest


def test_anthropic_provider_file_exists():
    """Test that AnthropicProvider file exists."""
    provider_path = Path(__file__).parent.parent.parent / "src/arsbench/runners/providers/anthropic_provider.py"
    assert provider_path.exists(), "AnthropicProvider file should exist"


@pytest.mark.skip(reason="Requires Claude Agent SDK which may not be installed")
def test_anthropic_provider_implements_base_provider():
    """Test that AnthropicProvider implements BaseProvider (integration test)."""
    # This will be tested via integration tests with the full runner
    pass
