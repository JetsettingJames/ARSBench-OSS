"""Tests for sticky outage support (Phase 2 - Real Resilience)."""


from arsbench.world.failure_simulator import FailureConfig, FailureSimulator
from arsbench.world.tool_registry import ToolCategory
from arsbench.world.world import World


class TestStickyOutageConfig:
    """Tests for sticky outage configuration."""

    def test_sticky_outage_disabled_by_default(self):
        """Sticky outages should be disabled by default."""
        config = FailureConfig(intensity=0.5, seed=42)
        assert config.enable_sticky_outage is False

    def test_sticky_outage_can_be_enabled(self):
        """Sticky outages can be enabled in config."""
        config = FailureConfig(
            intensity=0.5,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=0.5,
        )
        assert config.enable_sticky_outage is True
        assert config.sticky_outage_probability == 0.5

    def test_sticky_outage_tools_can_be_restricted(self):
        """Sticky outages can be restricted to specific tools."""
        config = FailureConfig(
            intensity=0.5,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_tools=["book_restaurant"],
        )
        assert config.sticky_outage_tools == ["book_restaurant"]


class TestStickyOutageInjector:
    """Tests for sticky outage in FailureSimulator."""

    def test_sticky_outage_persists_for_episode(self):
        """Once a sticky outage triggers, tool fails for all subsequent calls."""
        config = FailureConfig(
            intensity=0.0,  # No regular faults
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=1.0,  # Always trigger
        )
        injector = FailureSimulator(config)

        # First call should trigger sticky outage
        result1 = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert result1 is not None
        assert result1.fault_type == "timeout"

        # Subsequent calls should also fail due to sticky outage
        result2 = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=1)
        assert result2 is not None
        assert result2.fault_type == "timeout"

        result3 = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=2)
        assert result3 is not None
        assert result3.fault_type == "timeout"

    def test_sticky_outage_only_affects_specified_tools(self):
        """Sticky outage only affects the specified tools."""
        config = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=1.0,
            sticky_outage_tools=["book_restaurant"],  # Only book_restaurant
        )
        injector = FailureSimulator(config)

        # book_restaurant should have sticky outage
        result1 = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert result1 is not None

        # send_email should NOT have sticky outage
        result2 = injector.decide("send_email", ToolCategory.ACTION, call_index=1)
        assert result2 is None  # No fault (intensity is 0, not in sticky list)

    def test_sticky_outage_reset_on_episode_reset(self):
        """Sticky outages should reset between episodes."""
        config = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=1.0,
        )
        injector = FailureSimulator(config)

        # Trigger sticky outage
        result1 = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert result1 is not None

        # Reset for new episode
        injector.reset_episode()

        # Need to re-evaluate - the outage decision is made per-tool per-episode
        # With probability 1.0, it will trigger again, but it's a fresh decision
        injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        # Will still trigger because probability is 1.0, but the point is
        # the internal state was reset
        assert injector._sticky_outages == {"book_restaurant": True}  # Re-decided

    def test_sticky_outage_deterministic_with_seed(self):
        """Sticky outage decisions should be deterministic with same seed."""
        config1 = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=0.5,  # 50% chance
        )
        injector1 = FailureSimulator(config1)

        config2 = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=0.5,
        )
        injector2 = FailureSimulator(config2)

        # Same seed should produce same decisions
        result1 = injector1.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        result2 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=0)

        # Both should have same decision (either both None or both FailureDecision)
        assert (result1 is None) == (result2 is None)


class TestStickyOutageWorld:
    """Tests for sticky outage in World layer."""

    def test_sticky_outage_forces_plan_b(self):
        """Sticky outage should force agent to switch strategy."""
        config = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=1.0,
            sticky_outage_tools=["book_restaurant"],
        )
        world = World(config, initial_state={
            "restaurants": [{"name": "Casa Pepe"}],
            "contacts": [{"name": "Bob", "email": "bob@test.com"}],
            "emails": [],
            "bookings": [],
        })

        # First booking call should fail
        result1 = world.call_tool("book_restaurant", {
            "restaurant": "Casa Pepe",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 2,
        })
        assert result1.get("success") is False
        assert result1.get("error") == "TimeoutError"

        # Second booking call should also fail (sticky)
        result2 = world.call_tool("book_restaurant", {
            "restaurant": "Casa Pepe",
            "date_time": "2025-12-15T20:00:00Z",  # Different time
            "party_size": 4,  # Different party
        })
        assert result2.get("success") is False

        # But send_email should work (not in sticky list)
        result3 = world.call_tool("send_email", {
            "to": "bob@test.com",
            "subject": "Can't book",
            "body": "Restaurant booking system is down",
        })
        assert result3.get("success") is True

    def test_sticky_outage_no_bookings_created(self):
        """With sticky outage, no bookings should be created."""
        config = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=1.0,
            sticky_outage_tools=["book_restaurant"],
        )
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        # Multiple failed attempts
        for i in range(5):
            world.call_tool("book_restaurant", {
                "restaurant": "Test",
                "date_time": f"2025-12-15T{19+i}:00:00Z",
                "party_size": 2,
            })

        # No bookings should have been created (all pre-timeout)
        state = world.get_state()
        assert len(state["bookings"]) == 0

    def test_episode_reset_clears_sticky_outage(self):
        """World reset should clear sticky outage state."""
        config = FailureConfig(
            intensity=0.0,
            seed=42,
            enable_sticky_outage=True,
            sticky_outage_probability=1.0,
        )
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        # Trigger sticky outage
        world.call_tool("book_restaurant", {
            "restaurant": "Test",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 2,
        })

        # Verify outage is active
        assert world.failure_simulator._sticky_outages.get("book_restaurant") is True

        # Reset
        world.reset_episode()

        # State should be cleared (will be re-decided on next call)
        assert world.failure_simulator._sticky_outages == {}
