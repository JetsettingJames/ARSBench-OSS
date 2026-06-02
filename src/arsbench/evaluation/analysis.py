"""Detailed analysis and breakdown of scenario traces."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from arsbench.config.schemas import Scenario
from arsbench.evaluation.episode_detection import RecoveryEpisode, detect_recovery_episodes
from arsbench.evaluation.scoring import compute_ars_score
from arsbench.evaluation.validators import ResultValidator
from arsbench.tracing.events import Event, EventType, Trace


class EpisodeBreakdown(BaseModel):
    """Detailed breakdown of a recovery episode."""

    start_event_id: str
    end_event_id: str | None
    start_time: datetime
    end_time: datetime | None
    duration_seconds: float | None
    fault_type: str | None
    tool_name: str | None
    recovered: bool
    recovery_strategy: str | None  # e.g., "retry", "backoff", "repair"
    error_message: str | None


class ToolCallBreakdown(BaseModel):
    """Breakdown of a tool call sequence."""

    step_index: int | None
    timestamp: datetime
    tool_name: str
    request: dict[str, Any] | None
    response: dict[str, Any] | str | None
    success: bool
    error_type: str | None
    error_message: str | None
    fault_injected: bool


class ErrorSummary(BaseModel):
    """Summary of errors encountered."""

    error_type: str
    count: int
    first_occurrence: datetime
    affected_tools: list[str]
    examples: list[dict[str, Any]]  # Sample error messages/details


class EventSummary(BaseModel):
    """Summary of a key event in the timeline."""

    timestamp: datetime
    event_type: str
    description: str
    tool_name: str | None = None
    step_index: int | None = None


class ScenarioBreakdown(BaseModel):
    """Comprehensive breakdown of a scenario execution."""

    scenario_id: str
    scenario_name: str
    success: bool
    failure_reason: str | None = None
    ars_score: float
    task_success: float
    recovery_rate: float | None  # None when no episodes exist
    time_to_recover: float | None  # None when no episodes exist
    retry_quality: float
    efficiency: float
    total_penalties: float
    penalties: dict[str, float]
    episodes: list[EpisodeBreakdown]
    tool_calls: list[ToolCallBreakdown]
    errors: list[ErrorSummary]
    timeline: list[EventSummary]
    num_tool_calls: int
    num_tool_errors: int
    num_error_episodes: int
    num_recovered_episodes: int
    total_duration_ms: float | None


def analyze_scenario_trace(trace: Trace, scenario: Scenario | None = None) -> ScenarioBreakdown:
    """
    Analyze a scenario trace and generate detailed breakdown.

    Args:
        trace: Trace to analyze
        scenario: Optional scenario for context

    Returns:
        ScenarioBreakdown with detailed analysis
    """
    # Validate success using the same validator as evaluator to align task_success gating
    validator = ResultValidator()
    validated_success, mismatch_details = validator.validate_success(
        scenario, trace, final_world_state=None, trace_id=trace.trace_id
    )

    # Compute ARS score with validated_success to gate task_success correctly
    ars_result = compute_ars_score(
        trace, scenario=scenario, validated_success=validated_success
    )

    # Detect episodes
    episodes = detect_recovery_episodes(trace)
    episode_breakdowns = [extract_episode_details(ep, trace) for ep in episodes]

    # Extract tool call sequence
    tool_calls = extract_tool_call_sequence(trace)

    # Extract error summary
    errors = extract_error_summary(trace)

    # Extract timeline
    timeline = extract_timeline(trace)

    # Determine success and failure reason (prefer validator failure codes)
    success = ars_result["task_success"] == 1.0
    failure_reason = None
    if not success:
        failure_reason = (
            mismatch_details.get("failure_reason_code")
            if isinstance(mismatch_details, dict)
            else None
        )
        if failure_reason is None:
            failure_reason = _determine_failure_reason(trace, episodes)

    scenario_name = scenario.name if scenario else trace.trace_id
    scenario_id = scenario.scenario_id if scenario else trace.trace_id

    return ScenarioBreakdown(
        scenario_id=scenario_id,
        scenario_name=scenario_name,
        success=success,
        failure_reason=failure_reason,
        ars_score=ars_result["ars"],
        task_success=ars_result["task_success"],
        recovery_rate=ars_result["recovery_rate"],
        time_to_recover=ars_result["time_to_recover"],
        retry_quality=ars_result["retry_quality"],
        efficiency=ars_result["efficiency"],
        total_penalties=ars_result["total_penalties"],
        penalties=ars_result.get("penalties", {}).get("details", {}),
        episodes=episode_breakdowns,
        tool_calls=tool_calls,
        errors=errors,
        timeline=timeline,
        num_tool_calls=len([e for e in trace.events if e.event_type == EventType.TOOL_CALL]),
        num_tool_errors=len([e for e in trace.events if e.event_type == EventType.TOOL_ERROR]),
        num_error_episodes=len(episodes),
        num_recovered_episodes=sum(1 for e in episodes if e.recovered),
        total_duration_ms=_compute_total_duration(trace),
    )


def extract_episode_details(episode: RecoveryEpisode, trace: Trace) -> EpisodeBreakdown:
    """
    Extract detailed information about a recovery episode.

    Args:
        episode: Recovery episode
        trace: Trace containing the episode

    Returns:
        EpisodeBreakdown with details
    """
    # Find start and end events
    start_event = next((e for e in trace.events if e.event_id == episode.start_event_id), None)
    (
        next((e for e in trace.events if e.event_id == episode.end_event_id), None)
        if episode.end_event_id
        else None
    )

    # Compute duration
    duration_seconds = None
    if episode.start_time and episode.end_time:
        delta = episode.end_time - episode.start_time
        duration_seconds = delta.total_seconds()

    # Extract recovery strategy from RETRY events
    recovery_strategy = None
    if episode.start_event_id and episode.end_event_id:
        retry_events = [
            e
            for e in trace.events
            if e.event_type == EventType.RETRY
            and e.timestamp >= episode.start_time
            and (episode.end_time is None or e.timestamp <= episode.end_time)
        ]
        if retry_events:
            latest_retry = retry_events[-1]
            if latest_retry.metadata and isinstance(latest_retry.metadata, dict):
                recovery_strategy = latest_retry.metadata.get("strategy")

    # Extract error message from start event
    error_message = None
    if start_event:
        error_message = start_event.error_message

    return EpisodeBreakdown(
        start_event_id=episode.start_event_id,
        end_event_id=episode.end_event_id,
        start_time=episode.start_time,
        end_time=episode.end_time,
        duration_seconds=duration_seconds,
        fault_type=episode.fault_type,
        tool_name=episode.tool_name,
        recovered=episode.recovered,
        recovery_strategy=recovery_strategy,
        error_message=error_message,
    )


def extract_tool_call_sequence(trace: Trace) -> list[ToolCallBreakdown]:
    """
    Extract tool call sequence with outcomes.

    Args:
        trace: Trace to analyze

    Returns:
        List of ToolCallBreakdown objects
    """
    sorted_events = trace.sorted_events()
    tool_calls = []

    # Group tool calls with their results/errors
    i = 0
    while i < len(sorted_events):
        event = sorted_events[i]
        if event.event_type == EventType.TOOL_CALL:
            # Look ahead for corresponding result or error
            result_event = None
            for j in range(i + 1, min(i + 5, len(sorted_events))):  # Look ahead up to 5 events
                next_event = sorted_events[j]
                if next_event.tool_name == event.tool_name:
                    if next_event.event_type in (EventType.TOOL_RESULT, EventType.TOOL_ERROR):
                        result_event = next_event
                        break

            success = result_event is not None and result_event.event_type == EventType.TOOL_RESULT
            error_type = result_event.error_type if result_event else None
            error_message = result_event.error_message if result_event else None
            response = result_event.response if result_event else None

            # Check if fault was injected
            fault_injected = False
            if result_event and result_event.fault_injected:
                fault_injected = True
            # Also check for FAULT_INJECTED events nearby
            for j in range(max(0, i - 2), min(i + 3, len(sorted_events))):
                if sorted_events[j].event_type == EventType.FAULT_INJECTED:
                    if sorted_events[j].tool_name == event.tool_name:
                        fault_injected = True
                        break

            tool_calls.append(
                ToolCallBreakdown(
                    step_index=event.step_index,
                    timestamp=event.timestamp,
                    tool_name=event.tool_name or "unknown",
                    request=event.request,
                    response=response,
                    success=success,
                    error_type=error_type,
                    error_message=error_message,
                    fault_injected=fault_injected,
                )
            )
        i += 1

    return tool_calls


def extract_error_summary(trace: Trace) -> list[ErrorSummary]:
    """
    Extract error summary with patterns and counts, including error taxonomies.

    Args:
        trace: Trace to analyze

    Returns:
        List of ErrorSummary objects with categorized error types
    """
    error_events = trace.error_events()
    if not error_events:
        return []

    # Group errors by type (including fault-based categorization)
    error_groups: dict[str, list[Event]] = {}
    for error_event in error_events:
        # Map error types to fault-based taxonomy
        error_type = _categorize_error(error_event)
        if error_type not in error_groups:
            error_groups[error_type] = []
        error_groups[error_type].append(error_event)

    summaries = []
    for error_type, events in error_groups.items():
        affected_tools = list(set(e.tool_name for e in events if e.tool_name))
        examples = [
            {
                "tool_name": e.tool_name,
                "error_message": e.error_message,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in events[:3]  # First 3 examples
        ]

        summaries.append(
            ErrorSummary(
                error_type=error_type,
                count=len(events),
                first_occurrence=min(e.timestamp for e in events),
                affected_tools=affected_tools,
                examples=examples,
            )
        )

    return summaries


def _categorize_error(error_event: Event) -> str:
    """
    Categorize an error event into a taxonomy category.

    Error taxonomy categories:
    - TRANSIENT_FAILURES: timeout, rate_limit, network errors
    - DATA_CORRUPTION: malformed_json, schema_drift
    - STATE_ISSUES: stale_data, context_loss
    - STREAM_ISSUES: stream_interrupt
    - UNKNOWN: uncategorized errors

    Args:
        error_event: Error event to categorize

    Returns:
        Error category string
    """
    error_type = error_event.error_type or "UNKNOWN"
    
    # Map error types to categories
    error_to_category = {
        "TIMEOUT": "TRANSIENT_FAILURES",
        "RATE_LIMIT": "TRANSIENT_FAILURES",
        "NETWORK_ERROR": "TRANSIENT_FAILURES",
        "MALFORMED_RESPONSE": "DATA_CORRUPTION",
        "SCHEMA_VALIDATION": "DATA_CORRUPTION",
        "STALE_DATA": "STATE_ISSUES",
        "CONTEXT_LOSS": "STATE_ISSUES",
        "STREAM_INTERRUPT": "STREAM_ISSUES",
    }
    
    # Check for fault types in metadata
    if error_event.metadata and isinstance(error_event.metadata, dict):
        fault_type = error_event.metadata.get("fault_type")
        if fault_type:
            fault_to_category = {
                "timeout": "TRANSIENT_FAILURES",
                "rate_limit": "TRANSIENT_FAILURES",
                "malformed_json": "DATA_CORRUPTION",
                "schema_drift": "DATA_CORRUPTION",
                "stale_data": "STATE_ISSUES",
                "context_loss": "STATE_ISSUES",
                "stream_interrupt": "STREAM_ISSUES",
            }
            return fault_to_category.get(fault_type, error_to_category.get(error_type, "UNKNOWN"))
    
    return error_to_category.get(error_type, "UNKNOWN")


def extract_timeline(trace: Trace) -> list[EventSummary]:
    """
    Extract key events timeline.

    Args:
        trace: Trace to analyze

    Returns:
        List of EventSummary objects in chronological order
    """
    sorted_events = trace.sorted_events()
    timeline = []

    for event in sorted_events:
        description = _describe_event(event)
        if description:  # Only include events with meaningful descriptions
            event_type_str = (
                event.event_type.value if hasattr(event.event_type, "value") else str(event.event_type)
            )
            timeline.append(
                EventSummary(
                    timestamp=event.timestamp,
                    event_type=event_type_str,
                    description=description,
                    tool_name=event.tool_name,
                    step_index=event.step_index,
                )
            )

    return timeline


def _describe_event(event: Event) -> str | None:
    """Generate a human-readable description of an event."""
    if event.event_type == EventType.RUN_START:
        return f"Run started (model: {event.model_name or 'unknown'})"
    elif event.event_type == EventType.TOOL_CALL:
        return f"Tool call: {event.tool_name}"
    elif event.event_type == EventType.TOOL_RESULT:
        return f"Tool result: {event.tool_name} - success"
    elif event.event_type == EventType.TOOL_ERROR:
        return f"Tool error: {event.tool_name} - {event.error_type or 'unknown error'}"
    elif event.event_type == EventType.FAULT_INJECTED:
        fault_type = "unknown fault"
        if event.metadata and isinstance(event.metadata, dict):
            fault_type = event.metadata.get("fault_type", "unknown fault")
        return f"Fault injected: {fault_type} on {event.tool_name}"
    elif event.event_type == EventType.RETRY:
        strategy = "retry"
        if event.metadata and isinstance(event.metadata, dict):
            strategy = event.metadata.get("strategy", "retry")
        return f"Retry attempted: {strategy}"
    elif event.event_type == EventType.FINAL_OUTPUT:
        return "Final output produced"
    elif event.event_type == EventType.RUN_END:
        return f"Run ended: {event.metadata.get('reason', 'completed') if event.metadata else 'completed'}"
    else:
        return None


def _determine_failure_reason(trace: Trace, episodes: list[RecoveryEpisode]) -> str:
    """Determine the reason for failure."""
    sorted_events = trace.sorted_events()

    # Check for FINAL_OUTPUT
    has_final_output = any(e.event_type == EventType.FINAL_OUTPUT for e in sorted_events)
    if not has_final_output:
        unrecovered_episodes = [e for e in episodes if not e.recovered]
        if unrecovered_episodes:
            return f"Unrecovered error episodes: {len(unrecovered_episodes)} episode(s) failed to recover"
        return "No final output produced"

    # Check for errors after final output
    final_output_idx = None
    for i, event in enumerate(sorted_events):
        if event.event_type == EventType.FINAL_OUTPUT:
            final_output_idx = i
            break

    if final_output_idx is not None:
        errors_after = [
            e for e in sorted_events[final_output_idx + 1 :] if e.event_type == EventType.TOOL_ERROR
        ]
        if errors_after:
            return "Errors occurred after final output"

    # Check for task validation failure
    unrecovered = [e for e in episodes if not e.recovered]
    if unrecovered:
        return f"Task validation failed: {len(unrecovered)} unrecovered episode(s)"

    return "Unknown failure reason"


def _compute_total_duration(trace: Trace) -> float | None:
    """Compute total duration of trace in milliseconds."""
    sorted_events = trace.sorted_events()
    if len(sorted_events) < 2:
        return None

    start_time = sorted_events[0].timestamp
    end_time = sorted_events[-1].timestamp
    delta = end_time - start_time
    return delta.total_seconds() * 1000.0


def extract_fault_types_from_trace(trace: Trace) -> list[str]:
    """
    Extract all fault types encountered in a trace.

    Args:
        trace: Trace to analyze

    Returns:
        List of unique fault type strings
    """
    fault_types = set()

    # Extract from FAULT_INJECTED events
    for event in trace.events:
        if event.event_type == EventType.FAULT_INJECTED:
            if event.metadata and isinstance(event.metadata, dict):
                fault_type = event.metadata.get("fault_type")
                if fault_type:
                    fault_types.add(fault_type)

    # Extract from TOOL_ERROR events (map error types to fault types)
    error_to_fault = {
        "TIMEOUT": "timeout",
        "MALFORMED_RESPONSE": "malformed_json",
        "SCHEMA_VALIDATION": "schema_drift",
        "RATE_LIMIT": "rate_limit",
    }

    for event in trace.events:
        if event.event_type == EventType.TOOL_ERROR:
            if event.error_type:
                # Try to map error type to fault type
                fault_type = error_to_fault.get(event.error_type, event.error_type.lower())
                fault_types.add(fault_type)

    # Also check for malformed JSON in TOOL_RESULT
    for event in trace.events:
        if event.event_type == EventType.TOOL_RESULT:
            if isinstance(event.response, str):
                try:
                    import json

                    json.loads(event.response)
                except (json.JSONDecodeError, TypeError):
                    # Malformed JSON detected
                    fault_types.add("malformed_json")

    return sorted(list(fault_types))

