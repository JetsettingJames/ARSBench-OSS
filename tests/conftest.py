"""Shared pytest fixtures for ARSBench tests."""

import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from arsbench.tracing.events import Event, EventType


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_event():
    """Create a sample event for testing."""
    return Event(
        trace_id="test_trace_001",
        event_id="evt_001",
        parent_event_id=None,
        timestamp=datetime.now(timezone.utc),
        event_type=EventType.SYSTEM,
        step_index=0,
        agent_name="test_agent",
        model_name=None,
        tool_name=None,
        request=None,
        response=None,
        error_type=None,
        error_message=None,
        scenario_id="scenario_1",
        fault_injected=False,
        metadata={"action": "start"},
    )


@pytest.fixture
def sample_events():
    """Create a list of sample events for testing."""
    base_time = datetime(2024, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
    return [
        Event(
            trace_id="trace_001",
            event_id="evt_001",
            parent_event_id=None,
            timestamp=base_time,
            event_type=EventType.SYSTEM,
            step_index=0,
            agent_name="test_agent",
            model_name=None,
            tool_name=None,
            request=None,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id="scenario_1",
            fault_injected=False,
            metadata={"action": "start"},
        ),
        Event(
            trace_id="trace_001",
            event_id="evt_002",
            parent_event_id="evt_001",
            timestamp=base_time.replace(second=1),
            event_type=EventType.LLM_CALL,
            step_index=1,
            agent_name="test_agent",
            model_name="gpt-4",
            tool_name=None,
            request={"messages": [{"role": "user", "content": "Test"}]},
            response={"choices": [{"message": {"content": "Response"}}]},
            error_type=None,
            error_message=None,
            scenario_id="scenario_1",
            fault_injected=False,
            metadata=None,
        ),
        Event(
            trace_id="trace_001",
            event_id="evt_003",
            parent_event_id="evt_002",
            timestamp=base_time.replace(second=2),
            event_type=EventType.TOOL_CALL,
            step_index=2,
            agent_name="test_agent",
            model_name=None,
            tool_name="test_tool",
            request={"arg": "value"},
            response=None,
            error_type=None,
            error_message=None,
            scenario_id="scenario_1",
            fault_injected=False,
            metadata=None,
        ),
    ]


@pytest.fixture
def example_logs_path():
    """Path to the example_logs.jsonl file."""
    return Path(__file__).parent.parent / "example_logs.jsonl"


@pytest.fixture
def fixtures_path():
    """Path to the fixtures directory."""
    return Path(__file__).parent / "fixtures"

