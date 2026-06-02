"""Tests for simplified 5 event types (Phase 3.2 TDD) - NO BACKWARD COMPATIBILITY."""

from datetime import datetime

from arsbench.tracing.events import EventType, Event


def test_only_five_event_types():
    """Only CALL, RESULT, STATE, META, PASSFAIL exist."""
    # EventType enum should have exactly 5 values
    event_types = list(EventType)
    assert len(event_types) == 5, f"Expected 5 event types, got {len(event_types)}"
    
    # Check exact types
    assert EventType.CALL in event_types
    assert EventType.RESULT in event_types
    assert EventType.STATE in event_types
    assert EventType.META in event_types
    assert EventType.PASSFAIL in event_types


def test_call_event_compact():
    """CALL event contains tool name and args hash."""
    event = Event(
        trace_id="test-trace",
        event_id="evt-1",
        timestamp=datetime.now(),
        event_type=EventType.CALL,
        tool_name="book_restaurant",
        args_hash="abc123",  # Hash of args instead of full args
        metadata={}
    )
    
    assert event.tool_name == "book_restaurant"
    assert event.args_hash == "abc123"


def test_result_event_fault_metadata():
    """RESULT event includes fault metadata if fault injected."""
    event = Event(
        trace_id="test-trace",
        event_id="evt-2",
        timestamp=datetime.now(),
        event_type=EventType.RESULT,
        success=False,
        error="TimeoutError",
        fault_injected=True,
        fault_type="timeout",
        metadata={}
    )
    
    assert event.fault_injected is True
    assert event.fault_type == "timeout"


def test_state_event_snapshot():
    """STATE event contains final world state snapshot."""
    event = Event(
        trace_id="test-trace",
        event_id="evt-3",
        timestamp=datetime.now(),
        event_type=EventType.STATE,
        state_snapshot={"bookings": [], "emails": []},
        metadata={}
    )
    
    assert "bookings" in event.state_snapshot
    assert "emails" in event.state_snapshot


def test_meta_event_run_info():
    """META event contains scenario id, seed, intensity, budgets."""
    event = Event(
        trace_id="test-trace",
        event_id="evt-0",
        timestamp=datetime.now(),
        event_type=EventType.META,
        scenario_id="s001",
        seed=42,
        fault_intensity=0.15,
        budgets={"max_tool_calls": 25, "max_seconds": 90},
        model_name="gpt-4",
        metadata={}
    )
    
    assert event.scenario_id == "s001"
    assert event.seed == 42
    assert event.fault_intensity == 0.15
    assert event.model_name == "gpt-4"


def test_passfail_event_oracle_output():
    """PASSFAIL event contains oracle output and mismatch details."""
    event = Event(
        trace_id="test-trace",
        event_id="evt-final",
        timestamp=datetime.now(),
        event_type=EventType.PASSFAIL,
        passed=True,
        mismatch_details=[],
        metadata={}
    )
    
    assert event.passed is True
    assert event.mismatch_details == []


def test_no_old_event_types():
    """Old event types (RUN_START, etc.) do not exist."""
    removed_types = [
        "RUN_START", "RUN_END", "AGENT_MESSAGE", "LLM_CALL", 
        "TOOL_ERROR", "FAULT_INJECTED", "RETRY", 
        "RECOVERY_EPISODE_START", "RECOVERY_EPISODE_END", 
        "SYSTEM", "FINAL_OUTPUT", "TOOL_CALL"
    ]
    
    existing_types = [t.value for t in EventType]
    
    for removed in removed_types:
        assert removed not in existing_types, f"{removed} should not exist"
