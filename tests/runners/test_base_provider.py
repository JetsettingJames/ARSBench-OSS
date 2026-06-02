"""Tests for base provider interface."""

from abc import ABC
from pathlib import Path
from typing import Any

import pytest


def test_base_provider_import():
    """Test that BaseProvider can be imported directly."""
    # Import directly from file to avoid runners/__init__.py
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "base_provider",
        Path(__file__).parent.parent.parent / "src/arsbench/runners/providers/base_provider.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    BaseProvider = module.BaseProvider
    
    # Check that it's an abstract class
    assert issubclass(BaseProvider, ABC)
    
    # Check that execute_agent is abstract
    assert hasattr(BaseProvider, 'execute_agent')
    assert getattr(BaseProvider.execute_agent, '__isabstractmethod__', False)


def test_base_provider_cannot_be_instantiated():
    """Test that BaseProvider cannot be instantiated directly."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "base_provider",
        Path(__file__).parent.parent.parent / "src/arsbench/runners/providers/base_provider.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    BaseProvider = module.BaseProvider
    
    with pytest.raises(TypeError):
        BaseProvider(model="test-model")


def test_concrete_provider_must_implement_execute_agent():
    """Test that concrete providers must implement execute_agent."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "base_provider",
        Path(__file__).parent.parent.parent / "src/arsbench/runners/providers/base_provider.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    BaseProvider = module.BaseProvider
    
    class IncompleteProvider(BaseProvider):
        def __init__(self, model: str, api_key: str | None = None):
            self.model = model
            self.api_key = api_key
    
    with pytest.raises(TypeError, match="Can't instantiate abstract class"):
        IncompleteProvider(model="test-model")


def test_concrete_provider_with_execute_agent_can_be_instantiated():
    """Test that concrete provider implementing execute_agent can be instantiated."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "base_provider",
        Path(__file__).parent.parent.parent / "src/arsbench/runners/providers/base_provider.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    BaseProvider = module.BaseProvider
    
    class ConcreteProvider(BaseProvider):
        def __init__(self, model: str, api_key: str | None = None):
            self.model = model
            self.api_key = api_key
        
        def execute_agent(self, tools: list[Any], prompt: str, max_turns: int, timeout: int) -> Any:
            return {"success": True}
    
    provider = ConcreteProvider(model="test-model")
    assert provider.model == "test-model"
    
    # Should be able to call execute_agent
    result = provider.execute_agent(tools=[], prompt="test", max_turns=10, timeout=300)
    assert result["success"] is True
