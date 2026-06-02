"""Tests for FailureDecision model and decide() API (Phase 2 - Real Resilience)."""


from arsbench.world.failure_simulator import FailureConfig, FailureSimulator, FailureDecision
from arsbench.world.tool_registry import ToolCategory


class TestFailureDecisionModel:
    """Tests for the FailureDecision Pydantic model."""

    def test_fault_decision_timeout_pre(self):
        """FailureDecision can represent pre-timeout (no state change)."""
        decision = FailureDecision(
            fault_type="timeout",
            timeout_mode="pre",
        )
        assert decision.fault_type == "timeout"
        assert decision.timeout_mode == "pre"
        assert decision.state_updated is False

    def test_fault_decision_timeout_post(self):
        """FailureDecision can represent post-timeout (state changed)."""
        decision = FailureDecision(
            fault_type="timeout",
            timeout_mode="post",
            state_updated=True,
        )
        assert decision.fault_type == "timeout"
        assert decision.timeout_mode == "post"
        assert decision.state_updated is True

    def test_fault_decision_rate_limit(self):
        """FailureDecision can represent rate limit with retry_after."""
        decision = FailureDecision(
            fault_type="rate_limit",
            retry_after_ms=5000,
        )
        assert decision.fault_type == "rate_limit"
        assert decision.retry_after_ms == 5000
        assert decision.timeout_mode is None

    def test_fault_decision_schema_drift(self):
        """FailureDecision can represent schema drift."""
        decision = FailureDecision(
            fault_type="schema_drift",
        )
        assert decision.fault_type == "schema_drift"

    def test_fault_decision_sticky_until(self):
        """FailureDecision can track sticky outage duration."""
        decision = FailureDecision(
            fault_type="timeout",
            timeout_mode="pre",
            sticky_until=10,
        )
        assert decision.sticky_until == 10


class TestDecideAPI:
    """Tests for the new decide() API."""

    def test_decide_returns_none_at_zero_intensity(self):
        """At 0% intensity, decide() always returns None."""
        config = FailureConfig(intensity=0.0, seed=42)
        injector = FailureSimulator(config)

        result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert result is None

    def test_decide_returns_fault_decision_at_high_intensity(self):
        """At 100% intensity, decide() returns FailureDecision."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)

        result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert isinstance(result, FailureDecision)
        assert result.fault_type in {"timeout", "rate_limit", "schema_drift"}

    def test_decide_picks_fault_type_from_config(self):
        """decide() only picks fault types from config.fault_types."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["timeout"],  # Only timeout
        )
        injector = FailureSimulator(config)

        # Multiple calls should all be timeout
        for i in range(10):
            result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            assert result.fault_type == "timeout"

    def test_decide_timeout_mode_only_for_action_tools(self):
        """timeout_mode (pre/post) only applies to ACTION tools."""
        config = FailureConfig(intensity=1.0, seed=42, fault_types=["timeout"])
        injector = FailureSimulator(config)

        # ACTION tool can have pre or post timeout
        action_result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)
        assert action_result.timeout_mode in {"pre", "post"}

        # VERIFY tool always has pre timeout (no state to change)
        verify_result = injector.decide("get_booking", ToolCategory.VERIFY, call_index=1)
        assert verify_result.timeout_mode == "pre"

        # QUERY tool always has pre timeout
        query_result = injector.decide("lookup_contact", ToolCategory.QUERY, call_index=2)
        assert query_result.timeout_mode == "pre"

    def test_decide_deterministic_with_seed(self):
        """decide() is deterministic with same seed and call_index."""
        config1 = FailureConfig(intensity=0.5, seed=42)
        injector1 = FailureSimulator(config1)

        config2 = FailureConfig(intensity=0.5, seed=42)
        injector2 = FailureSimulator(config2)

        # Same seed, same call_index should produce same decision
        for i in range(20):
            result1 = injector1.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            result2 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=i)

            # Both should be None or both should be FailureDecision with same type
            if result1 is None:
                assert result2 is None
            else:
                assert result2 is not None
                assert result1.fault_type == result2.fault_type
                assert result1.timeout_mode == result2.timeout_mode

    def test_decide_enforces_config_fault_types(self):
        """decide() respects config.fault_types restriction."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["rate_limit", "schema_drift"],  # No timeout
        )
        injector = FailureSimulator(config)

        # Should never return timeout
        fault_types_seen = set()
        for i in range(50):
            result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            fault_types_seen.add(result.fault_type)

        assert "timeout" not in fault_types_seen
        assert fault_types_seen <= {"rate_limit", "schema_drift"}


class TestDecideWithBursts:
    """Tests for decide() with burst mode enabled."""

    def test_decide_bursts_produce_consecutive_faults(self):
        """With bursts enabled, faults cluster together."""
        config = FailureConfig(
            intensity=0.15,
            seed=42,
            enable_bursts=True,
            burst_size_range=(3, 5),
        )
        injector = FailureSimulator(config)

        decisions = []
        for i in range(100):
            result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            decisions.append(result is not None)

        # Find bursts (consecutive True values)
        bursts = []
        current_burst = 0
        for is_fault in decisions:
            if is_fault:
                current_burst += 1
            else:
                if current_burst >= 3:
                    bursts.append(current_burst)
                current_burst = 0

        assert len(bursts) > 0, "Should have at least one burst"


class TestDecideWithCorrelation:
    """Tests for decide() with correlation mode enabled."""

    def test_decide_correlation_affects_all_tools(self):
        """With correlation, all tools fail at same correlation group."""
        config = FailureConfig(
            intensity=0.15,
            seed=42,
            enable_correlation=True,
        )
        injector = FailureSimulator(config)

        tools = [
            ("book_restaurant", ToolCategory.ACTION),
            ("send_email", ToolCategory.ACTION),
            ("lookup_contact", ToolCategory.QUERY),
        ]

        correlated_failures = 0
        call_idx = 0

        for group in range(50):
            injector.begin_correlation_group()
            results = []
            for tool_name, tool_category in tools:
                result = injector.decide(tool_name, tool_category, call_index=call_idx)
                results.append(result is not None)
                call_idx += 1

            if all(results):
                correlated_failures += 1

        assert correlated_failures > 0, "Should have at least one correlated failure"


class TestBackwardCompatibility:
    """Tests that old API still works during transition."""

    def test_should_inject_fault_still_works(self):
        """Existing should_inject_fault() API still works."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)

        # Old API should still work
        result = injector.should_inject_fault("book_restaurant", "timeout")
        assert isinstance(result, bool)

    def test_inject_fault_still_works(self):
        """Existing inject_fault() API still works."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)

        result = injector.inject_fault("book_restaurant", "timeout", {})
        assert "fault_injected" in result
        assert result["fault_type"] == "timeout"


class TestDeterministicFaultInjection:
    """Tests for hash-based deterministic fault injection."""

    def test_deterministic_faults_same_across_injectors(self):
        """Same (seed, scenario, trial, tool, call_index) produces same fault."""
        config1 = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        config2 = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        
        injector1 = FailureSimulator(config1)
        injector2 = FailureSimulator(config2)
        
        # Same inputs should produce identical fault decisions
        for i in range(20):
            result1 = injector1.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            result2 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            
            if result1 is None:
                assert result2 is None
            else:
                assert result2 is not None
                assert result1.fault_type == result2.fault_type
                assert result1.timeout_mode == result2.timeout_mode
                assert result1.state_updated == result2.state_updated

    def test_deterministic_faults_independent_of_call_pattern(self):
        """Different call patterns don't affect other calls' faults."""
        config = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        
        # Scenario 1: Call only tool A
        injector1 = FailureSimulator(config)
        result_a_0 = injector1.decide("tool_a", ToolCategory.ACTION, call_index=0)
        result_a_1 = injector1.decide("tool_a", ToolCategory.ACTION, call_index=1)
        
        # Scenario 2: Call tool B first, then tool A
        injector2 = FailureSimulator(FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        ))
        _ = injector2.decide("tool_b", ToolCategory.ACTION, call_index=0)  # Extra call
        result_a_0_v2 = injector2.decide("tool_a", ToolCategory.ACTION, call_index=0)
        result_a_1_v2 = injector2.decide("tool_a", ToolCategory.ACTION, call_index=1)
        
        # tool_a at call_index=0 and 1 should have same fault regardless
        def same_decision(r1, r2):
            if r1 is None and r2 is None:
                return True
            if r1 is None or r2 is None:
                return False
            return (r1.fault_type == r2.fault_type and 
                    r1.timeout_mode == r2.timeout_mode)
        
        assert same_decision(result_a_0, result_a_0_v2)
        assert same_decision(result_a_1, result_a_1_v2)

    def test_deterministic_different_scenarios_different_faults(self):
        """Different scenarios produce different fault patterns."""
        config1 = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        config2 = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s002",  # Different scenario
            trial=0,
            use_deterministic_faults=True,
        )
        
        injector1 = FailureSimulator(config1)
        injector2 = FailureSimulator(config2)
        
        # Collect decisions
        decisions1 = []
        decisions2 = []
        for i in range(20):
            r1 = injector1.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            r2 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            decisions1.append(r1 is not None)
            decisions2.append(r2 is not None)
        
        # They should be different (with high probability)
        assert decisions1 != decisions2, "Different scenarios should produce different fault patterns"

    def test_deterministic_different_trials_different_faults(self):
        """Different trials produce different fault patterns."""
        config1 = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        config2 = FailureConfig(
            intensity=0.5,
            seed=42,
            scenario_id="s001",
            trial=1,  # Different trial
            use_deterministic_faults=True,
        )
        
        injector1 = FailureSimulator(config1)
        injector2 = FailureSimulator(config2)
        
        decisions1 = []
        decisions2 = []
        for i in range(20):
            r1 = injector1.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            r2 = injector2.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            decisions1.append(r1 is not None)
            decisions2.append(r2 is not None)
        
        assert decisions1 != decisions2, "Different trials should produce different fault patterns"

    def test_deterministic_disabled_uses_rng(self):
        """When use_deterministic_faults=False, uses RNG-based decisions."""
        config = FailureConfig(
            intensity=0.5,
            seed=42,
            use_deterministic_faults=False,
        )
        
        injector = FailureSimulator(config)
        
        # Should still work with RNG
        decisions = []
        for i in range(20):
            result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            decisions.append(result is not None)
        
        # Should have some faults at 50% intensity
        assert any(decisions)
        assert not all(decisions)

    def test_deterministic_at_zero_intensity_no_faults(self):
        """At 0% intensity, deterministic mode still returns no faults."""
        config = FailureConfig(
            intensity=0.0,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        
        injector = FailureSimulator(config)
        
        for i in range(20):
            result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            assert result is None

    def test_deterministic_at_full_intensity_all_faults(self):
        """At 100% intensity, deterministic mode still returns all faults."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            scenario_id="s001",
            trial=0,
            use_deterministic_faults=True,
        )
        
        injector = FailureSimulator(config)
        
        for i in range(20):
            result = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=i)
            assert result is not None
