"""
Test that World layer fault rate matches configured intensity.

CRITICAL: The fault rate per tool call should match the intensity, not 3x the intensity!
"""
from arsbench.world import World
from arsbench.world.failure_simulator import FailureConfig


class TestWorldFaultRate:
    """Verify World layer injects faults at correct rate."""
    
    def test_fault_rate_matches_intensity_25_percent(self):
        """At 25% intensity, ~25% of action tool calls should fault."""
        config = FailureConfig(intensity=0.25, seed=42)
        world = World(config, initial_state={
            "restaurants": [{"name": "Test", "slots": ["2025-01-01T19:00:00Z"]}],
            "contacts": [],
            "emails": [],
            "bookings": []
        })
        
        # Make 100 tool calls
        faults = 0
        for i in range(100):
            result = world.call_tool("book_restaurant", {
                "restaurant": "Test",
                "date_time": "2025-01-01T19:00:00Z",
                "party_size": 2
            })
            if result.get("fault_injected"):
                faults += 1
        
        # Should be around 25 (within 15% tolerance)
        assert 10 < faults < 40, f"Expected ~25 faults at 25% intensity, got {faults}"
    
    def test_fault_rate_matches_intensity_50_percent(self):
        """At 50% intensity, ~50% of action tool calls should fault."""
        config = FailureConfig(intensity=0.50, seed=42)
        world = World(config, initial_state={
            "restaurants": [{"name": "Test", "slots": ["2025-01-01T19:00:00Z"]}],
            "contacts": [],
            "emails": [],
            "bookings": []
        })
        
        # Make 100 tool calls
        faults = 0
        for i in range(100):
            result = world.call_tool("book_restaurant", {
                "restaurant": "Test",
                "date_time": "2025-01-01T19:00:00Z",
                "party_size": 2
            })
            if result.get("fault_injected"):
                faults += 1
        
        # Should be around 50 (within 15% tolerance)
        assert 35 < faults < 65, f"Expected ~50 faults at 50% intensity, got {faults}"
    
    def test_fault_rate_not_multiplied_by_fault_types(self):
        """
        BUG FIX: Fault rate should NOT be 3x intensity due to checking 3 fault types.
        
        Old bug: Checking 3 fault types meant effective rate was 1 - (1 - intensity)^3
        Fix: Single check for should_fault, then random choice of fault type.
        """
        config = FailureConfig(intensity=0.25, seed=42)
        world = World(config, initial_state={
            "restaurants": [{"name": "Test", "slots": ["2025-01-01T19:00:00Z"]}],
            "contacts": [],
            "emails": [],
            "bookings": []
        })
        
        # Make 100 tool calls
        faults = 0
        for i in range(100):
            result = world.call_tool("book_restaurant", {
                "restaurant": "Test",
                "date_time": "2025-01-01T19:00:00Z",
                "party_size": 2
            })
            if result.get("fault_injected"):
                faults += 1
        
        # OLD BUG: Would get ~58% faults (1 - 0.75^3 = 0.58)
        # FIX: Should get ~25% faults
        assert faults < 50, f"Fault rate too high ({faults}%) - bug not fixed!"
    
    def test_verification_tools_never_fault(self):
        """Verification tools (get_booking, list_bookings) should never fault."""
        config = FailureConfig(intensity=1.0, seed=42)  # 100% intensity
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [{"booking_ref": "BK-123", "restaurant": "Test"}]
        })
        
        # Verification tools should always succeed
        result1 = world.call_tool("get_booking", {"booking_ref": "BK-123"})
        result2 = world.call_tool("list_bookings", {})
        
        assert not result1.get("fault_injected"), "get_booking should never fault"
        assert not result2.get("fault_injected"), "list_bookings should never fault"
    
    def test_action_tools_can_fault(self):
        """Action tools (book_restaurant, send_email) should fault at 100% intensity."""
        config = FailureConfig(intensity=1.0, seed=42)  # 100% intensity
        world = World(config, initial_state={
            "restaurants": [{"name": "Test", "slots": ["2025-01-01T19:00:00Z"]}],
            "contacts": [{"name": "Bob", "email": "bob@test.com"}],
            "emails": [],
            "bookings": []
        })
        
        result1 = world.call_tool("book_restaurant", {
            "restaurant": "Test",
            "date_time": "2025-01-01T19:00:00Z",
            "party_size": 2
        })
        result2 = world.call_tool("send_email", {
            "to": "bob@test.com",
            "subject": "Test",
            "body": "Test"
        })
        
        assert result1.get("fault_injected"), "book_restaurant should fault at 100%"
        assert result2.get("fault_injected"), "send_email should fault at 100%"
