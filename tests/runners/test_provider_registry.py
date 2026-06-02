"""Tests for provider registry."""

from pathlib import Path

import pytest


def test_provider_registry_file_exists():
    """Test that provider_registry file exists."""
    registry_path = Path(__file__).parent.parent.parent / "src/arsbench/runners/provider_registry.py"
    assert registry_path.exists(), "provider_registry file should exist"
    
    # Read file and check for get_provider function
    with open(registry_path) as f:
        content = f.read()
        assert "def get_provider" in content
        assert "OpenAIProvider" in content
        assert "AnthropicProvider" in content


@pytest.mark.skip(reason="Requires provider imports which have SDK dependencies")
def test_get_provider_function_exists():
    """Test that get_provider function exists (integration test)."""
    pass


@pytest.mark.skip(reason="Requires provider imports which have SDK dependencies")
def test_provider_registry_pattern_matching():
    """Test that provider registry matches model names correctly (integration test)."""
    pass
