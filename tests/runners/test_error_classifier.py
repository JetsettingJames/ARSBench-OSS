"""Tests for error classification logic."""

from unittest.mock import MagicMock


from arsbench.runners.error_classifier import (
    ErrorType,
    classify_error,
    get_retry_after,
    is_retryable,
)


class MockResponse:
    """Mock response object for testing."""

    def __init__(self, status_code: int, headers: dict | None = None):
        self.status_code = status_code
        self.headers = headers or {}


class MockError:
    """Mock error object for testing."""

    def __init__(self, status_code: int | None = None, message: str = "", code: int | None = None):
        self.status_code = status_code
        self.message = message
        self.code = code

    def __str__(self):
        return self.message


# Test classify_error function


def test_classify_error_429_status_code():
    """Test that 429 status code is classified as infrastructure."""
    error = MockError(status_code=429)
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "429"


def test_classify_error_503_status_code():
    """Test that 503 status code is classified as infrastructure."""
    error = MockError(status_code=503)
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "503"


def test_classify_error_5xx_status_codes():
    """Test that 5xx status codes are classified as infrastructure."""
    for status_code in [500, 502, 504, 599]:
        error = MockError(status_code=status_code)
        error_type, error_code = classify_error(error)
        assert error_type == ErrorType.INFRASTRUCTURE
        assert error_code == str(status_code)


def test_classify_error_4xx_status_codes_task_error():
    """Test that 4xx status codes (except 429) are classified as task errors."""
    for status_code in [400, 401, 403, 404, 422]:
        error = MockError(status_code=status_code)
        error_type, error_code = classify_error(error)
        assert error_type == ErrorType.TASK
        assert error_code == str(status_code)


def test_classify_error_status_code_from_response():
    """Test that status code can be extracted from error.response.status_code."""
    # Create a proper mock error with response.status_code
    class ErrorWithResponse(Exception):
        def __init__(self):
            super().__init__("Service unavailable")
            self.response = MockResponse(status_code=503)

    error = ErrorWithResponse()
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "503"


def test_classify_error_status_code_from_code_attribute():
    """Test that status code can be extracted from error.code attribute."""
    # Create error class with code attribute
    class ErrorWithCode(Exception):
        def __init__(self):
            super().__init__("Rate limit")
            self.code = 429

    error = ErrorWithCode()
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "429"


def test_classify_error_status_code_from_message():
    """Test that status code can be extracted from error message string."""
    error = Exception("HTTP 503 Service Unavailable")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "503"


def test_classify_error_status_code_from_message_with_status_prefix():
    """Test that status code can be extracted from 'status 429' pattern."""
    error = Exception("status 429 too many requests")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "429"


def test_classify_error_timeout_from_string():
    """Test that timeout errors are classified as infrastructure."""
    error = Exception("Request timed out")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "timeout"


def test_classify_error_timeout_from_timed_out():
    """Test that 'timed out' errors are classified as infrastructure."""
    error = Exception("Connection timed out")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "timeout"


def test_classify_error_timeout_error_type():
    """Test that TimeoutError exception type is classified as infrastructure."""
    error = TimeoutError("Operation timed out")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "timeout"


def test_classify_error_rate_limit_from_string():
    """Test that rate limit errors are classified as infrastructure."""
    error = Exception("Rate limit exceeded")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "rate_limit"


def test_classify_error_rate_limit_from_underscore():
    """Test that rate_limit errors are classified as infrastructure."""
    error = Exception("rate_limit exceeded")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "rate_limit"


def test_classify_error_rate_limit_from_429_string():
    """Test that errors containing '429' in message are classified correctly."""
    # When "429" appears in message, status code detection catches it first
    error = Exception("HTTP 429 error")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    # Status code detection happens first, returns "429" as error_code
    assert error_code == "429"


def test_classify_error_connection_error():
    """Test that connection errors are classified as infrastructure."""
    error = Exception("Connection failed")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "connection_error"


def test_classify_error_connection_error_type():
    """Test that ConnectionError exception type is classified as infrastructure."""
    error = ConnectionError("Connection refused")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "connection_error"


def test_classify_error_server_error_from_string():
    """Test that server error strings are classified as infrastructure."""
    error = Exception("Server error occurred")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.INFRASTRUCTURE
    assert error_code == "server_error"


def test_classify_error_server_error_from_status_code_string():
    """Test that errors containing 502/503/504 in message are classified correctly."""
    # Status code detection happens first, so these get the status code as error_code
    # But for 503, it's specifically handled and returns "503", not "server_error"
    test_cases = [
        (502, "502"),  # 5xx but not 503, so returns status code string
        (503, "503"),  # 503 is specifically handled
        (504, "504"),  # 5xx but not 503, so returns status code string
    ]
    for code, expected_code in test_cases:
        error = Exception(f"HTTP {code} Bad Gateway")
        error_type, error_code = classify_error(error)
        assert error_type == ErrorType.INFRASTRUCTURE
        assert error_code == expected_code


def test_classify_error_validation_error():
    """Test that validation errors are classified as task errors."""
    error = Exception("Validation failed")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.TASK
    assert error_code == "validation_error"


def test_classify_error_validation_error_type():
    """Test that ValidationError exception type is classified as task error."""
    from pydantic import ValidationError

    try:
        raise ValidationError.from_exception_data("TestModel", [])
    except ValidationError as e:
        error_type, error_code = classify_error(e)
        assert error_type == ErrorType.TASK
        assert error_code == "validation_error"


def test_classify_error_unknown_error():
    """Test that unknown errors are classified as unknown."""
    error = ValueError("Some unknown error")
    error_type, error_code = classify_error(error)
    assert error_type == ErrorType.UNKNOWN
    assert error_code == "ValueError"


def test_classify_error_string_error():
    """Test that string errors are handled gracefully."""
    error = "Just a string error"
    error_type, error_code = classify_error(error)
    # Should not raise, but classify as unknown
    assert error_type == ErrorType.UNKNOWN or error_type in [ErrorType.INFRASTRUCTURE, ErrorType.TASK]


def test_classify_error_missing_attributes():
    """Test that errors without status_code or response attributes are handled."""
    error = Exception("Generic error")
    error_type, error_code = classify_error(error)
    # Should not raise AttributeError
    assert error_type in [ErrorType.INFRASTRUCTURE, ErrorType.TASK, ErrorType.UNKNOWN]
    assert error_code is not None


def test_classify_error_returns_string_not_enum():
    """Test that classify_error returns string constants, not enum objects."""
    error = MockError(status_code=429)
    error_type, _ = classify_error(error)
    # Verify it's a string (ErrorType constants are strings)
    assert isinstance(error_type, str)
    assert error_type == ErrorType.INFRASTRUCTURE
    # Verify we can compare directly (no .value needed)
    assert error_type == "infrastructure"


# Test is_retryable function


def test_is_retryable_infrastructure_error():
    """Test that infrastructure errors are retryable."""
    error = MockError(status_code=429)
    assert is_retryable(error) is True


def test_is_retryable_task_error():
    """Test that task errors are not retryable."""
    error = MockError(status_code=400)
    assert is_retryable(error) is False


def test_is_retryable_timeout_error():
    """Test that timeout errors are retryable."""
    error = TimeoutError("Timed out")
    assert is_retryable(error) is True  # Timeout errors are infrastructure errors, so retryable


def test_is_retryable_validation_error():
    """Test that validation errors are not retryable."""
    error = Exception("Validation failed")
    assert is_retryable(error) is False


def test_is_retryable_unknown_error():
    """Test that unknown errors are not retryable."""
    error = ValueError("Unknown error")
    assert is_retryable(error) is False


# Test get_retry_after function


def test_get_retry_after_from_headers_retry_after():
    """Test that Retry-After header is extracted correctly."""
    response = MockResponse(status_code=429, headers={"Retry-After": "30"})
    error = MagicMock()
    error.response = response
    retry_after = get_retry_after(error)
    assert retry_after == 30.0


def test_get_retry_after_from_headers_lowercase():
    """Test that retry-after header (lowercase) is extracted correctly."""
    response = MockResponse(status_code=429, headers={"retry-after": "45"})
    error = MagicMock()
    error.response = response
    retry_after = get_retry_after(error)
    assert retry_after == 45.0


def test_get_retry_after_from_headers_integer():
    """Test that Retry-After header with integer value is handled."""
    response = MockResponse(status_code=429, headers={"Retry-After": 60})
    error = MagicMock()
    error.response = response
    retry_after = get_retry_after(error)
    assert retry_after == 60.0


def test_get_retry_after_from_error_attribute():
    """Test that retry_after attribute on error is extracted."""
    error = MagicMock()
    error.retry_after = 30
    retry_after = get_retry_after(error)
    assert retry_after == 30.0


def test_get_retry_after_from_error_attribute_float():
    """Test that retry_after attribute with float value is handled."""
    error = MagicMock()
    error.retry_after = 45.5
    retry_after = get_retry_after(error)
    assert retry_after == 45.5


def test_get_retry_after_invalid_header_value():
    """Test that invalid Retry-After header values are ignored."""
    response = MockResponse(status_code=429, headers={"Retry-After": "invalid"})
    error = MagicMock()
    error.response = response
    retry_after = get_retry_after(error)
    assert retry_after is None


def test_get_retry_after_no_retry_after():
    """Test that None is returned when Retry-After is not present."""
    error = Exception("Some error")
    retry_after = get_retry_after(error)
    assert retry_after is None


def test_get_retry_after_no_response():
    """Test that None is returned when error has no response attribute."""
    error = Exception("Error without response")
    retry_after = get_retry_after(error)
    assert retry_after is None


def test_get_retry_after_malformed_headers():
    """Test that errors with malformed headers are handled gracefully."""
    response = MagicMock()
    response.headers = "not a dict"
    error = MagicMock()
    error.response = response
    retry_after = get_retry_after(error)
    assert retry_after is None


def test_get_retry_after_nested_response_structure():
    """Test that nested response.headers structures are handled correctly."""
    response = MagicMock()
    response.headers = {"Retry-After": "120"}
    error = MagicMock()
    error.response = response
    retry_after = get_retry_after(error)
    assert retry_after == 120.0

