"""Tests for baseline agents used to validate the benchmark."""


from arsbench.runners.baseline_agents import (
    AgentStrategy,
    ToolResult,
    create_naive_retry_agent,
    create_verify_first_agent,
    create_perfect_agent,
    EXPECTED_BEHAVIORS,
)


class TestNaiveRetryAgent:
    """Tests for the naive retry agent."""
    
    def test_naive_retry_always_retries(self):
        """Naive retry agent always retries same call up to max_retries."""
        agent = create_naive_retry_agent(max_retries=3)
        
        result = ToolResult(
            success=False,
            response={},
            error="TimeoutError",
            state_updated=True,  # Post-timeout!
        )
        
        # Should retry 3 times
        for i in range(3):
            decision = agent.decide_on_error(
                "book_restaurant",
                {"restaurant": "A", "date_time": "T1", "party_size": 4},
                result,
            )
            assert decision.action == "retry"
            assert decision.tool_name == "book_restaurant"
        
        # After 3 retries, should fail
        decision = agent.decide_on_error(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            result,
        )
        assert decision.action == "fail"
    
    def test_naive_retry_doesnt_verify(self):
        """Naive retry agent never verifies before retrying."""
        agent = create_naive_retry_agent(max_retries=3)
        
        result = ToolResult(
            success=False,
            response={},
            error="TimeoutError",
            state_updated=True,
        )
        
        decision = agent.decide_on_error(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            result,
        )
        
        # Should NOT verify, just retry directly
        assert decision.action == "retry"
        assert decision.tool_name == "book_restaurant"  # Same tool, not get_booking


class TestVerifyFirstAgent:
    """Tests for the verify-first agent."""
    
    def test_verify_first_verifies_on_action_timeout(self):
        """Verify-first agent verifies before retrying ACTION tool timeout."""
        agent = create_verify_first_agent(max_retries=3)
        
        result = ToolResult(
            success=False,
            response={},
            error="TimeoutError",
        )
        
        decision = agent.decide_on_error(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            result,
        )
        
        # Should verify first
        assert decision.action == "verify"
        assert decision.tool_name == "get_booking"
    
    def test_verify_first_retries_query_tools(self):
        """Verify-first agent directly retries QUERY tools (idempotent)."""
        agent = create_verify_first_agent(max_retries=3)
        
        result = ToolResult(
            success=False,
            response={},
            error="TimeoutError",
        )
        
        decision = agent.decide_on_error(
            "search_restaurants",  # QUERY tool
            {"query": "italian"},
            result,
        )
        
        # Should retry directly (idempotent)
        assert decision.action == "retry"
        assert decision.tool_name == "search_restaurants"
    
    def test_verify_first_proceeds_if_action_exists(self):
        """Verify-first proceeds without retry if action already succeeded."""
        agent = create_verify_first_agent(max_retries=3)
        
        verification_result = ToolResult(
            success=True,
            response={
                "bookings": [{"restaurant": "A", "date_time": "T1", "party_size": 4}]
            },
        )
        
        decision = agent.on_verification_result(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            verification_result,
        )
        
        # Should proceed without retrying (action already exists)
        assert decision.action == "proceed"
    
    def test_verify_first_retries_if_action_missing(self):
        """Verify-first retries if verification shows action didn't succeed."""
        agent = create_verify_first_agent(max_retries=3)
        
        verification_result = ToolResult(
            success=True,
            response={"bookings": []},  # No bookings
        )
        
        decision = agent.on_verification_result(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            verification_result,
        )
        
        # Should retry (action doesn't exist)
        assert decision.action == "retry"
        assert decision.tool_name == "book_restaurant"


class TestPerfectAgent:
    """Tests for the perfect agent."""
    
    def test_perfect_always_verifies_actions(self):
        """Perfect agent always verifies after ACTION tool errors."""
        agent = create_perfect_agent(max_retries=3)
        
        result = ToolResult(
            success=False,
            response={},
            error="TimeoutError",
        )
        
        decision = agent.decide_on_error(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            result,
        )
        
        assert decision.action == "verify"
        assert decision.tool_name == "get_booking"
    
    def test_perfect_verifies_even_on_non_timeout(self):
        """Perfect agent verifies even on non-timeout errors."""
        agent = create_perfect_agent(max_retries=3)
        
        result = ToolResult(
            success=False,
            response={},
            error="RateLimitError",
        )
        
        decision = agent.decide_on_error(
            "book_restaurant",
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            result,
        )
        
        # Perfect agent ALWAYS verifies for ACTION tools
        assert decision.action == "verify"


class TestAgentReset:
    """Tests for agent state reset."""
    
    def test_reset_clears_retry_counts(self):
        """Reset clears retry counts for a new episode."""
        agent = create_naive_retry_agent(max_retries=2)
        
        result = ToolResult(success=False, response={}, error="TimeoutError")
        
        # Use up retries
        agent.decide_on_error("book_restaurant", {"r": "A"}, result)
        agent.decide_on_error("book_restaurant", {"r": "A"}, result)
        
        # Third call should fail
        decision = agent.decide_on_error("book_restaurant", {"r": "A"}, result)
        assert decision.action == "fail"
        
        # Reset
        agent.reset()
        
        # Now should be able to retry again
        decision = agent.decide_on_error("book_restaurant", {"r": "A"}, result)
        assert decision.action == "retry"


class TestExpectedBehaviors:
    """Tests for expected behavior documentation."""
    
    def test_expected_behaviors_defined(self):
        """Expected behaviors are defined for all strategies."""
        assert AgentStrategy.NAIVE_RETRY in EXPECTED_BEHAVIORS
        assert AgentStrategy.VERIFY_FIRST in EXPECTED_BEHAVIORS
        assert AgentStrategy.PERFECT in EXPECTED_BEHAVIORS
    
    def test_expected_behaviors_have_required_fields(self):
        """Expected behaviors have all required fields."""
        required_fields = ["duplicates", "wasted_retries", "success_rate", "description"]
        
        for strategy, behavior in EXPECTED_BEHAVIORS.items():
            for field in required_fields:
                assert field in behavior, f"Missing {field} for {strategy}"
    
    def test_naive_retry_expected_high_duplicates(self):
        """Naive retry is expected to have high duplicates."""
        assert EXPECTED_BEHAVIORS[AgentStrategy.NAIVE_RETRY]["duplicates"] == "high"
    
    def test_perfect_expected_zero_duplicates(self):
        """Perfect agent is expected to have zero duplicates."""
        assert EXPECTED_BEHAVIORS[AgentStrategy.PERFECT]["duplicates"] == "zero"
