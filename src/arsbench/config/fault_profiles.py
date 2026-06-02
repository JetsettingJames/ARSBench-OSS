"""Intensity-based fault configuration for ARSBench.

Replaces the old fault profile JSON system with a simple intensity parameter.
"""

from typing import Any
from arsbench.world.failure_simulator import FailureConfig

# DELETED: Old fault profiles are no longer supported
# Use generate_fault_config_from_intensity() instead
FAULT_PROFILES: dict[str, list[dict[str, Any]]] = {}


def get_fault_profile(profile_name: str | None) -> list[dict[str, Any]]:
    """
    DEPRECATED: Old fault profile system removed.
    
    Use generate_fault_config_from_intensity() instead.

    Args:
        profile_name: Name of the fault profile (DEPRECATED)

    Returns:
        Empty list (old profiles removed)
    """
    return []


def generate_fault_config_from_intensity(
    intensity: float, 
    seed: int | None = None,
    enable_bursts: bool = False,  # Disabled for predictable fault rates
    enable_correlation: bool = False,  # Disabled for predictable fault rates
    enable_partial_success: bool = False,  # Disabled for simplicity
    post_timeout_probability: float | None = None,  # Override post-timeout probability
) -> FailureConfig:
    """
    Generate a FailureConfig from an intensity percentage.
    
    This replaces the old fault profile system with a simple intensity parameter.
    Intensity directly maps to fault probability across all 3 core fault types.
    
    Args:
        intensity: Fault intensity from 0.0 to 1.0 (e.g., 0.05 = 5%, 0.30 = 30%)
        seed: Random seed for deterministic fault injection (default: None)
        enable_bursts: Enable burst scheduling (clustered failures)
        enable_correlation: Enable correlated failures across tools
        enable_partial_success: Enable partial success variant (state updates but response lost)
    
    Returns:
        FailureConfig object ready for use with FailureSimulator
        
    Raises:
        ValueError: If intensity is outside [0.0, 1.0] range
    """
    if not (0.0 <= intensity <= 1.0):
        raise ValueError(f"Intensity must be in range [0.0, 1.0], got {intensity}")
    
    # HARD MODE: Only use timeout (actually fails the call)
    # schema_drift doesn't fail, rate_limit is retryable
    fault_types = ["timeout"]
    
    config = FailureConfig(
        intensity=intensity,
        seed=seed,
        fault_types=fault_types,
        enable_bursts=enable_bursts,
        enable_correlation=enable_correlation,
        enable_partial_success=enable_partial_success,
    )
    
    # Override post-timeout probability if provided
    if post_timeout_probability is not None:
        config.post_timeout_probability = post_timeout_probability
    
    return config
