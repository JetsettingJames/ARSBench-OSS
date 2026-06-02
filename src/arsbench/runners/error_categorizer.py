"""Error categorization for distinguishing infrastructure vs task failures."""

from typing import Any


class ErrorType:
    """Error type classification."""

    INFRASTRUCTURE = "infrastructure"  # 429, 503, 5xx, timeouts
    TASK = "task"  # Validation failures, wrong tool usage
    QUOTA_EXCEEDED = "quota_exceeded"  # Billing/quota errors - STOP IMMEDIATELY
    UNKNOWN = "unknown"  # Log for investigation


class QuotaExceededError(Exception):
    """Raised when OpenAI quota is exceeded - benchmark should stop immediately."""
    pass


def categorize_error(error: Exception | Any) -> tuple[str, str | None]:
    """
    Categorize an error as infrastructure, task, or unknown.

    Args:
        error: Exception or error object to classify

    Returns:
        Tuple of (ErrorType, error_code) where error_code is HTTP status code or error type string
    """
    error_str = str(error).lower()
    error_type_str = type(error).__name__

    # FIRST: Check for QUOTA EXCEEDED - must stop benchmark immediately
    # This check must happen BEFORE any other classification
    if "insufficient_quota" in error_str or "exceeded your current quota" in error_str:
        return ErrorType.QUOTA_EXCEEDED, "quota_exceeded"

    # Check for HTTP status codes in error messages or attributes
    status_code: int | None = None
    if hasattr(error, "status_code"):
        status_code = getattr(error, "status_code")
    elif hasattr(error, "response"):
        response = getattr(error, "response")
        if hasattr(response, "status_code"):
            status_code = getattr(response, "status_code")
    elif hasattr(error, "code"):
        code = getattr(error, "code")
        if isinstance(code, int):
            status_code = code

    # Check error message for status codes
    if status_code is None:
        for code in [429, 503, 500, 502, 504]:
            if str(code) in error_str or f"status {code}" in error_str:
                status_code = code
                break

    # Classify based on status code
    if status_code is not None:
        if status_code == 429:
            return ErrorType.INFRASTRUCTURE, "429"
        elif status_code == 503:
            return ErrorType.INFRASTRUCTURE, "503"
        elif 500 <= status_code < 600:
            return ErrorType.INFRASTRUCTURE, str(status_code)
        elif 400 <= status_code < 500:
            # 4xx errors are usually client errors (task failures), except 429
            return ErrorType.TASK, str(status_code)

    # Check for timeout errors
    if "timeout" in error_str or "timed out" in error_str or "TimeoutError" in error_type_str:
        return ErrorType.INFRASTRUCTURE, "timeout"

    # Check for rate limit errors (even without status code) - these are retryable
    if "rate limit" in error_str or "rate_limit" in error_str or "429" in error_str:
        return ErrorType.INFRASTRUCTURE, "rate_limit"

    # Check for connection errors
    if "connection" in error_str or "ConnectionError" in error_type_str:
        return ErrorType.INFRASTRUCTURE, "connection_error"

    # Check for server errors
    if "server error" in error_str or "503" in error_str or "502" in error_str or "504" in error_str:
        return ErrorType.INFRASTRUCTURE, "server_error"

    # Validation errors are task failures
    if "validation" in error_str or "ValidationError" in error_type_str:
        return ErrorType.TASK, "validation_error"

    # Unknown - log for investigation
    return ErrorType.UNKNOWN, error_type_str


# Alias for compatibility
classify_error = categorize_error


def is_retryable(error: Exception | Any) -> bool:
    """
    Determine if an error is retryable (infrastructure errors).

    Args:
        error: Exception or error object

    Returns:
        True if error is retryable (infrastructure), False otherwise
    """
    error_type, _ = classify_error(error)
    # QUOTA_EXCEEDED is NOT retryable - should stop the benchmark
    return error_type == ErrorType.INFRASTRUCTURE


def is_quota_exceeded(error: Exception | Any) -> bool:
    """
    Check if error is a quota exceeded error (billing issue).
    
    These errors should STOP the benchmark immediately to avoid wasting resources.
    
    Args:
        error: Exception or error object
        
    Returns:
        True if error is quota exceeded
    """
    error_type, _ = classify_error(error)
    return error_type == ErrorType.QUOTA_EXCEEDED


def get_retry_after(error: Exception | Any) -> float | None:
    """
    Extract Retry-After value from error if present.

    Args:
        error: Exception or error object

    Returns:
        Retry-After delay in seconds, or None if not present
    """
    # Check for Retry-After header in response
    if hasattr(error, "response"):
        response = getattr(error, "response")
        if hasattr(response, "headers"):
            headers = getattr(response, "headers")
            if isinstance(headers, dict):
                retry_after = headers.get("Retry-After") or headers.get("retry-after")
                if retry_after:
                    try:
                        return float(retry_after)
                    except (ValueError, TypeError):
                        pass

    # Check for retry_after attribute
    if hasattr(error, "retry_after"):
        retry_after = getattr(error, "retry_after")
        if isinstance(retry_after, (int, float)):
            return float(retry_after)

    return None

