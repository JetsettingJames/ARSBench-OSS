"""Retry strategy with exponential backoff for handling transient errors."""

import random
import time
from typing import Any, Callable, TypeVar

from arsbench.config.runner_config import get_retry_config
from arsbench.runners.error_categorizer import get_retry_after, is_retryable

T = TypeVar("T")


class RetryStrategy:
    """Retry strategy with exponential backoff and jitter."""

    def __init__(self, config: dict[str, Any] | None = None):
        """
        Initialize retry policy.

        Args:
            config: Optional retry configuration (defaults to get_retry_config())
        """
        if config is None:
            config = get_retry_config()
        self.max_retries = config["max_retries"]
        self.base_delay = config["base_delay_seconds"]
        self.max_delay = config["max_delay_seconds"]
        self.exponential_base = config.get("exponential_base", 2.0)
        self.jitter = config.get("jitter", True)

    def should_retry(self, attempt: int, error: Exception | Any) -> bool:
        """
        Determine if we should retry after an error.

        Args:
            attempt: Current attempt number (0-indexed)
            error: The error that occurred

        Returns:
            True if we should retry, False otherwise
        """
        if attempt >= self.max_retries:
            return False

        # Only retry infrastructure errors
        return is_retryable(error)

    def get_backoff_delay(self, attempt: int, error: Exception | Any) -> float:
        """
        Calculate backoff delay for a retry attempt.

        Args:
            attempt: Current attempt number (0-indexed)
            error: The error that occurred

        Returns:
            Delay in seconds before next retry
        """
        # Check for Retry-After header first (for 429 errors)
        retry_after = get_retry_after(error)
        if retry_after is not None:
            # Cap at max_delay
            return min(retry_after, self.max_delay)

        # Exponential backoff: base_delay * (exponential_base ^ attempt)
        delay = self.base_delay * (self.exponential_base ** attempt)

        # Cap at max_delay
        delay = min(delay, self.max_delay)

        # Add jitter if enabled (randomize between 0.5x and 1.5x of delay)
        if self.jitter:
            jitter_factor = 0.5 + random.random()  # 0.5 to 1.5
            delay = delay * jitter_factor

        return delay

    def execute_with_retry(
        self,
        func: Callable[[], T],
        error_callback: Callable[[Exception, int, float], None] | None = None,
    ) -> T:
        """
        Execute a function with retry logic.

        Args:
            func: Function to execute (no arguments)
            error_callback: Optional callback called on each retry with (error, attempt, delay)

        Returns:
            Result of func()

        Raises:
            Last exception if all retries exhausted
        """
        last_error: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                return func()
            except Exception as e:
                last_error = e

                # Check if we should retry
                if not self.should_retry(attempt, e):
                    # Don't retry - re-raise immediately
                    raise

                # Calculate backoff delay
                delay = self.get_backoff_delay(attempt, e)

                # Call error callback if provided
                if error_callback:
                    try:
                        error_callback(e, attempt, delay)
                    except Exception:
                        pass  # Don't let callback errors break retry logic

                # Wait before retrying
                if delay > 0:
                    time.sleep(delay)

        # All retries exhausted - raise last error
        if last_error is not None:
            raise last_error
        raise RuntimeError("Retry exhausted but no error was captured")
