"""
Test that success rate is MONOTONICALLY DECREASING with fault intensity.

This is the key invariant: higher fault intensity MUST produce worse outcomes.
"""
from arsbench.world.failure_simulator import FailureSimulator, FailureConfig


class TestMonotonicFaultPattern:
    """
    The issue: Different intensities produce DIFFERENT random patterns,
    not just MORE or FEWER faults in the SAME pattern.
    
    Fix: Pre-generate random values and use threshold comparison.
    This ensures any fault at 25% also occurs at 50%.
    """
    
    def test_fault_pattern_is_superset_at_higher_intensity(self):
        """
        CRITICAL: Faults at lower intensity should be a SUBSET of faults at higher intensity.
        
        If call N faults at 25%, it MUST also fault at 50%.
        This ensures monotonic degradation.
        """
        seed = 42
        num_calls = 20
        
        # Get fault pattern at 25%
        config_25 = FailureConfig(intensity=0.25, seed=seed)
        injector_25 = FailureSimulator(config_25)
        pattern_25 = [injector_25.should_inject_fault("tool", "timeout") for _ in range(num_calls)]
        
        # Get fault pattern at 50%
        config_50 = FailureConfig(intensity=0.50, seed=seed)
        injector_50 = FailureSimulator(config_50)
        pattern_50 = [injector_50.should_inject_fault("tool", "timeout") for _ in range(num_calls)]
        
        # Check superset property: if pattern_25[i] is True, pattern_50[i] MUST be True
        for i in range(num_calls):
            if pattern_25[i]:  # Faulted at 25%
                assert pattern_50[i], \
                    f"Call {i}: Faulted at 25% but NOT at 50%! This violates monotonicity."
        
        # Also verify that 50% has >= faults than 25%
        assert sum(pattern_50) >= sum(pattern_25), \
            "50% should have at least as many faults as 25%"
    
    def test_superset_property_across_multiple_intensities(self):
        """Test superset property holds across all intensity levels."""
        seed = 123
        num_calls = 50
        
        intensities = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
        patterns = {}
        
        for intensity in intensities:
            config = FailureConfig(intensity=intensity, seed=seed)
            injector = FailureSimulator(config)
            patterns[intensity] = [injector.should_inject_fault("tool", "timeout") for _ in range(num_calls)]
        
        # Check superset property between consecutive intensities
        for i in range(len(intensities) - 1):
            lower = intensities[i]
            higher = intensities[i + 1]
            
            for j in range(num_calls):
                if patterns[lower][j]:
                    assert patterns[higher][j], \
                        f"Call {j}: Faulted at {lower*100:.0f}% but NOT at {higher*100:.0f}%!"
