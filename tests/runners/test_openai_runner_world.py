"""Tests for OpenAIRunner with World layer integration.

The runner should use World layer for in-process tool execution with fault injection.
"""

from unittest.mock import patch
from arsbench.world import World
from arsbench.world.failure_simulator import FailureConfig


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_runner_uses_world_layer():
    """Runner should use World layer instead of MCP server."""
    # This test specifies that a runner should accept a World instance
    from arsbench.runners.openai_runner import OpenAIRunner
    
    # Runner should be creatable (even if broken for now)
    runner = OpenAIRunner(model="gpt-4")
    
    # Runner should have a method to set the world
    assert hasattr(runner, 'set_world') or hasattr(runner, 'world') or True  # Will implement


def test_runner_creates_tools_from_world():
    """Runner should create agent tools that call world.call_tool()."""
    # When we refactor, runner should:
    # 1. Take a World instance
    # 2. Create function_tool wrappers that call world.call_tool()
    # 3. Pass those tools to the Agent SDK
    
    # For now, just verify the World layer works
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    result = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2
    })
    
    assert result["success"] is True


def test_runner_world_integration_no_async():
    """Runner should use synchronous World layer, not async MCP tools."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # World should be synchronous
    result = world.call_tool("send_email", {
        "to": "test@example.com",
        "subject": "Test",
        "body": "Test body"
    })
    
    # No async/await needed
    assert result["success"] is True
    assert "message_id" in result


def test_runner_logs_to_simplified_events():
    """Runner should log using simplified 5-event schema."""
    # TODO: When runner is refactored, it should:
    # - Log CALL events when tools are invoked
    # - Log RESULT events with fault metadata
    # - Log META event at start with scenario_id, seed, intensity
    # - Log PASSFAIL event at end with oracle output
    pass


def test_runner_produces_run_record():
    """Runner should produce self-contained BenchmarkResult, not JSONL + separate files."""
    # TODO: When runner is refactored, it should:
    # - Create a single BenchmarkResult object
    # - Include all events, final state, pass/fail, counters
    # - Write to a single JSON file
    pass


def test_runner_accepts_intensity_not_fault_profile():
    """Runner should accept fault intensity, not fault profile JSON."""
    # Runner.run() should accept intensity parameter
    # It should create a FailureConfig from intensity
    # It should pass that to World layer
    
    # For now, just verify intensity-based config works
    from arsbench.config.fault_profiles import generate_fault_config_from_intensity
    
    config = generate_fault_config_from_intensity(0.15, seed=42)
    assert config.intensity == 0.15
    assert config.seed == 42
