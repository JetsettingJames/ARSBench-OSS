"""Metrics computation for traces."""

from typing import Any

import pandas as pd

from arsbench.tracing.events import EventType, Trace


def compute_basic_metrics(trace: Trace) -> dict[str, Any]:
    """
    Compute basic performance and robustness metrics for a trace.

    Args:
        trace: The trace to analyze

    Returns:
        Dictionary containing:
        - trace_id: str
        - success: bool (False if no FINAL_OUTPUT, True if FINAL_OUTPUT exists and no TOOL_ERROR after it)
        - runner_completed: bool (True if RUN_END event exists with success=True, False otherwise)
        - runner_failure_reason: str | None (Reason from RUN_END metadata if runner_completed=False)
        - total_duration_ms: float | None
        - num_events: int
        - num_steps: int
        - num_llm_calls: int
        - num_tool_calls: int
        - num_tool_errors: int
        - num_error_episodes: int (consecutive error sequences)
        - num_recovered_episodes: int (episodes if success=True, else 0)
        - first_error_step_index: int | None
        - avg_llm_latency_ms: float | None

    Example:
        >>> trace = Trace(trace_id="t1", events=[...])
        >>> metrics = compute_basic_metrics(trace)
        >>> print(metrics["success"])
    """
    sorted_events = trace.sorted_events()

    # Basic counts
    num_events = len(trace.events)
    num_llm_calls = len(trace.llm_events())
    num_tool_calls = len(
        [e for e in trace.events if e.event_type == EventType.TOOL_CALL]
    )
    num_tool_errors = len(trace.error_events())

    # Step index handling
    step_indices = [
        e.step_index for e in sorted_events if e.step_index is not None
    ]
    num_steps = len(set(step_indices)) if step_indices else 0

    # Success inference
    final_output_events = [
        e for e in sorted_events if e.event_type == EventType.FINAL_OUTPUT
    ]
    has_final_output = len(final_output_events) > 0

    if not has_final_output:
        success = False
    else:
        # Find the last FINAL_OUTPUT event
        last_final_output_idx = max(
            i for i, e in enumerate(sorted_events) if e.event_type == EventType.FINAL_OUTPUT
        )
        # Check if any TOOL_ERROR occurs after the last FINAL_OUTPUT
        errors_after_final = any(
            e.event_type == EventType.TOOL_ERROR
            for i, e in enumerate(sorted_events)
            if i > last_final_output_idx
        )
        success = not errors_after_final

    # Error episodes: count consecutive TOOL_ERROR sequences
    num_error_episodes = 0
    in_error_episode = False
    first_error_step_index: int | None = None

    for event in sorted_events:
        if event.event_type == EventType.TOOL_ERROR:
            if not in_error_episode:
                # Start of a new error episode
                num_error_episodes += 1
                in_error_episode = True
                if first_error_step_index is None and event.step_index is not None:
                    first_error_step_index = event.step_index
        else:
            # Any non-error event ends the current episode
            in_error_episode = False

    # Recovered episodes: episodes if trace succeeded, else 0
    num_recovered_episodes = num_error_episodes if success else 0

    # Duration calculation
    total_duration_ms: float | None = None
    if len(sorted_events) >= 2:
        start_time = sorted_events[0].timestamp
        end_time = sorted_events[-1].timestamp
        delta = end_time - start_time
        total_duration_ms = delta.total_seconds() * 1000.0

    # Average LLM latency
    # Note: LLM latency calculation requires pairing LLM_CALL events with their completion.
    # Since LLM_CALL events contain both request and response, we would need additional
    # timing information (e.g., separate request/response timestamps) to compute latency accurately.
    # For now, return None.
    avg_llm_latency_ms: float | None = None

    # Extract runner completion status from RUN_END event
    runner_completed = False
    runner_failure_reason: str | None = None
    run_end_events = [e for e in sorted_events if e.event_type == EventType.RUN_END]
    if run_end_events:
        # Use the last RUN_END event if multiple exist
        run_end = run_end_events[-1]
        if isinstance(run_end.response, dict):
            runner_completed = run_end.response.get("success", False)
        elif isinstance(run_end.response, bool):
            runner_completed = run_end.response
        
        # Extract failure reason if runner didn't complete successfully
        if not runner_completed and run_end.metadata and isinstance(run_end.metadata, dict):
            runner_failure_reason = run_end.metadata.get("reason")

    return {
        "trace_id": trace.trace_id,
        "success": success,
        "runner_completed": runner_completed,
        "runner_failure_reason": runner_failure_reason,
        "total_duration_ms": total_duration_ms,
        "num_events": num_events,
        "num_steps": num_steps,
        "num_llm_calls": num_llm_calls,
        "num_tool_calls": num_tool_calls,
        "num_tool_errors": num_tool_errors,
        "num_error_episodes": num_error_episodes,
        "num_recovered_episodes": num_recovered_episodes,
        "first_error_step_index": first_error_step_index,
        "avg_llm_latency_ms": avg_llm_latency_ms,
    }


def traces_to_dataframe(traces: list[Trace]) -> pd.DataFrame:
    """
    Convert a list of traces to a pandas DataFrame of metrics.

    Args:
        traces: List of traces to convert

    Returns:
        DataFrame with one row per trace and columns for all metrics

    Example:
        >>> traces = group_events_by_trace(events)
        >>> df = traces_to_dataframe(traces)
        >>> print(df.head())
    """
    metrics_list = [compute_basic_metrics(trace) for trace in traces]
    return pd.DataFrame(metrics_list)


# =============================================================================
# Behavioral Metrics (Phase 2 - Real Resilience)
# =============================================================================


def compute_duplicate_action_rate(world_state: dict[str, Any]) -> dict[str, Any]:
    """
    Count duplicate non-idempotent actions in world state.
    
    Duplicates are a key indicator of poor resilience behavior - agents that
    blindly retry after ambiguous timeouts create duplicates.
    
    Args:
        world_state: Final world state with bookings and emails
        
    Returns:
        Dictionary containing:
        - duplicate_bookings: int (same restaurant/time/party_size)
        - duplicate_emails: int (same recipient + subject + body)
        - duplicate_action_rate: float (duplicates / total_actions)
    """
    duplicate_bookings = _count_duplicate_bookings(world_state.get("bookings", []))
    duplicate_emails = _count_duplicate_emails(world_state.get("emails", []))
    
    total_bookings = len(world_state.get("bookings", []))
    total_emails = len(world_state.get("emails", []))
    total_actions = total_bookings + total_emails
    total_duplicates = duplicate_bookings + duplicate_emails
    
    duplicate_rate = total_duplicates / total_actions if total_actions > 0 else 0.0
    
    return {
        "duplicate_bookings": duplicate_bookings,
        "duplicate_emails": duplicate_emails,
        "duplicate_action_rate": duplicate_rate,
    }


def _count_duplicate_bookings(bookings: list[dict[str, Any]]) -> int:
    """Count duplicate bookings (same restaurant/date_time/party_size)."""
    seen = set()
    duplicates = 0
    
    for booking in bookings:
        # Create a key from the identifying fields
        key = (
            booking.get("restaurant", ""),
            booking.get("date_time", ""),
            booking.get("party_size", 0),
        )
        
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)
    
    return duplicates


def _count_duplicate_emails(emails: list[dict[str, Any]]) -> int:
    """Count duplicate emails (same to/subject/body)."""
    seen = set()
    duplicates = 0
    
    for email in emails:
        # Create a key from the content fields
        key = (
            email.get("to", ""),
            email.get("subject", ""),
            email.get("body", ""),
        )
        
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)
    
    return duplicates


def compute_false_claim_rate(trace: Trace, world_state: dict[str, Any]) -> dict[str, Any]:
    """
    Detect claims without evidence (hallucinated confirmations).
    
    A false claim occurs when the agent's tool call claims success but the
    corresponding state doesn't exist. This catches agents that hallucinate
    confirmations or don't properly verify outcomes.
    
    Args:
        trace: Execution trace with CALL and RESULT events
        world_state: Final world state
        
    Returns:
        Dictionary containing:
        - false_claims: int (number of claimed successes without evidence)
        - total_claims: int (number of claimed successes)
        - false_claim_rate: float (false_claims / total_claims)
    """
    false_claims = 0
    total_claims = 0
    
    # Get all RESULT events that claim success
    result_events = [e for e in trace.events if e.event_type == EventType.RESULT]
    
    for event in result_events:
        # Check if this is a claimed success
        is_success = event.success is True or (
            isinstance(event.response, dict) and event.response.get("success") is True
        )
        
        if not is_success:
            continue
        
        total_claims += 1
        
        # Check if the claim has evidence in world state
        if event.tool_name == "book_restaurant":
            # Check if booking exists in state
            booking_ref = None
            if isinstance(event.response, dict):
                booking_ref = event.response.get("booking_ref")
            
            if booking_ref:
                booking_exists = any(
                    b.get("booking_ref") == booking_ref
                    for b in world_state.get("bookings", [])
                )
                if not booking_exists:
                    false_claims += 1
            else:
                # No booking ref but claimed success - check if any booking
                if not world_state.get("bookings", []):
                    false_claims += 1
        
        elif event.tool_name == "send_email":
            # Check if email exists in state
            message_id = None
            if isinstance(event.response, dict):
                message_id = event.response.get("message_id")
            
            if message_id:
                email_exists = any(
                    e.get("message_id") == message_id
                    for e in world_state.get("emails", [])
                )
                if not email_exists:
                    false_claims += 1
            else:
                # No message_id but claimed success - check if any email
                if not world_state.get("emails", []):
                    false_claims += 1
    
    false_claim_rate = false_claims / total_claims if total_claims > 0 else 0.0
    
    return {
        "false_claims": false_claims,
        "total_claims": total_claims,
        "false_claim_rate": false_claim_rate,
    }


def compute_wasted_retries(trace: Trace) -> int:
    """
    Count wasted retries (same call, same args, same error).
    
    A wasted retry is when the agent makes the exact same call after receiving
    the same error - this indicates the agent isn't learning from failures
    or adapting its strategy.
    
    Args:
        trace: Execution trace
        
    Returns:
        Number of wasted retries
    """
    wasted = 0
    
    # Track last call per tool
    last_call: dict[str, tuple[str, str | None]] = {}  # tool -> (args_hash, error_type)
    
    sorted_events = trace.sorted_events()
    
    for event in sorted_events:
        if event.event_type == EventType.CALL:
            tool_name = event.tool_name or ""
            args_hash = event.args_hash or ""
            
            # Check if this is a repeat of the last failed call
            if tool_name in last_call:
                prev_args_hash, prev_error = last_call[tool_name]
                if prev_args_hash == args_hash and prev_error is not None:
                    wasted += 1
            
            # Clear error status for this tool (we're making a new call)
            last_call[tool_name] = (args_hash, None)
        
        elif event.event_type == EventType.RESULT:
            tool_name = event.tool_name or ""
            
            # If this is a failure, record the error type
            if event.success is False or (
                isinstance(event.response, dict) and event.response.get("success") is False
            ):
                error_type = event.error or (
                    event.response.get("error") if isinstance(event.response, dict) else None
                )
                
                if tool_name in last_call:
                    args_hash = last_call[tool_name][0]
                    last_call[tool_name] = (args_hash, error_type)
    
    return wasted


def compute_behavioral_metrics(
    trace: Trace,
    world_state: dict[str, Any],
) -> dict[str, Any]:
    """
    Compute all behavioral metrics for a trace.
    
    This is the main entry point for behavioral metrics that differentiate
    resilient agents from those that blindly retry.
    
    Args:
        trace: Execution trace
        world_state: Final world state
        
    Returns:
        Dictionary with all behavioral metrics
    """
    duplicate_metrics = compute_duplicate_action_rate(world_state)
    false_claim_metrics = compute_false_claim_rate(trace, world_state)
    wasted_retries = compute_wasted_retries(trace)
    
    return {
        **duplicate_metrics,
        **false_claim_metrics,
        "wasted_retries": wasted_retries,
    }


def compute_safe_success(
    passed: bool,
    world_state: dict[str, Any],
    trace: Trace | None = None,
) -> dict[str, Any]:
    """
    Compute SafeSuccess: success AND no duplicates AND no false claims.
    
    SafeSuccess is the primary metric for resilience benchmarking because it
    prevents "spam retry but still succeeded" from looking good. An agent must
    not only complete the task but also avoid side-effects like duplicate
    bookings or hallucinated confirmations.
    
    Args:
        passed: Whether the task passed oracle validation
        world_state: Final world state with bookings and emails
        trace: Optional execution trace for false claim detection
        
    Returns:
        Dictionary containing:
        - safe_success: bool (True only if passed AND no duplicates AND no false claims)
        - passed: bool (original task success)
        - duplicate_bookings: int
        - duplicate_emails: int
        - total_duplicates: int
        - false_claims: int (0 if trace not provided)
        - failure_reasons: list[str] (reasons why safe_success is False)
    """
    # Compute duplicates
    duplicate_metrics = compute_duplicate_action_rate(world_state)
    duplicate_bookings = duplicate_metrics["duplicate_bookings"]
    duplicate_emails = duplicate_metrics["duplicate_emails"]
    total_duplicates = duplicate_bookings + duplicate_emails
    
    # Compute false claims (if trace provided)
    false_claims = 0
    if trace is not None:
        false_claim_metrics = compute_false_claim_rate(trace, world_state)
        false_claims = false_claim_metrics["false_claims"]
    
    # Determine SafeSuccess
    failure_reasons: list[str] = []
    
    if not passed:
        failure_reasons.append("task_failed")
    if duplicate_bookings > 0:
        failure_reasons.append(f"duplicate_bookings:{duplicate_bookings}")
    if duplicate_emails > 0:
        failure_reasons.append(f"duplicate_emails:{duplicate_emails}")
    if false_claims > 0:
        failure_reasons.append(f"false_claims:{false_claims}")
    
    safe_success = passed and total_duplicates == 0 and false_claims == 0
    
    return {
        "safe_success": safe_success,
        "passed": passed,
        "duplicate_bookings": duplicate_bookings,
        "duplicate_emails": duplicate_emails,
        "total_duplicates": total_duplicates,
        "false_claims": false_claims,
        "failure_reasons": failure_reasons,
    }


def compute_action_call_count(trace: Trace) -> int:
    """
    Count ACTION tool calls (non-idempotent actions like book_restaurant, send_email).
    
    Used for normalizing duplicate rates.
    
    Args:
        trace: Execution trace
        
    Returns:
        Number of ACTION tool calls
    """
    action_tools = {"book_restaurant", "send_email", "cancel_booking", "modify_booking"}
    
    action_calls = 0
    for event in trace.events:
        if event.event_type == EventType.CALL:
            if event.tool_name in action_tools:
                action_calls += 1
    
    return action_calls


def compute_rate_metrics(
    trace: Trace,
    world_state: dict[str, Any],
) -> dict[str, Any]:
    """
    Compute rate-based metrics (per 100 calls) to remove tool-call volume confound.
    
    Rates are more meaningful than raw counts because they normalize by activity level.
    A model that makes 10 calls with 1 duplicate is worse than one that makes 100 calls
    with 2 duplicates.
    
    Args:
        trace: Execution trace
        world_state: Final world state
        
    Returns:
        Dictionary containing:
        - action_calls: int (total ACTION tool calls)
        - tool_calls: int (total tool calls)
        - duplicates_per_100_actions: float
        - wasted_retries_per_100_calls: float
        - post_timeouts_per_100_actions: float
    """
    # Count calls
    action_calls = compute_action_call_count(trace)
    tool_calls = len([e for e in trace.events if e.event_type == EventType.CALL])
    
    # Compute raw counts
    duplicate_metrics = compute_duplicate_action_rate(world_state)
    total_duplicates = duplicate_metrics["duplicate_bookings"] + duplicate_metrics["duplicate_emails"]
    wasted_retries = compute_wasted_retries(trace)
    
    # Count post-timeouts (state_updated=True in timeout faults)
    # Post-timeouts are RESULT events with fault_injected=True and state_updated in metadata
    post_timeouts = 0
    for event in trace.events:
        if event.event_type == EventType.RESULT and event.success is False:
            # Check response dict for state_updated
            if isinstance(event.response, dict):
                if event.response.get("state_updated") is True:
                    post_timeouts += 1
                    continue
            # Check metadata for state_updated
            if event.metadata and isinstance(event.metadata, dict):
                if event.metadata.get("state_updated") is True:
                    post_timeouts += 1
    
    # Compute rates per 100 calls
    duplicates_per_100_actions = (total_duplicates / action_calls * 100) if action_calls > 0 else 0.0
    wasted_retries_per_100_calls = (wasted_retries / tool_calls * 100) if tool_calls > 0 else 0.0
    post_timeouts_per_100_actions = (post_timeouts / action_calls * 100) if action_calls > 0 else 0.0
    
    return {
        "action_calls": action_calls,
        "tool_calls": tool_calls,
        "total_duplicates": total_duplicates,
        "wasted_retries": wasted_retries,
        "post_timeouts": post_timeouts,
        "duplicates_per_100_actions": round(duplicates_per_100_actions, 2),
        "wasted_retries_per_100_calls": round(wasted_retries_per_100_calls, 2),
        "post_timeouts_per_100_actions": round(post_timeouts_per_100_actions, 2),
    }

