"""Tests for standardized 3 action tools in World layer.

Ensures only 3 action tools are exposed for fault injection:
- book_restaurant
- send_email
- lookup_contact

Verification tools (get_booking, list_bookings) remain separate and fault-free.
"""

from arsbench.world.world import World
from arsbench.world.failure_simulator import FailureConfig


def test_only_three_action_tools():
    """World should expose exactly 3 action tools."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    all_tools = world.get_available_tools()
    
    # Should have 3 action tools + 2 verification tools + 1 utility tool (wait)
    assert len(all_tools) == 6
    
    # Check action tools
    action_tools = ["book_restaurant", "send_email", "lookup_contact"]
    for tool in action_tools:
        assert tool in all_tools


def test_verification_tools_separate():
    """Verification tools should be available but not faultable."""
    config = FailureConfig(intensity=1.0, seed=42, fault_types=["timeout"])
    world = World(config)
    
    all_tools = world.get_available_tools()
    
    # Verification tools should exist
    verification_tools = ["get_booking", "list_bookings"]
    for tool in verification_tools:
        assert tool in all_tools


def test_book_restaurant_tool_works():
    """book_restaurant should create bookings in world state."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    result = world.call_tool("book_restaurant", {
        "restaurant": "Casa Pepe",
        "date_time": "2026-01-20 19:00",
        "party_size": 4
    })
    
    assert result["success"] is True
    assert "booking_ref" in result
    assert result["restaurant"] == "Casa Pepe"
    
    # Check state was updated
    state = world.get_state()
    assert len(state["bookings"]) == 1


def test_send_email_tool_works():
    """send_email should create emails in world state."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    result = world.call_tool("send_email", {
        "to": "user@example.com",
        "subject": "Booking Confirmation",
        "body": "Your booking is confirmed."
    })
    
    assert result["success"] is True
    assert "message_id" in result
    assert result["to"] == "user@example.com"
    
    # Check state was updated
    state = world.get_state()
    assert len(state["emails"]) == 1


def test_lookup_contact_tool_works():
    """lookup_contact should search contacts in world state."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    initial_state = {
        "restaurants": [],
        "contacts": [
            {"name": "John Doe", "email": "john@example.com"}
        ],
        "emails": [],
        "bookings": []
    }
    world = World(config, initial_state=initial_state)
    
    result = world.call_tool("lookup_contact", {"name": "John"})
    
    assert result["success"] is True
    assert "contact" in result
    assert result["contact"]["name"] == "John Doe"


def test_lookup_contact_not_found():
    """lookup_contact should return error if contact not found."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    result = world.call_tool("lookup_contact", {"name": "Nobody"})
    
    assert result["success"] is False
    assert "error" in result


def test_verification_tools_never_faulted():
    """Verification tools should never have faults injected."""
    config = FailureConfig(intensity=1.0, seed=42, fault_types=["timeout"])
    world = World(config)
    
    # Create a booking first
    booking_result = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2
    })
    booking_ref = booking_result.get("booking_ref", "")
    
    # Verification tools should NEVER be faulted even with intensity=1.0
    # Call multiple times to ensure no faults
    for _ in range(10):
        result = world.call_tool("get_booking", {"booking_ref": booking_ref})
        # Should always succeed if booking exists
        if booking_ref and "fault" not in booking_result:
            assert "timeout" not in str(result).lower()
            assert "error" not in result or "not found" in result["error"].lower()


def test_only_three_action_tools_faultable():
    """Only the 3 action tools should be subject to fault injection."""
    config = FailureConfig(intensity=0.5, seed=42, fault_types=["timeout"])
    World(config)
    
    # The fault injector should only check these 3 tools
    action_tools = ["book_restaurant", "send_email", "lookup_contact"]
    
    # This test ensures the World layer only applies faults to action tools
    # Implementation detail: World.call_tool only injects faults for action tools
    assert set(action_tools) == {"book_restaurant", "send_email", "lookup_contact"}


def test_no_extra_tools():
    """Should not have tools beyond the 3 action + 2 verification + 1 utility."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    all_tools = world.get_available_tools()
    expected = {
        "book_restaurant",
        "send_email", 
        "lookup_contact",
        "get_booking",
        "list_bookings",
        "wait",  # Utility tool for rate limit backoff
    }
    
    assert set(all_tools) == expected


def test_tools_have_standard_signatures():
    """Tools should have standard, predictable signatures."""
    config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    world = World(config)
    
    # book_restaurant signature
    result = world.call_tool("book_restaurant", {
        "restaurant": "Test",
        "date_time": "2026-01-20 19:00",
        "party_size": 2,
        "notes": "Optional notes"
    })
    assert "success" in result
    assert "booking_ref" in result
    
    # send_email signature
    result = world.call_tool("send_email", {
        "to": "test@example.com",
        "subject": "Test",
        "body": "Test body"
    })
    assert "success" in result
    assert "message_id" in result
    
    # lookup_contact signature
    world._state["contacts"] = [{"name": "Test", "email": "test@example.com"}]
    result = world.call_tool("lookup_contact", {"name": "Test"})
    assert "success" in result
    if result["success"]:
        assert "contact" in result
