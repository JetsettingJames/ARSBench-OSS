"""Tests for rate limiter logic and thread safety."""

import threading
from unittest.mock import MagicMock, patch


from arsbench.runners.rate_limiter import (
    GlobalRateLimiter,
    RateLimiter,
    get_global_rate_limiter,
    get_rate_limiter,
)


# Test RateLimiter initialization


def test_rate_limiter_init():
    """Test RateLimiter initialization with default limits."""
    limiter = RateLimiter("gpt-5.2")
    assert limiter.model == "gpt-5.2"
    assert limiter.rpm_limit > 0
    assert limiter.tpm_limit > 0
    assert limiter.rps_limit > 0
    assert limiter.global_limiter is None


def test_rate_limiter_init_with_global_limiter():
    """Test RateLimiter initialization with global limiter."""
    global_limiter = GlobalRateLimiter()
    limiter = RateLimiter("gpt-5.2", global_limiter=global_limiter)
    assert limiter.global_limiter is global_limiter


# Test rate limiter acquire method with mocked time


@patch("arsbench.runners.rate_limiter.time.time")
@patch("arsbench.runners.rate_limiter.time.sleep")
def test_rate_limiter_acquire_below_limits(mock_sleep, mock_time):
    """Test that acquire() doesn't block when limits are not exceeded."""
    mock_time.return_value = 1000.0
    limiter = RateLimiter("gpt-5.2")
    # Set low limits for testing
    limiter.rpm_limit = 10
    limiter.tpm_limit = 1000
    limiter.rps_limit = 5

    # Should not block
    limiter.acquire(tokens=100)
    mock_sleep.assert_not_called()


@patch("arsbench.runners.rate_limiter.time.time")
@patch("arsbench.runners.rate_limiter.time.sleep")
def test_rate_limiter_rps_limit_enforcement(mock_sleep, mock_time):
    """Test that RPS limit is enforced (per-second burst limit)."""
    base_time = 1000.0
    mock_time.return_value = base_time
    limiter = RateLimiter("gpt-5.2")
    limiter.rps_limit = 2  # Only 2 requests per second

    # First two requests should succeed
    limiter.acquire()
    limiter.acquire()

    # Third request in same second should block
    # Simulate that we're still in the same second
    mock_time.return_value = base_time + 0.1
    limiter.acquire()
    # Should have slept to wait for oldest request to be 1 second old
    assert mock_sleep.called


@patch("arsbench.runners.rate_limiter.time.time")
@patch("arsbench.runners.rate_limiter.time.sleep")
def test_rate_limiter_rpm_limit_enforcement(mock_sleep, mock_time):
    """Test that RPM limit is enforced."""
    base_time = 1000.0
    mock_time.return_value = base_time
    limiter = RateLimiter("gpt-5.2")
    limiter.rpm_limit = 3  # Only 3 requests per minute

    # Make 3 requests
    for _ in range(3):
        limiter.acquire()

    # Fourth request should block
    mock_time.return_value = base_time + 1.0
    limiter.acquire()
    assert mock_sleep.called


@patch("arsbench.runners.rate_limiter.time.time")
@patch("arsbench.runners.rate_limiter.time.sleep")
def test_rate_limiter_tpm_limit_enforcement(mock_sleep, mock_time):
    """Test that TPM limit is enforced."""
    base_time = 1000.0
    mock_time.return_value = base_time
    limiter = RateLimiter("gpt-5.2")
    limiter.tpm_limit = 500  # Only 500 tokens per minute

    # Use 400 tokens
    limiter.acquire(tokens=400)

    # Try to use 200 more (exceeds limit of 500)
    mock_time.return_value = base_time + 1.0
    limiter.acquire(tokens=200)
    assert mock_sleep.called


@patch("arsbench.runners.rate_limiter.time.time")
def test_rate_limiter_window_cleanup(mock_time):
    """Test that old windows are cleaned up."""
    base_time = 1000.0
    mock_time.return_value = base_time
    limiter = RateLimiter("gpt-5.2")

    # Make some requests in first minute
    for _ in range(5):
        limiter.acquire()

    # Move to next minute
    mock_time.return_value = base_time + 65.0

    # Make requests in new minute
    for _ in range(3):
        limiter.acquire()

    # Old windows should be cleaned up
    stats = limiter.get_stats()
    # Should only count requests in current window
    assert stats["current_rpm"] <= 3


@patch("arsbench.runners.rate_limiter.time.time")
def test_rate_limiter_global_coordination(mock_time):
    """Test that global limiter is called before per-model limiter."""
    base_time = 1000.0
    mock_time.return_value = base_time

    global_limiter = GlobalRateLimiter()
    global_limiter.rps_limit = 2
    global_acquired = []

    def mock_global_acquire(tokens=0, max_wait_time=None):
        global_acquired.append(tokens)

    global_limiter.acquire = MagicMock(side_effect=mock_global_acquire)

    limiter = RateLimiter("gpt-5.2", global_limiter=global_limiter)
    limiter.acquire(tokens=100)

    # Global limiter should have been called with tokens and max_wait_time
    assert global_limiter.acquire.called
    call_args = global_limiter.acquire.call_args
    assert call_args.kwargs["tokens"] == 100
    assert "max_wait_time" in call_args.kwargs


# Test get_stats method


@patch("arsbench.runners.rate_limiter.time.time")
def test_rate_limiter_get_stats(mock_time):
    """Test that get_stats returns accurate statistics."""
    base_time = 1000.0
    mock_time.return_value = base_time
    limiter = RateLimiter("gpt-5.2")
    limiter.rpm_limit = 100
    limiter.tpm_limit = 1000
    limiter.rps_limit = 10

    # Make some requests
    limiter.acquire(tokens=100)
    limiter.acquire(tokens=200)

    stats = limiter.get_stats()
    assert stats["model"] == "gpt-5.2"
    assert stats["rpm_limit"] == 100
    assert stats["tpm_limit"] == 1000
    assert stats["rps_limit"] == 10
    assert stats["current_rpm"] == 2
    assert stats["current_tpm"] == 300
    assert stats["current_rps"] == 2
    assert stats["rpm_usage_pct"] == 2.0  # 2/100 * 100
    assert stats["tpm_usage_pct"] == 30.0  # 300/1000 * 100
    assert stats["rps_usage_pct"] == 20.0  # 2/10 * 100


# Test GlobalRateLimiter


def test_global_rate_limiter_init():
    """Test GlobalRateLimiter initialization."""
    limiter = GlobalRateLimiter()
    assert limiter.rpm_limit > 0
    assert limiter.tpm_limit > 0
    assert limiter.rps_limit > 0


@patch("arsbench.runners.rate_limiter.time.time")
@patch("arsbench.runners.rate_limiter.time.sleep")
def test_global_rate_limiter_enforces_limits(mock_sleep, mock_time):
    """Test that GlobalRateLimiter enforces limits."""
    base_time = 1000.0
    mock_time.return_value = base_time
    limiter = GlobalRateLimiter()
    limiter.rps_limit = 2

    # First two requests should succeed
    limiter.acquire()
    limiter.acquire()

    # Third request should block
    mock_time.return_value = base_time + 0.1
    limiter.acquire()
    assert mock_sleep.called


# Test singleton functions


def test_get_global_rate_limiter_singleton():
    """Test that get_global_rate_limiter returns the same instance."""
    limiter1 = get_global_rate_limiter()
    limiter2 = get_global_rate_limiter()
    assert limiter1 is limiter2


def test_get_rate_limiter_singleton():
    """Test that get_rate_limiter returns the same instance for a model."""
    # Clear any existing instances by importing fresh
    limiter1 = get_rate_limiter("test-model")
    limiter2 = get_rate_limiter("test-model")
    assert limiter1 is limiter2


def test_get_rate_limiter_different_models():
    """Test that different models get different rate limiter instances."""
    limiter1 = get_rate_limiter("model-1")
    limiter2 = get_rate_limiter("model-2")
    assert limiter1 is not limiter2
    assert limiter1.model == "model-1"
    assert limiter2.model == "model-2"


def test_get_rate_limiter_with_global():
    """Test that get_rate_limiter with use_global=True uses global limiter."""
    limiter = get_rate_limiter("test-model", use_global=True)
    assert limiter.global_limiter is not None


def test_get_rate_limiter_without_global():
    """Test that get_rate_limiter with use_global=False doesn't use global limiter."""
    # Note: This tests the parameter, but once a limiter is created with global,
    # it will keep that global limiter. This is a limitation of the singleton pattern.
    # For a fresh test, we'd need to reset the singleton, which isn't exposed.
    # So we test the initialization path indirectly.
    limiter = RateLimiter("test-no-global", global_limiter=None)
    assert limiter.global_limiter is None


# Test thread safety


def test_rate_limiter_thread_safety():
    """Test that rate limiter is thread-safe under concurrent access."""
    limiter = RateLimiter("gpt-5.2")
    limiter.rpm_limit = 1000  # High limit to avoid blocking
    limiter.tpm_limit = 100000
    limiter.rps_limit = 100

    results = []
    errors = []

    def acquire_request(thread_id: int):
        try:
            for _ in range(10):
                limiter.acquire(tokens=100)
                results.append(thread_id)
        except Exception as e:
            errors.append(e)

    threads = []
    for i in range(5):
        thread = threading.Thread(target=acquire_request, args=(i,))
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join(timeout=5.0)
        assert not thread.is_alive(), "Thread did not complete"

    # Should have no errors
    assert len(errors) == 0
    # Should have all results (5 threads * 10 requests = 50)
    assert len(results) == 50


def test_rate_limiter_get_stats_thread_safety():
    """Test that get_stats is thread-safe under concurrent access."""
    limiter = RateLimiter("gpt-5.2")
    limiter.rpm_limit = 1000
    limiter.tpm_limit = 100000
    limiter.rps_limit = 100

    stats_list = []
    errors = []

    def acquire_and_get_stats():
        try:
            limiter.acquire(tokens=100)
            stats = limiter.get_stats()
            stats_list.append(stats)
        except Exception as e:
            errors.append(e)

    threads = []
    for _ in range(10):
        thread = threading.Thread(target=acquire_and_get_stats)
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join(timeout=5.0)

    assert len(errors) == 0
    assert len(stats_list) == 10
    # All stats should have valid structure
    for stats in stats_list:
        assert "model" in stats
        assert "current_rpm" in stats
        assert "current_tpm" in stats
        assert "current_rps" in stats


def test_global_rate_limiter_thread_safety():
    """Test that GlobalRateLimiter is thread-safe under concurrent access."""
    limiter = GlobalRateLimiter()
    limiter.rpm_limit = 1000
    limiter.tpm_limit = 100000
    limiter.rps_limit = 100

    results = []
    errors = []

    def acquire_request(thread_id: int):
        try:
            for _ in range(10):
                limiter.acquire(tokens=100)
                results.append(thread_id)
        except Exception as e:
            errors.append(e)

    threads = []
    for i in range(5):
        thread = threading.Thread(target=acquire_request, args=(i,))
        threads.append(thread)
        thread.start()

    for thread in threads:
        thread.join(timeout=5.0)

    assert len(errors) == 0
    assert len(results) == 50


# Test edge cases


@patch("arsbench.runners.rate_limiter.time.time")
def test_rate_limiter_zero_tokens(mock_time):
    """Test that acquire() works with zero tokens."""
    mock_time.return_value = 1000.0
    limiter = RateLimiter("gpt-5.2")
    limiter.acquire(tokens=0)
    stats = limiter.get_stats()
    assert stats["current_tpm"] == 0


@patch("arsbench.runners.rate_limiter.time.time")
def test_rate_limiter_zero_limits(mock_time):
    """Test behavior with zero limits (edge case)."""
    mock_time.return_value = 1000.0
    limiter = RateLimiter("gpt-5.2")
    limiter.rpm_limit = 0
    limiter.tpm_limit = 0
    limiter.rps_limit = 0

    # Should still work (just always block, but we test it doesn't crash)
    # With zero limits, get_stats should handle division by zero
    stats = limiter.get_stats()
    assert "rpm_usage_pct" in stats
    assert stats["rpm_usage_pct"] == 0  # Should handle zero limit gracefully


@patch("arsbench.runners.rate_limiter.time.time")
def test_rate_limiter_very_high_limits(mock_time):
    """Test behavior with very high limits."""
    mock_time.return_value = 1000.0
    limiter = RateLimiter("gpt-5.2")
    limiter.rpm_limit = 1000000
    limiter.tpm_limit = 100000000
    limiter.rps_limit = 100000

    # Should not block with high limits
    for _ in range(100):
        limiter.acquire(tokens=1000)
    stats = limiter.get_stats()
    assert stats["current_rpm"] == 100

