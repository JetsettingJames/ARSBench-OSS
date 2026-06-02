"""Runner configuration for rate limits and retry policies."""

import os
from typing import Any

# Default rate limits per model (RPM: requests per minute, TPM: tokens per minute, RPS: requests per second)
# These are conservative defaults based on OpenAI's documented limits
# RPS limits help prevent burst spikes that can trip per-second gates even when per-minute averages are fine
DEFAULT_RATE_LIMITS: dict[str, dict[str, int]] = {
    "gpt-5.2": {"rpm": 10000, "tpm": 1000000, "rps": 100},  # ~1.67 RPS average, 100 RPS burst cap
    "gpt-5.2-pro": {"rpm": 5000, "tpm": 500000, "rps": 50},  # ~0.83 RPS average, 50 RPS burst cap
    "gpt-5-mini": {"rpm": 50000, "tpm": 2000000, "rps": 500},  # ~8.33 RPS average, 500 RPS burst cap
    "gpt-5-nano": {"rpm": 100000, "tpm": 5000000, "rps": 1000},  # ~16.67 RPS average, 1000 RPS burst cap
    # Anthropic Claude models
    "claude-3.5-sonnet": {"rpm": 10000, "tpm": 1000000, "rps": 100},
    "claude-3-opus": {"rpm": 5000, "tpm": 500000, "rps": 50},
    "claude-3-sonnet": {"rpm": 10000, "tpm": 1000000, "rps": 100},
    # Fallback for unknown models
    "default": {"rpm": 10000, "tpm": 1000000, "rps": 100},
}

# Global rate limits (applied across all models/threads to prevent org/project-level burst)
# These are conservative defaults to prevent hitting org-level limits when multiple models run in parallel
GLOBAL_RATE_LIMITS = {
    "rpm": 20000,  # Total RPM across all models
    "tpm": 2000000,  # Total TPM across all models
    "rps": 200,  # Total RPS across all models (burst cap)
}

# OpenAI client configuration
DEFAULT_CLIENT_CONFIG = {
    "timeout": 300.0,  # 5 minutes (matches scenario timeout, prevents SDK's default 10-minute timeout)
    "max_retries": 0,  # Disable SDK retries - we handle retries ourselves with better error handling
}

# Default retry configuration
DEFAULT_RETRY_CONFIG = {
    "max_retries": 5,
    "base_delay_seconds": 1.0,
    "max_delay_seconds": 60.0,
    "exponential_base": 2.0,
    "jitter": True,
}

# Model-specific scenario timeouts (in seconds)
# Slower models need more time to complete scenarios
DEFAULT_SCENARIO_TIMEOUTS: dict[str, int] = {
    "gpt-5.2": 300,  # 5 minutes
    "gpt-5.2-pro": 300,  # 5 minutes
    "gpt-5-mini": 300,  # 5 minutes
    "gpt-5-nano": 300,  # 5 minutes
    "gpt-4o": 450,  # 7.5 minutes (slower than gpt-5.2)
    "gpt-4o-mini": 600,  # 10 minutes (much slower, needs more time)
    "gpt-4": 450,  # 7.5 minutes
    "gpt-4-turbo": 450,  # 7.5 minutes
    # Anthropic Claude models
    "claude-3.5-sonnet": 300,  # 5 minutes
    "claude-3-opus": 450,  # 7.5 minutes (larger model)
    "claude-3-sonnet": 300,  # 5 minutes
    # Fallback for unknown models
    "default": 300,  # 5 minutes
}


def get_rate_limits(model: str) -> dict[str, int]:
    """
    Get rate limits for a model, with environment variable overrides.

    Args:
        model: Model name (e.g., "gpt-5.2")

    Returns:
        Dictionary with "rpm", "tpm", and "rps" keys
    """
    # Check for environment variable overrides
    env_rpm = os.getenv(f"ARSBENCH_{model.upper().replace('-', '_')}_RPM")
    env_tpm = os.getenv(f"ARSBENCH_{model.upper().replace('-', '_')}_TPM")
    env_rps = os.getenv(f"ARSBENCH_{model.upper().replace('-', '_')}_RPS")

    # Get defaults for this model or fallback
    limits = DEFAULT_RATE_LIMITS.get(model, DEFAULT_RATE_LIMITS["default"]).copy()

    # Apply environment variable overrides
    if env_rpm:
        try:
            limits["rpm"] = int(env_rpm)
        except ValueError:
            pass  # Ignore invalid values

    if env_tpm:
        try:
            limits["tpm"] = int(env_tpm)
        except ValueError:
            pass  # Ignore invalid values

    if env_rps:
        try:
            limits["rps"] = int(env_rps)
        except ValueError:
            pass  # Ignore invalid values

    return limits


def get_global_rate_limits() -> dict[str, int]:
    """
    Get global rate limits (applied across all models/threads).

    Returns:
        Dictionary with "rpm", "tpm", and "rps" keys
    """
    limits = GLOBAL_RATE_LIMITS.copy()

    # Check for environment variable overrides
    env_rpm = os.getenv("ARSBENCH_GLOBAL_RPM")
    env_tpm = os.getenv("ARSBENCH_GLOBAL_TPM")
    env_rps = os.getenv("ARSBENCH_GLOBAL_RPS")

    if env_rpm:
        try:
            limits["rpm"] = int(env_rpm)
        except ValueError:
            pass

    if env_tpm:
        try:
            limits["tpm"] = int(env_tpm)
        except ValueError:
            pass

    if env_rps:
        try:
            limits["rps"] = int(env_rps)
        except ValueError:
            pass

    return limits


def get_retry_config() -> dict[str, Any]:
    """
    Get retry configuration with environment variable overrides.

    Returns:
        Dictionary with retry configuration
    """
    config = DEFAULT_RETRY_CONFIG.copy()

    # Check for environment variable overrides
    max_retries = os.getenv("ARSBENCH_MAX_RETRIES")
    if max_retries:
        try:
            config["max_retries"] = int(max_retries)
        except ValueError:
            pass

    base_delay = os.getenv("ARSBENCH_BASE_DELAY_SECONDS")
    if base_delay:
        try:
            config["base_delay_seconds"] = float(base_delay)
        except ValueError:
            pass

    max_delay = os.getenv("ARSBENCH_MAX_DELAY_SECONDS")
    if max_delay:
        try:
            config["max_delay_seconds"] = float(max_delay)
        except ValueError:
            pass

    return config


def get_client_config() -> dict[str, Any]:
    """
    Get OpenAI client configuration with environment variable overrides.

    Returns:
        Dictionary with "timeout" and "max_retries" keys
    """
    config = DEFAULT_CLIENT_CONFIG.copy()

    # Check for environment variable overrides
    timeout = os.getenv("ARSBENCH_CLIENT_TIMEOUT")
    if timeout:
        try:
            config["timeout"] = float(timeout)
        except ValueError:
            pass

    max_retries = os.getenv("ARSBENCH_CLIENT_MAX_RETRIES")
    if max_retries:
        try:
            config["max_retries"] = int(max_retries)
        except ValueError:
            pass

    return config


def get_scenario_timeout(model: str) -> int:
    """
    Get scenario timeout for a model, with environment variable override.

    Args:
        model: Model name (e.g., "gpt-5.2", "gpt-4o-mini")

    Returns:
        Timeout in seconds
    """
    # Check for environment variable override
    env_timeout = os.getenv("ARSBENCH_SCENARIO_TIMEOUT")
    if env_timeout:
        try:
            return int(env_timeout)
        except ValueError:
            pass  # Ignore invalid values

    # Check for model-specific environment variable
    model_env_key = f"ARSBENCH_{model.upper().replace('-', '_')}_SCENARIO_TIMEOUT"
    model_timeout = os.getenv(model_env_key)
    if model_timeout:
        try:
            return int(model_timeout)
        except ValueError:
            pass  # Ignore invalid values

    # Get default for this model or fallback
    return DEFAULT_SCENARIO_TIMEOUTS.get(model, DEFAULT_SCENARIO_TIMEOUTS["default"])

