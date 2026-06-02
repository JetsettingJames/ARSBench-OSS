"""Tests for OpenAI Agents SDK runner."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from arsbench.config.schemas import Budgets, Scenario, SuccessCriteria, WorldState


@pytest.fixture
def sample_scenario():
    """Create a sample scenario for testing."""
    return Scenario(
        scenario_id="s001",
        name="Test Scenario",
        user_prompt="Book a table for 2 at Casa Pepe tomorrow at 19:00.",
        world_state=WorldState(
            restaurants=[{"name": "Casa Pepe", "slots": ["2025-12-14T19:00:00Z"]}],
            contacts=[],
            inbox=[],
        ),
        success=SuccessCriteria(
            must_have=[{"type": "booking_made", "restaurant": "Casa Pepe", "party_size": 2}]
        ),
        seed=1001,
        budgets=Budgets(max_tool_calls=5, max_tokens=2000, max_seconds=30),
    )


@pytest.fixture
def temp_output_dir(temp_dir):
    """Create a temporary output directory."""
    output_dir = temp_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_init():
    """Test OpenAI runner initialization."""
    from arsbench.runners.openai_runner import OpenAIRunner

    runner = OpenAIRunner(model="gpt-5.2")
    assert runner.model == "gpt-5.2"


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_init_with_api_key():
    """Test OpenAI runner initialization with explicit API key."""
    from arsbench.runners.openai_runner import OpenAIRunner

    runner = OpenAIRunner(model="gpt-5.2-pro", api_key="custom-key")
    assert runner.model == "gpt-5.2-pro"


def test_openai_runner_init_missing_api_key():
    """Test that runner raises error when API key is missing."""
    with patch.dict("os.environ", {}, clear=True):
        from arsbench.runners.openai_runner import OpenAIRunner

        with pytest.raises(ValueError, match="OpenAI API key required"):
            OpenAIRunner(model="gpt-5.2")


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_create_summary(temp_dir):
    """Test summary creation from trace."""
    from arsbench.runners.openai_runner import OpenAIRunner

    runner = OpenAIRunner(model="gpt-5.2")

    # Create a minimal trace
    from arsbench.tracing.events import Event, EventType
    from arsbench.tracing.parser import Trace
    from datetime import datetime, timezone

    base_time = datetime.now(timezone.utc)
    events = [
        Event(
            trace_id="test_trace",
            event_id="evt_001",
            timestamp=base_time,
            event_type=EventType.META,
            scenario_id="test_scenario",
            seed=42,
            fault_intensity=0.0,
        ),
        Event(
            trace_id="test_trace",
            event_id="evt_002",
            timestamp=base_time.replace(second=1),
            event_type=EventType.CALL,
            tool_name="book_restaurant",
            args_hash="abc123",
        ),
        Event(
            trace_id="test_trace",
            event_id="evt_003",
            timestamp=base_time.replace(second=2),
            event_type=EventType.RESULT,
            success=True,
            payload_hash="def456",
        ),
        Event(
            trace_id="test_trace",
            event_id="evt_004",
            timestamp=base_time.replace(second=3),
            event_type=EventType.PASSFAIL,
            passed=True,
        ),
    ]

    trace = Trace(trace_id="test_trace", events=events)
    summary = runner._create_summary(trace, success=True)

    assert summary["trace_id"] == "test_trace"
    assert summary["success"] is True
    assert summary["num_tool_calls"] == 1
    assert summary["num_tool_results"] == 1
    assert summary["num_tool_errors"] == 0
    assert summary["num_steps"] == 4
    assert summary["total_duration_ms"] is not None


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_load_trace(temp_dir):
    """Test loading trace from JSONL file."""
    from arsbench.runners.openai_runner import OpenAIRunner
    from arsbench.tracing.events import Event, EventType
    from datetime import datetime, timezone

    runner = OpenAIRunner(model="gpt-5.2")

    # Create a trace file with simplified events
    trace_path = temp_dir / "test_trace.jsonl"
    
    events = [
        Event(
            trace_id="test_trace",
            event_id="evt_001",
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.META,
            scenario_id="test",
            seed=42,
            fault_intensity=0.0,
        ),
        Event(
            trace_id="test_trace",
            event_id="evt_002",
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.PASSFAIL,
            passed=True,
        ),
    ]
    
    with open(trace_path, "w") as f:
        for event in events:
            f.write(event.model_dump_json() + "\n")

    trace = runner._load_trace(trace_path)

    assert trace.trace_id == "test_trace"
    assert len(trace.events) == 2


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_load_trace_empty_file(temp_dir):
    """Test that loading empty trace file raises error."""
    from arsbench.runners.openai_runner import OpenAIRunner

    runner = OpenAIRunner(model="gpt-5.2")

    trace_path = temp_dir / "empty_trace.jsonl"
    trace_path.touch()

    with pytest.raises(ValueError, match="No events found"):
        runner._load_trace(trace_path)


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_creates_tools():
    """Test that runner creates tools from World layer."""
    from arsbench.runners.openai_runner import OpenAIRunner
    from arsbench.world import World
    from arsbench.world.failure_simulator import FailureConfig
    from arsbench.tracing.logger import ARSBenchLogger
    import tempfile

    runner = OpenAIRunner(model="gpt-5.2")

    # Set up World layer
    fault_config = FailureConfig(intensity=0.0, seed=42, fault_types=[])
    runner.world = World(fault_config)

    with tempfile.TemporaryDirectory() as tmpdir:
        trace_path = Path(tmpdir) / "trace.jsonl"
        logger = ARSBenchLogger("test", "test", trace_path)

        tools = runner._create_tools(logger)

        assert len(tools) == 5  # 3 action tools + 2 verification tools
        # Check tool names (function_tool creates FunctionTool objects)
        tool_names = [t.name for t in tools]
        assert "book_restaurant" in tool_names
        assert "send_email" in tool_names
        assert "lookup_contact" in tool_names
        assert "get_booking" in tool_names
        assert "list_bookings" in tool_names

        logger.close()


# Test error handling fixes


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_error_classification_retry_callback():
    """Test that error classification in retry callback doesn't use .value attribute."""
    from arsbench.runners.openai_runner import OpenAIRunner

    OpenAIRunner(model="gpt-5.2")

    # Mock logger
    logger = MagicMock()

    # Create a retry callback (simulating the one in openai_runner)
    from arsbench.runners.error_classifier import classify_error

    def retry_callback(error: Exception, attempt: int, delay: float) -> None:
        """Log retry attempts."""
        error_type, error_code = classify_error(error)
        # Should be able to use error_type directly (it's a string, not an enum)
        logger.log_system(
            action="retry",
            metadata={
                "attempt": attempt + 1,
                "error_type": error_type,  # No .value needed
                "error_code": error_code,
            },
        )

    # Test with infrastructure error (429)
    class Mock429Error(Exception):
        def __init__(self):
            self.status_code = 429
            super().__init__("Rate limit exceeded")

    error = Mock429Error()
    retry_callback(error, 0, 1.0)

    # Verify logger was called with string error_type (not enum)
    logger.log_system.assert_called_once()
    call_args = logger.log_system.call_args
    metadata = call_args[1]["metadata"]
    assert metadata["error_type"] == "infrastructure"  # String, not ErrorType.INFRASTRUCTURE
    assert isinstance(metadata["error_type"], str)


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_error_classification_timeout_handler():
    """Test that error classification in timeout handler uses string comparison."""
    from arsbench.runners.openai_runner import OpenAIRunner
    from arsbench.runners.error_classifier import classify_error

    OpenAIRunner(model="gpt-5.2")

    # Test timeout error classification
    error = TimeoutError("Request timed out")
    error_type, error_code = classify_error(error)

    # Should be able to compare directly as strings
    assert error_type == "infrastructure"  # String comparison, no .value
    assert isinstance(error_type, str)


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_error_classification_exception_handler():
    """Test that error classification in exception handler uses string comparison."""
    from arsbench.runners.error_classifier import classify_error

    # Test infrastructure error
    class Mock503Error(Exception):
        def __init__(self):
            self.status_code = 503
            super().__init__("Service unavailable")

    error = Mock503Error()
    error_type, _ = classify_error(error)

    # Should be able to compare as string (no .value)
    is_infrastructure = error_type == "infrastructure"
    assert is_infrastructure is True
    assert isinstance(error_type, str)


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_client_config_loading():
    """Test that client config is loaded."""
    from arsbench.runners.openai_runner import OpenAIRunner

    runner = OpenAIRunner(model="gpt-5.2")

    # Client config should be loaded
    assert runner.client_config is not None
    assert "timeout" in runner.client_config
    assert "max_retries" in runner.client_config


@patch.dict("os.environ", {"OPENAI_API_KEY": "test-key-12345"})
def test_openai_runner_retry_policy_initialization():
    """Test that retry policy is initialized."""
    from arsbench.runners.openai_runner import OpenAIRunner

    runner = OpenAIRunner(model="gpt-5.2")

    # Retry policy should be initialized
    assert runner.retry_policy is not None
    assert hasattr(runner.retry_policy, "max_retries")
    assert hasattr(runner.retry_policy, "base_delay")
