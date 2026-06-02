"""Tests for merged FailureSimulator behavior (Phase 1.1 TDD)."""

import pytest

from arsbench.world.failure_simulator import FailureSimulator, FailureConfig


def test_fault_injector_deterministic_same_seed():
    """Same seed produces same fault decisions (golden test)."""
    # Create two injectors with same seed
    config1 = FailureConfig(intensity=0.15, seed=42)
    injector1 = FailureSimulator(config1)
    
    config2 = FailureConfig(intensity=0.15, seed=42)
    injector2 = FailureSimulator(config2)
    
    # Make 10 fault decisions
    decisions1 = []
    decisions2 = []
    
    for i in range(10):
        decisions1.append(injector1.should_inject_fault("book_restaurant", "timeout"))
        decisions2.append(injector2.should_inject_fault("book_restaurant", "timeout"))
    
    # Same seed should produce same decisions
    assert decisions1 == decisions2


def test_fault_injector_intensity_mapping():
    """Intensity correctly maps to fault probability."""
    # Test 0% intensity - should never inject faults
    config_zero = FailureConfig(intensity=0.0, seed=42)
    injector_zero = FailureSimulator(config_zero)
    
    decisions_zero = [
        injector_zero.should_inject_fault("book_restaurant", "timeout")
        for _ in range(100)
    ]
    assert all(d is False for d in decisions_zero), "0% intensity should never inject faults"
    
    # Test 5% intensity - should inject ~5% of the time
    config_five = FailureConfig(intensity=0.05, seed=42)
    injector_five = FailureSimulator(config_five)
    
    decisions_five = [
        injector_five.should_inject_fault("book_restaurant", "timeout")
        for _ in range(1000)
    ]
    fault_rate = sum(decisions_five) / len(decisions_five)
    assert 0.02 < fault_rate < 0.08, f"5% intensity should inject ~5% of faults, got {fault_rate*100}%"
    
    # Test 30% intensity - should inject ~30% of the time
    config_thirty = FailureConfig(intensity=0.30, seed=42)
    injector_thirty = FailureSimulator(config_thirty)
    
    decisions_thirty = [
        injector_thirty.should_inject_fault("book_restaurant", "timeout")
        for _ in range(1000)
    ]
    fault_rate = sum(decisions_thirty) / len(decisions_thirty)
    assert 0.25 < fault_rate < 0.35, f"30% intensity should inject ~30% of faults, got {fault_rate*100}%"


def test_fault_injector_merged_interface():
    """Merged injector has single config object."""
    # Small config object replaces complex profile system
    config = FailureConfig(
        intensity=0.15,
        seed=42,
        fault_types=["timeout", "schema_drift", "rate_limit"]
    )
    injector = FailureSimulator(config)
    
    # Verify config is stored
    assert injector.config.intensity == 0.15
    assert injector.config.seed == 42
    assert injector.config.fault_types == ["timeout", "schema_drift", "rate_limit"]


def test_fault_injector_only_three_types_supported():
    """Only timeout, schema_drift, rate_limit are supported."""
    config = FailureConfig(intensity=0.15, seed=42)
    injector = FailureSimulator(config)
    
    # These should work
    injector.should_inject_fault("book_restaurant", "timeout")
    injector.should_inject_fault("book_restaurant", "schema_drift")
    injector.should_inject_fault("book_restaurant", "rate_limit")
    
    # Removed fault types should raise error
    with pytest.raises(ValueError, match="Unsupported fault type"):
        injector.should_inject_fault("book_restaurant", "malformed_json")
    
    with pytest.raises(ValueError, match="Unsupported fault type"):
        injector.should_inject_fault("book_restaurant", "stream_interrupt")
