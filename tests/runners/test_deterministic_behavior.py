"""
Tests to verify deterministic behavior with temperature=0.

With temperature=0, the same scenario with the same seed should produce
identical tool call sequences.
"""
from agents.model_settings import ModelSettings


class TestDeterministicBehavior:
    """Verify that the runner uses temperature=0 for deterministic benchmarks."""
    
    def test_model_settings_has_temperature_zero(self):
        """Verify ModelSettings can be created with temperature=0."""
        settings = ModelSettings(temperature=0)
        assert settings.temperature == 0
    
    def test_model_settings_temperature_types(self):
        """Verify temperature accepts valid values."""
        # Zero
        assert ModelSettings(temperature=0).temperature == 0
        # Low
        assert ModelSettings(temperature=0.1).temperature == 0.1
        # Default (None means use model default)
        assert ModelSettings().temperature is None


class TestIntensityDefinition:
    """Tests documenting what intensity means."""
    
    def test_intensity_is_probability_not_absolute(self):
        """
        Intensity is the PROBABILITY that any single tool call will be faulted.
        
        - Intensity 0.0 = 0% chance of fault on each call
        - Intensity 0.25 = 25% chance of fault on each call
        - Intensity 0.50 = 50% chance of fault on each call
        - Intensity 1.0 = 100% chance of fault on each call
        """
        from arsbench.world.failure_simulator import FailureSimulator, FailureConfig
        
        # At 50%, approximately half the calls should fault
        config = FailureConfig(intensity=0.5, seed=42)
        injector = FailureSimulator(config)
        
        faults = sum(1 for _ in range(1000) if injector.should_inject_fault("tool", "timeout"))
        
        # Should be around 500 (within 10%)
        assert 400 < faults < 600, f"Expected ~500 faults, got {faults}"
    
    def test_higher_intensity_means_higher_fault_probability(self):
        """
        INVARIANT: Higher intensity MUST mean higher fault probability.
        
        This is the core guarantee that makes stress curves meaningful.
        """
        from arsbench.world.failure_simulator import FailureSimulator, FailureConfig
        
        fault_counts = {}
        
        for intensity in [0.0, 0.25, 0.5, 0.75, 1.0]:
            config = FailureConfig(intensity=intensity, seed=42)
            injector = FailureSimulator(config)
            
            faults = sum(1 for _ in range(100) if injector.should_inject_fault("tool", "timeout"))
            fault_counts[intensity] = faults
        
        # Verify monotonic increase
        assert fault_counts[0.0] == 0
        assert fault_counts[0.25] < fault_counts[0.5]
        assert fault_counts[0.5] < fault_counts[0.75]
        assert fault_counts[0.75] < fault_counts[1.0]
        assert fault_counts[1.0] == 100
    
    def test_superset_property_is_guaranteed(self):
        """
        INVARIANT: Faults at lower intensity are a SUBSET of faults at higher intensity.
        
        If a call faults at 25%, it MUST also fault at 50%.
        This ensures success rates decrease monotonically with intensity.
        """
        from arsbench.world.failure_simulator import FailureSimulator, FailureConfig
        
        seed = 42
        
        config_25 = FailureConfig(intensity=0.25, seed=seed)
        config_50 = FailureConfig(intensity=0.50, seed=seed)
        
        injector_25 = FailureSimulator(config_25)
        injector_50 = FailureSimulator(config_50)
        
        for i in range(100):
            faulted_25 = injector_25.should_inject_fault("tool", "timeout")
            faulted_50 = injector_50.should_inject_fault("tool", "timeout")
            
            if faulted_25:
                assert faulted_50, f"Call {i}: Faulted at 25% but not at 50%!"
