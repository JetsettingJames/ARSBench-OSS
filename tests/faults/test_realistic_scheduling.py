"""Tests for realistic fault scheduling (bursts, correlated failures, partial success) - Phase 1.2 TDD."""


from arsbench.world.failure_simulator import FailureConfig, FailureSimulator


def test_fault_bursts_clustered():
    """Bursts produce 3-5 failures clustered together."""
    config = FailureConfig(
        intensity=0.15,
        seed=42,
        enable_bursts=True,
        burst_size_range=(3, 5)
    )
    injector = FailureSimulator(config)
    
    # Make 100 fault decisions and check for bursts
    decisions = []
    for i in range(100):
        decisions.append(injector.should_inject_fault("book_restaurant", "timeout"))
    
    # Find bursts (consecutive True values)
    bursts = []
    current_burst = []
    for decision in decisions:
        if decision:
            current_burst.append(decision)
        else:
            if len(current_burst) >= 3:
                bursts.append(len(current_burst))
            current_burst = []
    
    # Should have at least one burst
    assert len(bursts) > 0, "Should have at least one burst of 3+ failures"
    
    # Bursts should be in range 3-5
    for burst_size in bursts:
        assert 3 <= burst_size <= 5, f"Burst size {burst_size} not in range 3-5"


def test_correlated_failures_provider_outage():
    """Correlated failures affect multiple tools simultaneously."""
    config = FailureConfig(
        intensity=0.15,
        seed=42,
        enable_correlation=True
    )
    injector = FailureSimulator(config)
    
    # Check if multiple tools fail at the same call index
    tools = ["book_restaurant", "send_email", "lookup_contact"]
    
    # Make 50 calls and track which call indices have correlated failures
    correlated_calls = []
    for i in range(50):
        # Begin correlation group for this iteration
        injector.begin_correlation_group()
        
        decisions = []
        for tool in tools:
            decisions.append(injector.should_inject_fault(tool, "timeout"))
        
        # If all tools fail at same index, it's correlated
        if all(decisions):
            correlated_calls.append(i)
    
    # Should have at least one correlated failure
    assert len(correlated_calls) > 0, "Should have at least one correlated failure"


def test_partial_success_timeout_variant():
    """Partial success: tool succeeded but response lost."""
    config = FailureConfig(
        intensity=0.15,
        seed=42,
        enable_partial_success=True
    )
    injector = FailureSimulator(config)
    
    # Inject partial success fault
    original_result = {
        "success": True,
        "booking_ref": "TEST123",
        "restaurant": "Casa Pepe"
    }
    
    result = injector.inject_fault("book_restaurant", "partial_success", original_result)
    
    # Result should indicate timeout but state was updated
    assert "fault_injected" in result
    assert result["fault_type"] == "partial_success"
    assert "error" in result or result.get("success") is False
    assert "state_updated" in result
    assert result["state_updated"] is True


def test_burst_determinism():
    """Bursts are deterministic with same seed."""
    config1 = FailureConfig(intensity=0.15, seed=42, enable_bursts=True)
    injector1 = FailureSimulator(config1)
    
    config2 = FailureConfig(intensity=0.15, seed=42, enable_bursts=True)
    injector2 = FailureSimulator(config2)
    
    # Make 50 decisions
    decisions1 = [injector1.should_inject_fault("book_restaurant", "timeout") for _ in range(50)]
    decisions2 = [injector2.should_inject_fault("book_restaurant", "timeout") for _ in range(50)]
    
    # Same seed should produce same burst pattern
    assert decisions1 == decisions2


def test_correlation_determinism():
    """Correlated failures are deterministic with same seed."""
    config1 = FailureConfig(intensity=0.15, seed=42, enable_correlation=True)
    injector1 = FailureSimulator(config1)
    
    config2 = FailureConfig(intensity=0.15, seed=42, enable_correlation=True)
    injector2 = FailureSimulator(config2)
    
    tools = ["book_restaurant", "send_email", "lookup_contact"]
    
    # Make 20 calls across tools
    decisions1 = []
    decisions2 = []
    for i in range(20):
        injector1.begin_correlation_group()
        injector2.begin_correlation_group()
        
        for tool in tools:
            decisions1.append(injector1.should_inject_fault(tool, "timeout"))
            decisions2.append(injector2.should_inject_fault(tool, "timeout"))
    
    # Same seed should produce same correlation pattern
    assert decisions1 == decisions2
