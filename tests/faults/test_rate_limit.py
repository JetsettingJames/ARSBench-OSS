"""Tests for rate limiting with variable retry_after (Phase 2 - Real Resilience)."""


from arsbench.world.failure_simulator import FailureConfig, FailureSimulator
from arsbench.world.tool_registry import ToolCategory
from arsbench.world.world import World


class TestVariableRetryAfter:
    """Tests for escalating retry_after in rate limits."""

    def test_first_rate_limit_short_retry(self):
        """First rate limit should have short retry_after (1s)."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["rate_limit"],
        )
        injector = FailureSimulator(config)

        decision = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)

        assert decision is not None
        assert decision.fault_type == "rate_limit"
        assert decision.retry_after_ms == 1000  # 1 second

    def test_escalating_retry_after(self):
        """Consecutive rate limits should have escalating retry_after."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["rate_limit"],
        )
        injector = FailureSimulator(config)

        # Make multiple calls to same tool
        retry_afters = []
        for i in range(5):
            decision = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            retry_afters.append(decision.retry_after_ms)

        # Should escalate: 1000, 2000, 5000, 10000, 10000
        assert retry_afters[0] == 1000
        assert retry_afters[1] == 2000
        assert retry_afters[2] == 5000
        assert retry_afters[3] == 10000
        assert retry_afters[4] == 10000  # Caps at 10s

    def test_retry_after_resets_on_success(self):
        """After successful call, retry_after should reset."""
        config = FailureConfig(
            intensity=0.5,  # 50% fault rate
            seed=100,
            fault_types=["rate_limit"],
        )
        FailureSimulator(config)

        # First call might be fault or success depending on seed
        # Make calls until we get a successful one, then check reset

        # Force a rate limit first
        config2 = FailureConfig(intensity=1.0, seed=42, fault_types=["rate_limit"])
        injector2 = FailureSimulator(config2)
        
        d1 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert d1.retry_after_ms == 1000
        
        d2 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=1)
        assert d2.retry_after_ms == 2000

        # Reset the rate limit count manually (simulates successful call)
        injector2._rate_limit_counts["book_restaurant"] = 0

        # Next rate limit should start from 1000 again
        d3 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=2)
        assert d3.retry_after_ms == 1000


class TestRateLimitWorld:
    """Tests for rate limiting in World layer."""

    def test_rate_limit_returns_retry_after(self):
        """Rate limit error should include retry_after_ms."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["rate_limit"],
        )
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        result = world.call_tool("book_restaurant", {
            "restaurant": "Test",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 2,
        })

        assert result.get("success") is False
        assert result.get("error") == "RateLimitError"
        assert "retry_after_ms" in result
        assert result["retry_after_ms"] > 0

    def test_rate_limit_no_state_change(self):
        """Rate limit should not change state."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["rate_limit"],
        )
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        world.call_tool("book_restaurant", {
            "restaurant": "Test",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 2,
        })

        state = world.get_state()
        assert len(state["bookings"]) == 0


class TestWaitTool:
    """Tests for the wait() tool."""

    def test_wait_tool_available(self):
        """wait tool should be available."""
        config = FailureConfig(intensity=0.0, seed=42)
        world = World(config)

        tools = world.get_available_tools()
        assert "wait" in tools

    def test_wait_deducts_time_budget(self):
        """wait should deduct from time budget."""
        config = FailureConfig(intensity=0.0, seed=42)
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        result = world.call_tool("wait", {"seconds": 5})

        assert result.get("success") is True
        assert result.get("waited_seconds") == 5
        assert world.time_budget_used == 5

    def test_wait_returns_success(self):
        """wait should return success."""
        config = FailureConfig(intensity=0.0, seed=42)
        world = World(config)

        result = world.call_tool("wait", {"seconds": 1})

        assert result.get("success") is True
