"""Tests for runner configuration functions."""

import os
from unittest.mock import patch


from arsbench.config.runner_config import (
    DEFAULT_CLIENT_CONFIG,
    DEFAULT_RATE_LIMITS,
    DEFAULT_RETRY_CONFIG,
    GLOBAL_RATE_LIMITS,
    get_client_config,
    get_global_rate_limits,
    get_rate_limits,
    get_retry_config,
)


# Test get_rate_limits


def test_get_rate_limits_default_model():
    """Test that default rate limits are returned for known model."""
    limits = get_rate_limits("gpt-5.2")
    assert "rpm" in limits
    assert "tpm" in limits
    assert "rps" in limits
    assert limits["rpm"] == DEFAULT_RATE_LIMITS["gpt-5.2"]["rpm"]
    assert limits["tpm"] == DEFAULT_RATE_LIMITS["gpt-5.2"]["tpm"]
    assert limits["rps"] == DEFAULT_RATE_LIMITS["gpt-5.2"]["rps"]


def test_get_rate_limits_unknown_model_fallback():
    """Test that unknown models fall back to default limits."""
    limits = get_rate_limits("unknown-model-xyz")
    assert limits == DEFAULT_RATE_LIMITS["default"]


def test_get_rate_limits_env_override_rpm():
    """Test that RPM can be overridden via environment variable."""
    # Model "gpt-5.2" becomes "GPT_5.2" (dot stays in env var name)
    env_key = "ARSBENCH_GPT_5.2_RPM"
    # Save original value
    original_value = os.environ.get(env_key)
    try:
        os.environ[env_key] = "5000"
        limits = get_rate_limits("gpt-5.2")
        assert limits["rpm"] == 5000
        assert limits["tpm"] == DEFAULT_RATE_LIMITS["gpt-5.2"]["tpm"]  # Unchanged
    finally:
        # Restore original value
        if original_value is not None:
            os.environ[env_key] = original_value
        elif env_key in os.environ:
            del os.environ[env_key]


def test_get_rate_limits_env_override_tpm():
    """Test that TPM can be overridden via environment variable."""
    env_key = "ARSBENCH_GPT_5.2_TPM"
    original_value = os.environ.get(env_key)
    try:
        os.environ[env_key] = "500000"
        limits = get_rate_limits("gpt-5.2")
        assert limits["tpm"] == 500000
        assert limits["rpm"] == DEFAULT_RATE_LIMITS["gpt-5.2"]["rpm"]  # Unchanged
    finally:
        if original_value is not None:
            os.environ[env_key] = original_value
        elif env_key in os.environ:
            del os.environ[env_key]


def test_get_rate_limits_env_override_rps():
    """Test that RPS can be overridden via environment variable."""
    env_key = "ARSBENCH_GPT_5.2_RPS"
    original_value = os.environ.get(env_key)
    try:
        os.environ[env_key] = "50"
        limits = get_rate_limits("gpt-5.2")
        assert limits["rps"] == 50
    finally:
        if original_value is not None:
            os.environ[env_key] = original_value
        elif env_key in os.environ:
            del os.environ[env_key]


def test_get_rate_limits_env_override_all():
    """Test that all limits can be overridden via environment variables."""
    env_keys = ["ARSBENCH_GPT_5.2_RPM", "ARSBENCH_GPT_5.2_TPM", "ARSBENCH_GPT_5.2_RPS"]
    original_values = {key: os.environ.get(key) for key in env_keys}
    try:
        os.environ["ARSBENCH_GPT_5.2_RPM"] = "3000"
        os.environ["ARSBENCH_GPT_5.2_TPM"] = "300000"
        os.environ["ARSBENCH_GPT_5.2_RPS"] = "30"
        limits = get_rate_limits("gpt-5.2")
        assert limits["rpm"] == 3000
        assert limits["tpm"] == 300000
        assert limits["rps"] == 30
    finally:
        for key in env_keys:
            if original_values[key] is not None:
                os.environ[key] = original_values[key]
            elif key in os.environ:
                del os.environ[key]


def test_get_rate_limits_env_invalid_value_ignored():
    """Test that invalid environment variable values are ignored."""
    env_key = "ARSBENCH_GPT_5_2_RPM"
    with patch.dict(os.environ, {env_key: "not-a-number"}):
        limits = get_rate_limits("gpt-5.2")
        # Should use default value, not crash
        assert limits["rpm"] == DEFAULT_RATE_LIMITS["gpt-5.2"]["rpm"]


def test_get_rate_limits_model_name_transformation():
    """Test that model names with dashes are transformed correctly for env vars."""
    # Model name "gpt-5.2" becomes "GPT_5.2" (dashes to underscores, dots stay)
    env_key = "ARSBENCH_GPT_5.2_RPM"
    original_value = os.environ.get(env_key)
    try:
        os.environ[env_key] = "7777"
        limits = get_rate_limits("gpt-5.2")
        assert limits["rpm"] == 7777
    finally:
        if original_value is not None:
            os.environ[env_key] = original_value
        elif env_key in os.environ:
            del os.environ[env_key]


def test_get_rate_limits_model_name_with_underscores():
    """Test that model names with underscores work correctly."""
    env_key = "ARSBENCH_TEST_MODEL_RPM"
    with patch.dict(os.environ, {env_key: "1234"}):
        limits = get_rate_limits("test-model")
        assert limits["rpm"] == 1234


# Test get_global_rate_limits


def test_get_global_rate_limits_default():
    """Test that default global rate limits are returned."""
    limits = get_global_rate_limits()
    assert limits["rpm"] == GLOBAL_RATE_LIMITS["rpm"]
    assert limits["tpm"] == GLOBAL_RATE_LIMITS["tpm"]
    assert limits["rps"] == GLOBAL_RATE_LIMITS["rps"]


def test_get_global_rate_limits_env_override_rpm():
    """Test that global RPM can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_GLOBAL_RPM": "15000"}):
        limits = get_global_rate_limits()
        assert limits["rpm"] == 15000
        assert limits["tpm"] == GLOBAL_RATE_LIMITS["tpm"]  # Unchanged


def test_get_global_rate_limits_env_override_tpm():
    """Test that global TPM can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_GLOBAL_TPM": "1500000"}):
        limits = get_global_rate_limits()
        assert limits["tpm"] == 1500000


def test_get_global_rate_limits_env_override_rps():
    """Test that global RPS can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_GLOBAL_RPS": "150"}):
        limits = get_global_rate_limits()
        assert limits["rps"] == 150


def test_get_global_rate_limits_env_invalid_value_ignored():
    """Test that invalid global environment variable values are ignored."""
    with patch.dict(os.environ, {"ARSBENCH_GLOBAL_RPM": "invalid"}):
        limits = get_global_rate_limits()
        assert limits["rpm"] == GLOBAL_RATE_LIMITS["rpm"]


# Test get_retry_config


def test_get_retry_config_default():
    """Test that default retry config is returned."""
    config = get_retry_config()
    assert config["max_retries"] == DEFAULT_RETRY_CONFIG["max_retries"]
    assert config["base_delay_seconds"] == DEFAULT_RETRY_CONFIG["base_delay_seconds"]
    assert config["max_delay_seconds"] == DEFAULT_RETRY_CONFIG["max_delay_seconds"]
    assert config["exponential_base"] == DEFAULT_RETRY_CONFIG["exponential_base"]
    assert config["jitter"] == DEFAULT_RETRY_CONFIG["jitter"]


def test_get_retry_config_env_override_max_retries():
    """Test that max_retries can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_MAX_RETRIES": "3"}):
        config = get_retry_config()
        assert config["max_retries"] == 3
        assert config["base_delay_seconds"] == DEFAULT_RETRY_CONFIG["base_delay_seconds"]  # Unchanged


def test_get_retry_config_env_override_base_delay():
    """Test that base_delay_seconds can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_BASE_DELAY_SECONDS": "2.5"}):
        config = get_retry_config()
        assert config["base_delay_seconds"] == 2.5


def test_get_retry_config_env_override_max_delay():
    """Test that max_delay_seconds can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_MAX_DELAY_SECONDS": "120.0"}):
        config = get_retry_config()
        assert config["max_delay_seconds"] == 120.0


def test_get_retry_config_env_invalid_int_ignored():
    """Test that invalid integer environment variable values are ignored."""
    with patch.dict(os.environ, {"ARSBENCH_MAX_RETRIES": "not-a-number"}):
        config = get_retry_config()
        assert config["max_retries"] == DEFAULT_RETRY_CONFIG["max_retries"]


def test_get_retry_config_env_invalid_float_ignored():
    """Test that invalid float environment variable values are ignored."""
    with patch.dict(os.environ, {"ARSBENCH_BASE_DELAY_SECONDS": "invalid"}):
        config = get_retry_config()
        assert config["base_delay_seconds"] == DEFAULT_RETRY_CONFIG["base_delay_seconds"]


def test_get_retry_config_env_all_overrides():
    """Test that all retry config values can be overridden."""
    with patch.dict(
        os.environ,
        {
            "ARSBENCH_MAX_RETRIES": "7",
            "ARSBENCH_BASE_DELAY_SECONDS": "3.0",
            "ARSBENCH_MAX_DELAY_SECONDS": "90.0",
        },
    ):
        config = get_retry_config()
        assert config["max_retries"] == 7
        assert config["base_delay_seconds"] == 3.0
        assert config["max_delay_seconds"] == 90.0


# Test get_client_config


def test_get_client_config_default():
    """Test that default client config is returned."""
    config = get_client_config()
    assert config["timeout"] == DEFAULT_CLIENT_CONFIG["timeout"]
    assert config["max_retries"] == DEFAULT_CLIENT_CONFIG["max_retries"]


def test_get_client_config_env_override_timeout():
    """Test that timeout can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_CLIENT_TIMEOUT": "600.0"}):
        config = get_client_config()
        assert config["timeout"] == 600.0
        assert config["max_retries"] == DEFAULT_CLIENT_CONFIG["max_retries"]  # Unchanged


def test_get_client_config_env_override_max_retries():
    """Test that max_retries can be overridden via environment variable."""
    with patch.dict(os.environ, {"ARSBENCH_CLIENT_MAX_RETRIES": "2"}):
        config = get_client_config()
        assert config["max_retries"] == 2
        assert config["timeout"] == DEFAULT_CLIENT_CONFIG["timeout"]  # Unchanged


def test_get_client_config_env_invalid_timeout_ignored():
    """Test that invalid timeout environment variable values are ignored."""
    with patch.dict(os.environ, {"ARSBENCH_CLIENT_TIMEOUT": "not-a-number"}):
        config = get_client_config()
        assert config["timeout"] == DEFAULT_CLIENT_CONFIG["timeout"]


def test_get_client_config_env_invalid_max_retries_ignored():
    """Test that invalid max_retries environment variable values are ignored."""
    with patch.dict(os.environ, {"ARSBENCH_CLIENT_MAX_RETRIES": "invalid"}):
        config = get_client_config()
        assert config["max_retries"] == DEFAULT_CLIENT_CONFIG["max_retries"]


def test_get_client_config_env_all_overrides():
    """Test that all client config values can be overridden."""
    with patch.dict(
        os.environ,
        {
            "ARSBENCH_CLIENT_TIMEOUT": "450.0",
            "ARSBENCH_CLIENT_MAX_RETRIES": "1",
        },
    ):
        config = get_client_config()
        assert config["timeout"] == 450.0
        assert config["max_retries"] == 1


# Test edge cases


def test_get_rate_limits_returns_copy():
    """Test that get_rate_limits returns a copy, not a reference to defaults."""
    limits1 = get_rate_limits("gpt-5.2")
    limits2 = get_rate_limits("gpt-5.2")
    # Modifying one shouldn't affect the other
    limits1["rpm"] = 99999
    assert limits2["rpm"] != 99999


def test_get_global_rate_limits_returns_copy():
    """Test that get_global_rate_limits returns a copy."""
    limits1 = get_global_rate_limits()
    limits2 = get_global_rate_limits()
    limits1["rpm"] = 99999
    assert limits2["rpm"] != 99999


def test_get_retry_config_returns_copy():
    """Test that get_retry_config returns a copy."""
    config1 = get_retry_config()
    config2 = get_retry_config()
    config1["max_retries"] = 999
    assert config2["max_retries"] != 999


def test_get_client_config_returns_copy():
    """Test that get_client_config returns a copy."""
    config1 = get_client_config()
    config2 = get_client_config()
    config1["timeout"] = 999.0
    assert config2["timeout"] != 999.0

