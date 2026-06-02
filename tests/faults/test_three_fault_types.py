"""Tests for 3 fault types only (Phase 1.2 TDD)."""

import pytest

from arsbench.world.failure_simulator import FailureConfig, FailureSimulator


def test_only_three_fault_types_exist():
    """Only timeout, schema_drift, rate_limit are available."""
    # FailureSimulator should only support 3 types
    assert FailureSimulator.SUPPORTED_FAULT_TYPES == {"timeout", "schema_drift", "rate_limit"}
    
    # Config should validate fault types
    config = FailureConfig(intensity=0.15, seed=42, fault_types=["timeout", "schema_drift", "rate_limit"])
    injector = FailureSimulator(config)
    
    # Should succeed for supported types
    injector.should_inject_fault("book_restaurant", "timeout")
    injector.should_inject_fault("book_restaurant", "schema_drift")
    injector.should_inject_fault("book_restaurant", "rate_limit")


def test_removed_fault_types_not_available():
    """Removed fault types (malformed_json, etc.) are not available."""
    removed_types = [
        "malformed_json",
        "stream_interrupt",
        "context_loss",
        "stale_data",
        "deceptive_success"
    ]
    
    config = FailureConfig(intensity=0.15, seed=42)
    injector = FailureSimulator(config)
    
    for fault_type in removed_types:
        with pytest.raises(ValueError, match="Unsupported fault type"):
            injector.should_inject_fault("book_restaurant", fault_type)


def test_fault_injector_only_uses_three_types():
    """FailureSimulator only injects timeout, schema_drift, rate_limit."""
    config = FailureConfig(
        intensity=1.0,  # Always inject
        seed=42,
        fault_types=["timeout", "schema_drift", "rate_limit"]
    )
    injector = FailureSimulator(config)
    
    # Test each supported type can be injected
    for fault_type in ["timeout", "schema_drift", "rate_limit"]:
        result = injector.inject_fault("book_restaurant", fault_type, {"booking_ref": "TEST123"})
        assert "fault_injected" in result
        assert result["fault_type"] == fault_type


def test_removed_types_cannot_be_configured():
    """Removed fault types cannot be added to config."""
    with pytest.raises(ValueError, match="Unsupported fault type"):
        config = FailureConfig(
            intensity=0.15,
            seed=42,
            fault_types=["timeout", "malformed_json"]  # malformed_json removed
        )
        FailureSimulator(config)
