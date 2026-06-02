"""Rate controller for enforcing RPM/TPM/RPS limits per model and globally."""

import threading
import time
from collections import defaultdict
from typing import Any

from arsbench.config.runner_config import get_rate_limits, get_global_rate_limits


class RateController:
    """Thread-safe rate controller using token bucket algorithm."""

    def __init__(self, model: str, global_limiter: "GlobalRateController | None" = None):
        """
        Initialize rate limiter for a model.

        Args:
            model: Model name (e.g., "gpt-5.2")
            global_limiter: Optional global rate limiter for cross-model coordination
        """
        self.model = model
        limits = get_rate_limits(model)
        self.rpm_limit = limits.get("rpm", 10000)
        self.tpm_limit = limits.get("tpm", 1000000)
        self.rps_limit = limits.get("rps", 100)  # Per-second burst limit
        self.global_limiter = global_limiter

        # Token bucket state
        self._lock = threading.Lock()
        self._rpm_bucket: dict[str, list[float]] = defaultdict(list)  # Per-minute request timestamps
        self._rps_bucket: dict[str, list[float]] = defaultdict(list)  # Per-second request timestamps
        self._tpm_bucket: dict[str, int] = defaultdict(int)  # Per-minute token counts
        self._tpm_window_start: dict[str, float] = defaultdict(float)  # Window start time

    def acquire(self, tokens: int = 0, max_wait_time: float = 65.0) -> None:
        """
        Acquire permission to make a request, blocking if necessary.

        Args:
            tokens: Estimated number of tokens for this request (for TPM tracking)
            max_wait_time: Maximum time to wait in seconds (default: 65s, slightly more than 60s TPM window)
        """
        import time as time_module
        start_time = time_module.time()
        
        # First acquire global limiter permission (if enabled)
        if self.global_limiter:
            elapsed = time_module.time() - start_time
            if elapsed >= max_wait_time:
                raise TimeoutError(f"Rate limiter acquire exceeded max wait time of {max_wait_time}s")
            self.global_limiter.acquire(tokens=tokens, max_wait_time=max_wait_time - elapsed)

        with self._lock:
            current_time = time_module.time()
            window_key = f"{int(current_time // 60)}"  # Minute-based window
            second_key = f"{int(current_time)}"  # Second-based window

            # Clean up old windows (keep only last 2 minutes for RPM, last 2 seconds for RPS)
            old_windows = [k for k in self._rpm_bucket.keys() if int(k) < int(window_key) - 1]
            for old_window in old_windows:
                del self._rpm_bucket[old_window]
                if old_window in self._tpm_bucket:
                    del self._tpm_bucket[old_window]
                if old_window in self._tpm_window_start:
                    del self._tpm_window_start[old_window]

            # Clean up old second windows (keep only last 2 seconds)
            old_second_windows = [k for k in self._rps_bucket.keys() if int(k) < int(second_key) - 1]
            for old_window in old_second_windows:
                del self._rps_bucket[old_window]

            # Check RPS limit first (per-second burst limit)
            current_second_requests = self._rps_bucket[second_key]
            # Remove requests older than 1 second
            current_second_requests[:] = [
                ts for ts in current_second_requests if current_time - ts < 1.0
            ]

            if len(current_second_requests) >= self.rps_limit:
                # Need to wait until oldest request is 1 second old
                oldest_request = min(current_second_requests)
                wait_time = 1.0 - (current_time - oldest_request) + 0.01  # Small buffer
                if wait_time > 0:
                    # Check if we've exceeded max wait time
                    elapsed = time_module.time() - start_time
                    if elapsed + wait_time > max_wait_time:
                        raise TimeoutError(f"Rate limiter RPS wait would exceed max wait time of {max_wait_time}s")
                    time_module.sleep(wait_time)
                    # Re-check after wait
                    current_time = time_module.time()
                    second_key = f"{int(current_time)}"
                    current_second_requests = self._rps_bucket[second_key]
                    current_second_requests[:] = [
                        ts for ts in current_second_requests if current_time - ts < 1.0
                    ]

            # Check RPM limit
            current_window_requests = self._rpm_bucket[window_key]
            # Remove requests older than 1 minute
            current_window_requests[:] = [
                ts for ts in current_window_requests if current_time - ts < 60.0
            ]

            if len(current_window_requests) >= self.rpm_limit:
                # Need to wait until oldest request is 60 seconds old
                oldest_request = min(current_window_requests)
                wait_time = 60.0 - (current_time - oldest_request) + 0.1  # Small buffer
                if wait_time > 0:
                    # Check if we've exceeded max wait time
                    elapsed = time_module.time() - start_time
                    if elapsed + wait_time > max_wait_time:
                        raise TimeoutError(f"Rate limiter RPM wait would exceed max wait time of {max_wait_time}s")
                    time_module.sleep(wait_time)
                    # Re-check after wait
                    current_time = time_module.time()
                    window_key = f"{int(current_time // 60)}"
                    second_key = f"{int(current_time)}"
                    current_window_requests = self._rpm_bucket[window_key]
                    current_window_requests[:] = [
                        ts for ts in current_window_requests if current_time - ts < 60.0
                    ]

            # Check TPM limit
            if tokens > 0:
                # Reset window if we've moved to a new minute
                if window_key not in self._tpm_window_start:
                    self._tpm_window_start[window_key] = current_time

                current_tpm = self._tpm_bucket[window_key]
                if current_tpm + tokens > self.tpm_limit:
                    # Need to wait until window resets
                    window_start = self._tpm_window_start[window_key]
                    wait_time = 60.0 - (current_time - window_start) + 0.1
                    if wait_time > 0:
                        # Check if we've exceeded max wait time
                        elapsed = time_module.time() - start_time
                        if elapsed + wait_time > max_wait_time:
                            raise TimeoutError(f"Rate limiter TPM wait would exceed max wait time of {max_wait_time}s")
                        time_module.sleep(wait_time)
                        # Reset window after wait
                        current_time = time_module.time()
                        window_key = f"{int(current_time // 60)}"
                        second_key = f"{int(current_time)}"
                        self._tpm_bucket[window_key] = 0
                        self._tpm_window_start[window_key] = current_time

                # Record this request
                self._tpm_bucket[window_key] += tokens

            # Record this request timestamp
            self._rpm_bucket[window_key].append(current_time)
            self._rps_bucket[second_key].append(current_time)

    def get_stats(self) -> dict[str, Any]:
        """
        Get current rate limiter statistics.

        Returns:
            Dictionary with current RPM, TPM, and RPS usage
        """
        with self._lock:
            current_time = time.time()
            window_key = f"{int(current_time // 60)}"
            second_key = f"{int(current_time)}"

            # Count requests in current window
            current_window_requests = self._rpm_bucket.get(window_key, [])
            current_window_requests = [
                ts for ts in current_window_requests if current_time - ts < 60.0
            ]
            current_rpm = len(current_window_requests)

            # Get current TPM usage
            current_tpm = self._tpm_bucket.get(window_key, 0)

            # Count requests in current second window
            current_second_requests = self._rps_bucket.get(second_key, [])
            current_second_requests = [
                ts for ts in current_second_requests if current_time - ts < 1.0
            ]
            current_rps = len(current_second_requests)

            return {
                "model": self.model,
                "rpm_limit": self.rpm_limit,
                "tpm_limit": self.tpm_limit,
                "rps_limit": self.rps_limit,
                "current_rpm": current_rpm,
                "current_tpm": current_tpm,
                "current_rps": current_rps,
                "rpm_usage_pct": (current_rpm / self.rpm_limit * 100) if self.rpm_limit > 0 else 0,
                "tpm_usage_pct": (current_tpm / self.tpm_limit * 100) if self.tpm_limit > 0 else 0,
                "rps_usage_pct": (current_rps / self.rps_limit * 100) if self.rps_limit > 0 else 0,
            }


class GlobalRateController:
    """Global rate limiter that coordinates across all models/threads."""

    def __init__(self):
        """Initialize global rate limiter."""
        limits = get_global_rate_limits()
        self.rpm_limit = limits.get("rpm", 20000)
        self.tpm_limit = limits.get("tpm", 2000000)
        self.rps_limit = limits.get("rps", 200)

        # Token bucket state
        self._lock = threading.Lock()
        self._rpm_bucket: dict[str, list[float]] = defaultdict(list)  # Per-minute request timestamps
        self._rps_bucket: dict[str, list[float]] = defaultdict(list)  # Per-second request timestamps
        self._tpm_bucket: dict[str, int] = defaultdict(int)  # Per-minute token counts
        self._tpm_window_start: dict[str, float] = defaultdict(float)  # Window start time

    def acquire(self, tokens: int = 0, max_wait_time: float = 65.0) -> None:
        """
        Acquire permission to make a request, blocking if necessary.

        Args:
            tokens: Estimated number of tokens for this request (for TPM tracking)
            max_wait_time: Maximum time to wait in seconds (default: 65s, slightly more than 60s TPM window)
        """
        import time as time_module
        start_time = time_module.time()
        
        with self._lock:
            current_time = time_module.time()
            window_key = f"{int(current_time // 60)}"  # Minute-based window
            second_key = f"{int(current_time)}"  # Second-based window

            # Clean up old windows
            old_windows = [k for k in self._rpm_bucket.keys() if int(k) < int(window_key) - 1]
            for old_window in old_windows:
                del self._rpm_bucket[old_window]
                if old_window in self._tpm_bucket:
                    del self._tpm_bucket[old_window]
                if old_window in self._tpm_window_start:
                    del self._tpm_window_start[old_window]

            old_second_windows = [k for k in self._rps_bucket.keys() if int(k) < int(second_key) - 1]
            for old_window in old_second_windows:
                del self._rps_bucket[old_window]

            # Check RPS limit first (per-second burst limit)
            current_second_requests = self._rps_bucket[second_key]
            current_second_requests[:] = [
                ts for ts in current_second_requests if current_time - ts < 1.0
            ]

            if len(current_second_requests) >= self.rps_limit:
                oldest_request = min(current_second_requests)
                wait_time = 1.0 - (current_time - oldest_request) + 0.01
                if wait_time > 0:
                    # Check if we've exceeded max wait time
                    elapsed = time_module.time() - start_time
                    if elapsed + wait_time > max_wait_time:
                        raise TimeoutError(f"Global rate limiter RPS wait would exceed max wait time of {max_wait_time}s")
                    time_module.sleep(wait_time)
                    current_time = time_module.time()
                    second_key = f"{int(current_time)}"
                    current_second_requests = self._rps_bucket[second_key]
                    current_second_requests[:] = [
                        ts for ts in current_second_requests if current_time - ts < 1.0
                    ]

            # Check RPM limit
            current_window_requests = self._rpm_bucket[window_key]
            current_window_requests[:] = [
                ts for ts in current_window_requests if current_time - ts < 60.0
            ]

            if len(current_window_requests) >= self.rpm_limit:
                oldest_request = min(current_window_requests)
                wait_time = 60.0 - (current_time - oldest_request) + 0.1
                if wait_time > 0:
                    # Check if we've exceeded max wait time
                    elapsed = time_module.time() - start_time
                    if elapsed + wait_time > max_wait_time:
                        raise TimeoutError(f"Global rate limiter RPM wait would exceed max wait time of {max_wait_time}s")
                    time_module.sleep(wait_time)
                    current_time = time_module.time()
                    window_key = f"{int(current_time // 60)}"
                    second_key = f"{int(current_time)}"
                    current_window_requests = self._rpm_bucket[window_key]
                    current_window_requests[:] = [
                        ts for ts in current_window_requests if current_time - ts < 60.0
                    ]

            # Check TPM limit
            if tokens > 0:
                if window_key not in self._tpm_window_start:
                    self._tpm_window_start[window_key] = current_time

                current_tpm = self._tpm_bucket[window_key]
                if current_tpm + tokens > self.tpm_limit:
                    window_start = self._tpm_window_start[window_key]
                    wait_time = 60.0 - (current_time - window_start) + 0.1
                    if wait_time > 0:
                        # Check if we've exceeded max wait time
                        elapsed = time_module.time() - start_time
                        if elapsed + wait_time > max_wait_time:
                            raise TimeoutError(f"Global rate limiter TPM wait would exceed max wait time of {max_wait_time}s")
                        time_module.sleep(wait_time)
                        current_time = time_module.time()
                        window_key = f"{int(current_time // 60)}"
                        second_key = f"{int(current_time)}"
                        self._tpm_bucket[window_key] = 0
                        self._tpm_window_start[window_key] = current_time

                self._tpm_bucket[window_key] += tokens

            # Record this request timestamp
            self._rpm_bucket[window_key].append(current_time)
            self._rps_bucket[second_key].append(current_time)


RateLimiter = RateController
GlobalRateLimiter = GlobalRateController

# Global rate limiter singleton (shared across all models)
_global_rate_limiter: GlobalRateController | None = None
_global_rate_limiter_lock = threading.Lock()


def get_global_rate_limiter() -> GlobalRateController:
    """
    Get or create the global rate limiter (singleton pattern).

    Returns:
        GlobalRateController instance
    """
    global _global_rate_limiter
    with _global_rate_limiter_lock:
        if _global_rate_limiter is None:
            _global_rate_limiter = GlobalRateController()
        return _global_rate_limiter


# Per-model rate limiters (thread-safe singleton pattern)
_rate_limiters: dict[str, RateController] = {}
_rate_limiter_lock = threading.Lock()


def get_rate_limiter(model: str, use_global: bool = True) -> RateController:
    """
    Get or create a rate limiter for a model (singleton pattern).

    Args:
        model: Model name
        use_global: Whether to use global rate limiter for cross-model coordination (default: True)

    Returns:
        RateController instance for this model
    """
    with _rate_limiter_lock:
        if model not in _rate_limiters:
            global_controller = get_global_rate_limiter() if use_global else None
            _rate_limiters[model] = RateController(model, global_limiter=global_controller)
        return _rate_limiters[model]
