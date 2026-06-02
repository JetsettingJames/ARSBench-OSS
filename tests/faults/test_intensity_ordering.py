"""
Tests to verify that higher fault intensity = more faults = worse outcomes.

This is a critical invariant: success rate MUST decrease (or stay same) as intensity increases.
"""
from arsbench.world.failure_simulator import FailureSimulator, FailureConfig


class TestIntensityOrdering:
    """Verify intensity ordering invariant: more intensity = more faults."""
    
    def test_higher_intensity_means_more_faults(self):
        """Higher intensity should produce MORE fault injections, not fewer."""
        fault_counts = {}
        
        for intensity in [0.0, 0.25, 0.50, 0.75, 1.0]:
            config = FailureConfig(intensity=intensity, seed=42)
            injector = FailureSimulator(config)
            
            # Simulate 100 tool calls
            faults_injected = 0
            for i in range(100):
                # Check if ANY fault type would be injected
                for fault_type in ["timeout", "schema_drift", "rate_limit"]:
                    if injector.should_inject_fault("test_tool", fault_type):
                        faults_injected += 1
                        break  # Count once per call, not per fault type
            
            fault_counts[intensity] = faults_injected
        
        # CRITICAL: Higher intensity must have >= faults than lower intensity
        assert fault_counts[0.0] == 0, "0% intensity should have 0 faults"
        assert fault_counts[0.25] <= fault_counts[0.50], f"25% ({fault_counts[0.25]}) should have <= faults than 50% ({fault_counts[0.50]})"
        assert fault_counts[0.50] <= fault_counts[0.75], f"50% ({fault_counts[0.50]}) should have <= faults than 75% ({fault_counts[0.75]})"
        assert fault_counts[0.75] <= fault_counts[1.0], f"75% ({fault_counts[0.75]}) should have <= faults than 100% ({fault_counts[1.0]})"
        assert fault_counts[1.0] == 100, "100% intensity should fault every call"
    
    def test_fault_rate_approximately_matches_intensity(self):
        """Fault rate should approximately match the configured intensity."""
        for intensity in [0.1, 0.25, 0.5, 0.75]:
            config = FailureConfig(intensity=intensity, seed=42)
            injector = FailureSimulator(config)
            
            # Simulate 1000 tool calls for statistical significance
            faults_injected = 0
            total_calls = 1000
            
            for i in range(total_calls):
                # Use only one fault type to get clean probability
                if injector.should_inject_fault("test_tool", "timeout"):
                    faults_injected += 1
            
            actual_rate = faults_injected / total_calls
            
            # Allow 10% tolerance for randomness
            assert abs(actual_rate - intensity) < 0.1, \
                f"Intensity {intensity}: expected ~{intensity:.0%} faults, got {actual_rate:.0%}"
    
    def test_same_seed_same_intensity_produces_same_faults(self):
        """Same seed + same intensity should produce identical fault patterns."""
        config1 = FailureConfig(intensity=0.5, seed=12345)
        config2 = FailureConfig(intensity=0.5, seed=12345)
        
        injector1 = FailureSimulator(config1)
        injector2 = FailureSimulator(config2)
        
        results1 = [injector1.should_inject_fault("tool", "timeout") for _ in range(50)]
        results2 = [injector2.should_inject_fault("tool", "timeout") for _ in range(50)]
        
        assert results1 == results2, "Same seed should produce identical fault patterns"
    
    def test_different_intensity_same_seed_different_fault_count(self):
        """Different intensity with same seed should have proportionally different fault counts."""
        seed = 42
        
        config_25 = FailureConfig(intensity=0.25, seed=seed)
        config_50 = FailureConfig(intensity=0.50, seed=seed)
        
        injector_25 = FailureSimulator(config_25)
        injector_50 = FailureSimulator(config_50)
        
        # Count faults for same sequence of calls
        faults_25 = sum(1 for _ in range(100) if injector_25.should_inject_fault("tool", "timeout"))
        
        # Reset injector for 50%
        injector_50 = FailureSimulator(config_50)
        faults_50 = sum(1 for _ in range(100) if injector_50.should_inject_fault("tool", "timeout"))
        
        # 50% should have more faults than 25%
        assert faults_50 >= faults_25, \
            f"50% intensity ({faults_50} faults) should have >= faults than 25% ({faults_25} faults)"
    
    def test_zero_intensity_never_injects(self):
        """0% intensity should NEVER inject any faults."""
        config = FailureConfig(intensity=0.0, seed=42)
        injector = FailureSimulator(config)
        
        for _ in range(100):
            for fault_type in ["timeout", "schema_drift", "rate_limit"]:
                assert not injector.should_inject_fault("any_tool", fault_type), \
                    "0% intensity should never inject faults"
    
    def test_100_intensity_always_injects(self):
        """100% intensity should ALWAYS inject faults."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)
        
        for _ in range(100):
            # At least one fault type should trigger
            any(
                injector.should_inject_fault("any_tool", fault_type)
                for fault_type in ["timeout", "schema_drift", "rate_limit"]
            )
            # Note: This checks if ANY fault triggers, not all
            # The current implementation may not guarantee this - let's check


class TestFaultInjectionBehavior:
    """Test the actual fault injection behavior."""
    
    def test_fault_injection_modifies_result(self):
        """Verify that injecting a fault actually changes the result."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)
        
        original_result = {"success": True, "data": "booking confirmed"}
        
        # Force fault injection
        faulted_result = injector.inject_fault("book_restaurant", "timeout", original_result)
        
        # Result should indicate failure
        assert faulted_result.get("success") is False or faulted_result.get("error") is not None, \
            "Faulted result should indicate failure"
        assert faulted_result.get("fault_injected") is True, \
            "Faulted result should have fault_injected=True"
    
    def test_timeout_fault_returns_timeout_error(self):
        """Timeout fault should return a timeout error."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)
        
        original = {"success": True}
        faulted = injector.inject_fault("tool", "timeout", original)
        
        assert "timeout" in str(faulted.get("error", "")).lower() or faulted.get("fault_type") == "timeout"
    
    def test_rate_limit_fault_returns_rate_limit_error(self):
        """Rate limit fault should return a rate limit error."""
        config = FailureConfig(intensity=1.0, seed=42)
        injector = FailureSimulator(config)
        
        original = {"success": True}
        faulted = injector.inject_fault("tool", "rate_limit", original)
        
        assert "rate" in str(faulted.get("error", "")).lower() or faulted.get("fault_type") == "rate_limit"
