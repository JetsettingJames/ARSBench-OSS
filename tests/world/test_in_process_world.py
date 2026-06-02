"""Tests for in-process World as default execution mode.

The core benchmark should run with an in-process World by default.
The MCP server should be an optional adapter, not a first-class requirement.
"""

from arsbench.world.world import World
from arsbench.world.failure_simulator import FailureConfig


def test_world_runs_in_process():
    """World should execute tools in-process without MCP server."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # Should be able to call tools directly
    result = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2
    })
    
    assert result["success"] is True
    # No MCP server required - direct function call


def test_world_does_not_require_mcp_server():
    """World instantiation should not require MCP server setup."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    
    # Should instantiate without any MCP dependencies
    world = World(config)
    
    # Should work immediately
    result = world.call_tool("send_email", {
        "to": "test@example.com",
        "subject": "Test",
        "body": "Test body"
    })
    
    assert result["success"] is True


def test_world_maintains_state_in_process():
    """World should maintain state in-process without external server."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # Create a booking
    result1 = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2
    })
    booking_ref = result1["booking_ref"]
    
    # Verify it exists in-process
    result2 = world.call_tool("get_booking", {"booking_ref": booking_ref})
    assert result2["success"] is True
    assert result2["booking"]["booking_ref"] == booking_ref


def test_world_fault_injection_works_in_process():
    """Fault injection should work in in-process World."""
    config = FailureConfig(intensity=1.0, seed=42, fault_types=["timeout"])
    world = World(config)
    
    # Should be able to inject faults without MCP
    # (May or may not fault on first call depending on seed)
    result = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2
    })
    
    # Should return a result (faulted or not)
    assert "success" in result or "error" in result or "fault_metadata" in result


def test_world_is_primary_execution_mode():
    """World should be the primary execution mode, not MCP server."""
    # World should be importable from arsbench.world
    from arsbench.world import World as WorldImport
    
    assert WorldImport is World


def test_mcp_server_is_separate_module():
    """MCP server should be in separate module, not required for World."""
    # World should not import from mcp_server
    import arsbench.world.world as world_module
    import inspect
    
    source = inspect.getsource(world_module)
    
    # Should not have imports from mcp_server
    assert "from arsbench.mcp_server" not in source
    assert "import arsbench.mcp_server" not in source


def test_world_can_be_used_without_mcp_dependencies():
    """World should work even if MCP dependencies are not available."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # All core operations should work
    book_result = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2
    })
    assert book_result["success"] is True
    
    email_result = world.call_tool("send_email", {
        "to": "test@example.com",
        "subject": "Test",
        "body": "Test"
    })
    assert email_result["success"] is True
    
    # State operations
    state = world.get_state()
    assert "bookings" in state
    assert "emails" in state


def test_world_performance_no_ipc_overhead():
    """In-process World should have no IPC overhead."""
    import time
    
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # Should be fast (< 1ms per call)
    start = time.time()
    for i in range(100):
        world.call_tool("book_restaurant", {
            "restaurant": f"Test{i}",
            "date_time": "2026-01-20 19:00",
            "party_size": 2
        })
    elapsed = time.time() - start
    
    # 100 calls should take < 100ms (very conservative)
    # In-process should be much faster than MCP server
    assert elapsed < 0.1, f"100 calls took {elapsed}s, too slow for in-process"


def test_world_api_is_simple():
    """World API should be simple and self-contained."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # Should have minimal API surface
    # Key methods: call_tool, get_state, get_available_tools
    assert hasattr(world, "call_tool")
    assert hasattr(world, "get_state")
    assert hasattr(world, "get_available_tools")
    
    # Should not expose MCP-specific methods
    assert not hasattr(world, "start_server")
    assert not hasattr(world, "connect")
    assert not hasattr(world, "send_request")
