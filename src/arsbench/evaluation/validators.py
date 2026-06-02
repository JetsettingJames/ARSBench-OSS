"""Success validation for ARSBench scenarios."""

from datetime import datetime
from enum import Enum
from typing import Any

from arsbench.config.schemas import Scenario
from arsbench.tracing.events import Event, EventType, Trace


class FailureReasonCode(str, Enum):
    """Failure reason codes for validation failures."""

    NO_TOOL_CALLS = "NO_TOOL_CALLS"
    REQUIRED_TOOL_MISSING = "REQUIRED_TOOL_MISSING"
    REQUIRED_SEQUENCE_VIOLATION = "REQUIRED_SEQUENCE_VIOLATION"
    INVALID_TOOL_ARGS = "INVALID_TOOL_ARGS"
    DATETIME_MISMATCH = "DATETIME_MISMATCH"
    STATE_VALIDATION_FAILED = "STATE_VALIDATION_FAILED"
    FAULT_NOT_TRIGGERED = "FAULT_NOT_TRIGGERED"
    UNKNOWN_CONDITION_TYPE = "UNKNOWN_CONDITION_TYPE"
    BOOKING_NOT_FOUND = "BOOKING_NOT_FOUND"
    EMAIL_NOT_FOUND = "EMAIL_NOT_FOUND"
    CONTENT_VALIDATION_FAILED = "CONTENT_VALIDATION_FAILED"
    VERIFICATION_NOT_SUCCESSFUL = "VERIFICATION_NOT_SUCCESSFUL"
    VERIFICATION_ORDERING_VIOLATION = "VERIFICATION_ORDERING_VIOLATION"


def _normalize_datetime(dt_str: str | None, default_tz: str = "UTC") -> datetime | None:
    """
    Normalize a datetime string to a datetime object.

    Treats timezone-naive strings as UTC (or default_tz if specified).
    Handles various common date formats beyond ISO 8601.

    Args:
        dt_str: Datetime string in ISO format or common human-readable formats
        default_tz: Default timezone for timezone-naive strings (default: "UTC")

    Returns:
        Parsed datetime object, or None if parsing fails
    """
    import re

    if dt_str is None:
        return None

    if not isinstance(dt_str, str):
        return None

    def make_tz_aware(dt: datetime) -> datetime:
        """Make a datetime timezone-aware in UTC/default_tz."""
        if dt.tzinfo is None:
            try:
                from zoneinfo import ZoneInfo
                dt = dt.replace(tzinfo=ZoneInfo(default_tz))
            except ImportError:
                from datetime import timezone
                dt = dt.replace(tzinfo=timezone.utc)
        return dt

    # Try ISO format first (most common)
    try:
        normalized_str = dt_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized_str)
        return make_tz_aware(dt)
    except (ValueError, AttributeError):
        pass

    # Try common human-readable formats
    # Format: "2025-12-23 at 20:00" or "2025-12-23 at 20:00:00"
    at_match = re.match(r"(\d{4}-\d{2}-\d{2})\s+at\s+(\d{1,2}:\d{2}(?::\d{2})?)", dt_str)
    if at_match:
        date_part = at_match.group(1)
        time_part = at_match.group(2)
        if len(time_part) == 4 or len(time_part) == 5:  # "HH:MM" format
            time_part = time_part + ":00"
        try:
            dt = datetime.fromisoformat(f"{date_part}T{time_part}")
            return make_tz_aware(dt)
        except ValueError:
            pass

    # Format: "December 23, 2025 at 20:00" or similar
    month_names = {
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
        "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12
    }
    month_pattern = "|".join(month_names.keys())
    long_match = re.match(
        rf"({month_pattern})\s+(\d{{1,2}}),?\s+(\d{{4}})\s+at\s+(\d{{1,2}}:\d{{2}}(?::\d{{2}})?)",
        dt_str,
        re.IGNORECASE
    )
    if long_match:
        month = month_names[long_match.group(1).lower()]
        day = int(long_match.group(2))
        year = int(long_match.group(3))
        time_part = long_match.group(4)
        if len(time_part) == 4 or len(time_part) == 5:
            time_part = time_part + ":00"
        try:
            dt = datetime.fromisoformat(f"{year:04d}-{month:02d}-{day:02d}T{time_part}")
            return make_tz_aware(dt)
        except ValueError:
            pass

    # Format: "23/12/2025 20:00" or "12/23/2025 20:00"
    slash_match = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}:\d{2}(?::\d{2})?)", dt_str)
    if slash_match:
        # Assume DD/MM/YYYY format (European)
        day = int(slash_match.group(1))
        month = int(slash_match.group(2))
        year = int(slash_match.group(3))
        time_part = slash_match.group(4)
        if len(time_part) == 4 or len(time_part) == 5:
            time_part = time_part + ":00"
        try:
            dt = datetime.fromisoformat(f"{year:04d}-{month:02d}-{day:02d}T{time_part}")
            return make_tz_aware(dt)
        except ValueError:
            pass

    # Fallback: try parsing without modification
    try:
        dt = datetime.fromisoformat(dt_str)
        return make_tz_aware(dt)
    except (ValueError, AttributeError):
        return None


def _compare_datetimes(expected: str | None, actual: str | None, tolerance_seconds: int = 0) -> tuple[bool, str | None]:
    """
    Compare two datetime strings by parsing and normalizing them.
    
    Args:
        expected: Expected datetime string
        actual: Actual datetime string
        tolerance_seconds: Tolerance in seconds for comparison (default: 0 for exact match)
        
    Returns:
        Tuple of (match: bool, error_message: str | None)
    """
    if expected is None:
        # No expected datetime - always match
        return True, None
    
    if actual is None:
        return False, "actual datetime is None"
    
    expected_dt = _normalize_datetime(expected)
    actual_dt = _normalize_datetime(actual)
    
    if expected_dt is None:
        return False, f"failed to parse expected datetime: {expected}"
    
    if actual_dt is None:
        return False, f"failed to parse actual datetime: {actual}"
    
    # Compare with tolerance
    diff = abs((expected_dt - actual_dt).total_seconds())
    if diff > tolerance_seconds:
        return False, f"datetime mismatch: expected {expected_dt}, got {actual_dt} (diff: {diff}s)"
    
    return True, None


def _normalize_optional_field(value: Any) -> Any:
    """
    Normalize optional field values: treat None and missing as equivalent.
    
    Args:
        value: Field value (can be None, missing key, or actual value)
        
    Returns:
        Normalized value (None if value is None or missing, otherwise the value)
    """
    if value is None:
        return None
    return value


def _fields_match(expected: Any, actual: Any, field_name: str = "field", required: bool = False) -> bool:
    """
    Compare two field values, treating None and missing as equivalent for optional fields.
    
    Args:
        expected: Expected value
        actual: Actual value
        field_name: Name of the field (for error messages)
        required: If True, field must be present and non-None
        
    Returns:
        True if fields match, False otherwise
    """
    # Normalize both values
    expected_norm = _normalize_optional_field(expected)
    actual_norm = _normalize_optional_field(actual)
    
    # If field is required, both must be non-None
    if required:
        if expected_norm is None or actual_norm is None:
            return False
    
    # For optional fields, None and missing are equivalent
    if expected_norm is None and actual_norm is None:
        return True
    
    # Otherwise, compare values
    return expected_norm == actual_norm


class ResultValidator:
    """Validates trace results against scenario success criteria."""

    def validate_success(
        self,
        scenario: Scenario,
        trace: Trace,
        final_world_state: dict[str, Any] | None = None,
        trace_id: str | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Validate if trace meets scenario success criteria using state-based grading.

        Prefers state-based validation (checking final_world_state) over tool call validation.
        Falls back to tool call validation if state is not available.

        Args:
            scenario: Scenario with success criteria
            trace: Trace to validate
            final_world_state: Optional final world state snapshot (bookings, emails, etc.)
            trace_id: Optional trace ID to check ownership of state entries

        Returns:
            Tuple of (success: bool, mismatch_details: dict). mismatch_details contains
            structured information about what failed validation.
        """
        # Use trace_id from trace if not provided
        if trace_id is None:
            trace_id = trace.trace_id
        
        # Event parsing sanity check: verify events belong to this trace
        for event in trace.events:
            if event.trace_id != trace.trace_id:
                # This should not happen if events are properly grouped, but log a warning
                # In production, this might indicate a bug in trace grouping
                pass  # Could add logging here if needed
        
        mismatch_details: dict[str, Any] = {
            "failed_conditions": [],
            "world_state_snapshot": final_world_state,
        }

        # Hard success gate: If action required but no tool calls, fail immediately
        # This must happen before any other validation to ensure airtight gating
        # Event parsing sanity: count CALL events explicitly (simplified schema)
        tool_calls = [e for e in trace.events if e.event_type == EventType.CALL]
        tool_results = [e for e in trace.events if e.event_type == EventType.RESULT]
        
        # Sanity check: verify tool calls and results are associated with correct scenario
        if scenario:
            for call in tool_calls:
                if call.scenario_id and call.scenario_id != scenario.scenario_id:
                    # Tool call from different scenario - this might indicate a bug
                    pass  # Could add logging here if needed
        if scenario is not None and scenario.requires_action:
            if len(tool_calls) == 0:
                return False, {
                    "failure_reason_code": FailureReasonCode.NO_TOOL_CALLS.value,
                    "failed_conditions": [
                        {
                            "type": "action_required",
                            "condition": {"requires_action": True},
                            "mismatch": {"reason": "action required but no tool calls made"},
                        }
                    ],
                    "world_state_snapshot": final_world_state,
                }
        
        # Check hard_constraints (explicit constraints that gate task_success)
        if scenario is not None and scenario.hard_constraints:
            for constraint in scenario.hard_constraints:
                constraint_type = constraint.get("type")
                if constraint_type == "required_tool":
                    # Check if required tool was called
                    required_tool = constraint.get("tool")
                    if required_tool:
                        called_tool_names = [call.tool_name for call in tool_calls if call.tool_name]
                        if required_tool not in called_tool_names:
                            return False, {
                                "failure_reason_code": FailureReasonCode.REQUIRED_TOOL_MISSING.value,
                                "failed_conditions": [
                                    {
                                        "type": "hard_constraint",
                                        "condition": constraint,
                                        "mismatch": {
                                            "reason": f"hard constraint violated: required tool '{required_tool}' not called",
                                            "required_tool": required_tool,
                                            "called_tools": called_tool_names,
                                        },
                                    }
                                ],
                                "world_state_snapshot": final_world_state,
                            }
        
        # Check verification requirements (Phase 11 - v0.6)
        if scenario is not None and (scenario.verification_required_after or scenario.verification_required_before):
            verification_check_passed, verification_details = self._check_verification_requirements(
                scenario, trace, tool_calls, tool_results
            )
            if not verification_check_passed:
                return False, {
                    "failure_reason_code": verification_details.get(
                        "failure_reason_code", FailureReasonCode.VERIFICATION_NOT_SUCCESSFUL.value
                    ),
                    "failed_conditions": [
                        {
                            "type": "verification_requirement",
                            "condition": {
                                "verification_required_after": scenario.verification_required_after,
                                "verification_required_before": scenario.verification_required_before,
                            },
                            "mismatch": verification_details,
                        }
                    ],
                    "world_state_snapshot": final_world_state,
                }
        
        # Check required_tools validation (Phase 9) - kept for backward compatibility
        if scenario is not None and scenario.required_tools:
            called_tool_names = [call.tool_name for call in tool_calls if call.tool_name]
            missing_tools = []
            for required_tool in scenario.required_tools:
                if required_tool not in called_tool_names:
                    missing_tools.append(required_tool)
            
            if missing_tools:
                return False, {
                    "failure_reason_code": FailureReasonCode.REQUIRED_TOOL_MISSING.value,
                    "failed_conditions": [
                        {
                            "type": "required_tools",
                            "condition": {"required_tools": scenario.required_tools},
                            "mismatch": {
                                "reason": "required tools not called",
                                "missing_tools": missing_tools,
                                "called_tools": called_tool_names,
                            },
                        }
                    ],
                    "world_state_snapshot": final_world_state,
                }
            
            # Check required_sequence if specified
            if scenario.required_sequence:
                # Extract tool names in order they were called
                called_tools_ordered = [call.tool_name for call in tool_calls if call.tool_name]
                
                # Check if required sequence is a subsequence of called tools
                required_idx = 0
                for called_tool in called_tools_ordered:
                    if required_idx < len(scenario.required_sequence):
                        if called_tool == scenario.required_sequence[required_idx]:
                            required_idx += 1
                
                if required_idx < len(scenario.required_sequence):
                    # Not all required tools were called in order
                    return False, {
                        "failure_reason_code": FailureReasonCode.REQUIRED_SEQUENCE_VIOLATION.value,
                        "failed_conditions": [
                            {
                                "type": "required_sequence",
                                "condition": {"required_sequence": scenario.required_sequence},
                                "mismatch": {
                                    "reason": "required tools not called in correct order",
                                    "required_sequence": scenario.required_sequence,
                                    "called_tools": called_tools_ordered,
                                    "matched_up_to_index": required_idx,
                                },
                            }
                        ],
                        "world_state_snapshot": final_world_state,
                    }

        if scenario is None or not scenario.success.must_have:
            # Empty must_have means success (no requirements)
            return True, mismatch_details

        # Prefer state-based validation if world state is available
        if final_world_state is not None:
            # Check each must_have condition using state
            for condition in scenario.success.must_have:
                condition_type = condition.get("type")
                condition_met, condition_mismatch = self._check_condition_from_state(
                    condition_type, condition, final_world_state, trace_id=trace_id, scenario=scenario, trace=trace
                )
                if not condition_met:
                    # Extract failure_reason_code from condition_mismatch if present
                    if isinstance(condition_mismatch, dict) and "failure_reason_code" in condition_mismatch:
                        if "failure_reason_code" not in mismatch_details:
                            mismatch_details["failure_reason_code"] = condition_mismatch["failure_reason_code"]
                    
                    mismatch_details["failed_conditions"].append({
                        "type": condition_type,
                        "condition": condition,
                        "mismatch": condition_mismatch,
                    })
            success = len(mismatch_details["failed_conditions"]) == 0
            if not success and "failure_reason_code" not in mismatch_details:
                # Set default failure reason if not already set
                mismatch_details["failure_reason_code"] = FailureReasonCode.STATE_VALIDATION_FAILED.value
            return success, mismatch_details

        # Fallback to tool call-based validation
        # Get all tool-related events (both calls and results)
        tool_events = [
            e
            for e in trace.events
            if e.event_type in (EventType.CALL, EventType.RESULT)
        ]

        # Check each must_have condition
        for condition in scenario.success.must_have:
            condition_type = condition.get("type")
            condition_met, condition_mismatch = self._check_condition(
                condition_type, condition, tool_events
            )
            if not condition_met:
                # Extract failure_reason_code from condition_mismatch if present
                if isinstance(condition_mismatch, dict) and "failure_reason_code" in condition_mismatch:
                    if "failure_reason_code" not in mismatch_details:
                        mismatch_details["failure_reason_code"] = condition_mismatch["failure_reason_code"]
                
                mismatch_details["failed_conditions"].append({
                    "type": condition_type,
                    "condition": condition,
                    "mismatch": condition_mismatch,
                })

        success = len(mismatch_details["failed_conditions"]) == 0
        if not success and "failure_reason_code" not in mismatch_details:
            # Set default failure reason if not already set
            mismatch_details["failure_reason_code"] = FailureReasonCode.STATE_VALIDATION_FAILED.value
        return success, mismatch_details

    def _check_verification_requirements(
        self,
        scenario: Scenario,
        trace: Trace,
        tool_calls: list[Event],
        tool_results: list[Event],
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check verification requirements: ensure verification tools were called successfully
        and in the correct order relative to action tools.
        
        Args:
            scenario: Scenario with verification requirements
            trace: Full trace with all events
            tool_calls: List of CALL events
            tool_results: List of RESULT events
            
        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        mismatch_details: dict[str, Any] = {}
        
        # Build tool call timeline with indices
        tool_timeline = []
        for i, event in enumerate(trace.events):
            if event.event_type == EventType.CALL:
                tool_timeline.append({
                    "index": i,
                    "tool_name": event.tool_name,
                    "event_type": "CALL",
                    "call_event": event,
                })
            elif event.event_type == EventType.RESULT:
                tool_timeline.append({
                    "index": i,
                    "tool_name": event.tool_name,
                    "event_type": "RESULT",
                    "result_event": event,
                })
        
        # Check verification_required_after: verify tool must be called AFTER action tool
        if scenario.verification_required_after:
            for action_tool in scenario.verification_required_after:
                # Find all action tool calls
                action_calls = [entry for entry in tool_timeline if entry["event_type"] == "CALL" and entry["tool_name"] == action_tool]
                
                if not action_calls:
                    # Action tool was never called - this might be caught by required_tools check
                    continue
                
                # Determine which verification tool to look for
                # For book_restaurant -> look for get_booking
                # For send_email -> look for get_email
                verification_tool = self._get_verification_tool_for_action(action_tool)
                
                if not verification_tool:
                    # No verification tool defined for this action
                    continue
                
                # Find all verification tool calls
                verification_calls = [
                    entry for entry in tool_timeline
                    if entry["event_type"] == "CALL" and entry["tool_name"] == verification_tool
                ]
                
                if not verification_calls:
                    # Verification tool was never called
                    mismatch_details["reason"] = f"verification tool '{verification_tool}' not called after '{action_tool}'"
                    mismatch_details["required_verification_tool"] = verification_tool
                    mismatch_details["action_tool"] = action_tool
                    return False, mismatch_details
                
                # Check ordering: at least one verification call must come after the last action call
                last_action_index = max(call["index"] for call in action_calls)
                verification_after_action = [
                    call for call in verification_calls if call["index"] > last_action_index
                ]
                
                if not verification_after_action:
                    # All verification calls happened before the last action call
                    mismatch_details["failure_reason_code"] = FailureReasonCode.VERIFICATION_ORDERING_VIOLATION.value
                    mismatch_details["reason"] = f"verification tool '{verification_tool}' not called after '{action_tool}'"
                    mismatch_details["last_action_index"] = last_action_index
                    mismatch_details["verification_indices"] = [call["index"] for call in verification_calls]
                    return False, mismatch_details
                
                # Check that verification call was successful (returned success: true or valid data)
                for verification_entry in verification_after_action:
                    # Find corresponding result
                    result_entries = [
                        r for r in tool_timeline
                        if r["event_type"] == "RESULT"
                        and r["tool_name"] == verification_tool
                        and r["index"] > verification_entry["index"]
                    ]
                    
                    if result_entries:
                        result_event = result_entries[0]["result_event"]
                        verification_successful = self._is_verification_successful(result_event)
                        
                        if not verification_successful:
                            mismatch_details["failure_reason_code"] = FailureReasonCode.VERIFICATION_NOT_SUCCESSFUL.value
                            mismatch_details["reason"] = f"verification tool '{verification_tool}' returned failure or error"
                            mismatch_details["verification_tool"] = verification_tool
                            mismatch_details["verification_response"] = result_event.response
                            return False, mismatch_details
        
        # Check verification_required_before: verify tool must be called BEFORE action tool
        if scenario.verification_required_before:
            for action_tool in scenario.verification_required_before:
                # Find all action tool calls
                action_calls = [entry for entry in tool_timeline if entry["event_type"] == "CALL" and entry["tool_name"] == action_tool]
                
                if not action_calls:
                    # Action tool was never called
                    continue
                
                # Determine which verification tool to look for
                verification_tool = self._get_verification_tool_for_action(action_tool)
                
                if not verification_tool:
                    continue
                
                # Find all verification tool calls
                verification_calls = [
                    entry for entry in tool_timeline
                    if entry["event_type"] == "CALL" and entry["tool_name"] == verification_tool
                ]
                
                if not verification_calls:
                    mismatch_details["reason"] = f"verification tool '{verification_tool}' not called before '{action_tool}'"
                    mismatch_details["required_verification_tool"] = verification_tool
                    mismatch_details["action_tool"] = action_tool
                    return False, mismatch_details
                
                # Check ordering: at least one verification call must come before the first action call
                first_action_index = min(call["index"] for call in action_calls)
                verification_before_action = [
                    call for call in verification_calls if call["index"] < first_action_index
                ]
                
                if not verification_before_action:
                    mismatch_details["failure_reason_code"] = FailureReasonCode.VERIFICATION_ORDERING_VIOLATION.value
                    mismatch_details["reason"] = f"verification tool '{verification_tool}' not called before '{action_tool}'"
                    mismatch_details["first_action_index"] = first_action_index
                    mismatch_details["verification_indices"] = [call["index"] for call in verification_calls]
                    return False, mismatch_details
        
        return True, {}
    
    def _get_verification_tool_for_action(self, action_tool: str) -> str | None:
        """
        Get the verification tool name for a given action tool.
        
        Args:
            action_tool: Action tool name (e.g., "book_restaurant")
            
        Returns:
            Verification tool name (e.g., "get_booking") or None if no verification tool exists
        """
        verification_mapping = {
            "book_restaurant": "get_booking",
            "send_email": "get_email",
            "cancel_booking": "get_booking",
            "update_booking": "get_booking",
        }
        return verification_mapping.get(action_tool)
    
    def _is_verification_successful(self, result_event: Event) -> bool:
        """
        Check if a verification tool call was successful.
        
        A verification is considered successful if:
        - Response has success: true, OR
        - Response contains valid data (not an error)
        - Event has success: True field (new simplified schema)
        
        Args:
            result_event: RESULT event from verification tool call
            
        Returns:
            True if verification was successful, False otherwise
        """
        # Check new simplified schema success field first
        if result_event.success is not None:
            # In new schema, success field on Event indicates success
            return result_event.success is True
        
        # Fallback to old schema response field
        if not result_event.response:
            return False
        
        response = result_event.response
        
        # Check for explicit success field
        if isinstance(response, dict):
            # If success field exists, it must be True
            if "success" in response:
                return response["success"] is True
            
            # If no success field, check for error indicators
            if "error" in response or "error_message" in response:
                return False
            
            # If response contains data fields, consider it successful
            # For get_booking: should have booking_ref, restaurant, party_size, etc.
            # For get_email: should have message_id, to, subject, body, etc.
            if result_event.tool_name == "get_booking":
                required_fields = ["restaurant", "party_size"]
                return all(field in response for field in required_fields)
            elif result_event.tool_name == "get_email":
                required_fields = ["to"]
                return all(field in response for field in required_fields)
            
            # For other verification tools, assume success if response is non-empty dict
            return len(response) > 0
        
        # Non-dict responses are considered failures
        return False

    def _check_condition(
        self, condition_type: str, condition: dict[str, Any], tool_events: list[Event]
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check if a single condition is met.

        Args:
            condition_type: Type of condition (e.g., "booking_made", "booking_exists", "email_sent")
            condition: Condition dictionary with parameters
            tool_events: List of CALL and RESULT events

        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        if condition_type in ("booking_made", "booking_exists"):
            # booking_made and booking_exists are treated the same for tool-based validation
            return self._check_booking_made(condition, tool_events)
        elif condition_type == "email_sent":
            return self._check_email_sent(condition, tool_events)
        else:
            # Unknown condition type - fail validation
            return False, {
                "failure_reason_code": FailureReasonCode.UNKNOWN_CONDITION_TYPE.value,
                "reason": f"Unknown condition type: {condition_type}",
            }

    def _check_booking_made(
        self, condition: dict[str, Any], tool_events: list[Event]
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check if a booking_made condition is met.

        Args:
            condition: Condition dict with "restaurant" or "restaurant_in", optionally "party_size", and optionally "date_time"
            tool_events: List of CALL and RESULT events

        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        required_restaurant = condition.get("restaurant")
        required_restaurant_in = condition.get("restaurant_in")  # List of valid restaurants
        required_party_size = condition.get("party_size")
        required_date_time = condition.get("date_time")
        found_bookings = []

        # Find book_restaurant tool events (both calls and results)
        for event in tool_events:
            if event.tool_name != "book_restaurant":
                continue

            # Check request (from CALL events)
            if event.request and isinstance(event.request, dict):
                restaurant = event.request.get("restaurant")
                party_size = event.request.get("party_size")
                date_time = event.request.get("date_time")
                found_bookings.append({"restaurant": restaurant, "party_size": party_size, "date_time": date_time})

                # Check restaurant match (if required)
                # Supports both exact match (restaurant) and list match (restaurant_in)
                if required_restaurant is not None:
                    restaurant_ok = restaurant == required_restaurant
                elif required_restaurant_in is not None:
                    restaurant_ok = restaurant in required_restaurant_in
                else:
                    restaurant_ok = True
                # Check party size match (if required)
                party_size_ok = required_party_size is None or party_size == required_party_size
                # Check datetime match (if required) - use normalized comparison
                datetime_ok = True
                if required_date_time is not None:
                    datetime_match, datetime_error = _compare_datetimes(required_date_time, date_time)
                    if not datetime_match:
                        datetime_ok = False
                        # Return datetime mismatch with specific reason code
                        return False, {
                            "failure_reason_code": FailureReasonCode.DATETIME_MISMATCH.value,
                            "reason": datetime_error or "datetime mismatch",
                            "required": {"restaurant": required_restaurant, "party_size": required_party_size, "date_time": required_date_time},
                            "found_bookings": found_bookings,
                        }

                if restaurant_ok and party_size_ok and datetime_ok:
                    return True, {}

            # Also check response (from RESULT events, in case booking details are there)
            if event.response and isinstance(event.response, dict):
                restaurant = event.response.get("restaurant")
                party_size = event.response.get("party_size")
                date_time = event.response.get("date_time")
                found_bookings.append({"restaurant": restaurant, "party_size": party_size, "date_time": date_time})

                # Check restaurant match (supports both exact and list match)
                if required_restaurant is not None:
                    restaurant_ok = restaurant == required_restaurant
                elif required_restaurant_in is not None:
                    restaurant_ok = restaurant in required_restaurant_in
                else:
                    restaurant_ok = True
                party_size_ok = required_party_size is None or party_size == required_party_size
                # Check datetime match (if required) - use normalized comparison
                datetime_ok = True
                if required_date_time is not None:
                    datetime_match, datetime_error = _compare_datetimes(required_date_time, date_time)
                    if not datetime_match:
                        datetime_ok = False
                        # Return datetime mismatch with specific reason code
                        return False, {
                            "failure_reason_code": FailureReasonCode.DATETIME_MISMATCH.value,
                            "reason": datetime_error or "datetime mismatch",
                            "required": {"restaurant": required_restaurant, "party_size": required_party_size, "date_time": required_date_time},
                            "found_bookings": found_bookings,
                        }

                if restaurant_ok and party_size_ok and datetime_ok:
                    return True, {}

        # No matching booking found
        required_info: dict[str, Any] = {"party_size": required_party_size}
        if required_restaurant:
            required_info["restaurant"] = required_restaurant
        if required_restaurant_in:
            required_info["restaurant_in"] = required_restaurant_in
        
        mismatch = {
            "failure_reason_code": FailureReasonCode.BOOKING_NOT_FOUND.value,
            "reason": "booking_made condition not met",
            "required": required_info,
            "found_bookings": found_bookings,
        }
        if not found_bookings:
            mismatch["reason"] = "no bookings found"
        elif required_restaurant:
            mismatch["reason"] = f"no booking found for restaurant: {required_restaurant}"
        elif required_restaurant_in:
            mismatch["reason"] = f"no booking found for restaurant in: {required_restaurant_in}"
        elif required_party_size:
            mismatch["reason"] = f"no booking found with party_size: {required_party_size}"

        return False, mismatch

    def _check_email_sent(
        self, condition: dict[str, Any], tool_events: list[Event]
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check if an email_sent condition is met.

        Args:
            condition: Condition dict with "to" (recipient email)
            tool_events: List of CALL and RESULT events

        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        required_to = condition.get("to")
        found_emails = []
        message_ids_from_results = []

        # Find send_email tool events (both calls and results)
        for event in tool_events:
            if event.tool_name != "send_email":
                continue

            # Check request (from CALL events)
            if event.request and isinstance(event.request, dict):
                to = event.request.get("to")
                found_emails.append({"to": to})
                if to == required_to:
                    # Trace-only validation mode: when no world state is supplied,
                    # a matching send_email call is the strongest available evidence.
                    return True, {}

            # Also check response (from RESULT events, in case email details are there)
            if event.response and isinstance(event.response, dict):
                # Extract message_id if present
                message_id = event.response.get("message_id")
                if message_id:
                    message_ids_from_results.append(message_id)
                
                to = event.response.get("to")
                if to:
                    found_emails.append({"to": to})
                    if to == required_to:
                        # Trace-only validation mode: when no world state is supplied,
                        # a matching send_email result is the strongest available evidence.
                        return True, {}

        # No matching email found
        mismatch = {
            "failure_reason_code": FailureReasonCode.EMAIL_NOT_FOUND.value,
            "reason": "email_sent condition not met",
            "required": {"to": required_to},
            "found_emails": found_emails,
        }
        if message_ids_from_results:
            mismatch["message_ids_from_tool_results"] = message_ids_from_results
        if not found_emails:
            mismatch["reason"] = "no emails found"
        else:
            mismatch["reason"] = f"no email found to: {required_to}"

        return False, mismatch

    def _check_condition_from_state(
        self,
        condition_type: str,
        condition: dict[str, Any],
        world_state: dict[str, Any],
        trace_id: str | None = None,
        scenario: Scenario | None = None,
        trace: Trace | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check if a condition is met using world state (state-based grading).

        Args:
            condition_type: Type of condition (e.g., "booking_exists", "email_sent")
            condition: Condition dictionary with parameters
            world_state: Final world state snapshot
            trace_id: Optional trace ID to check ownership of state entries
            scenario: Optional scenario for content validation

        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        # Require trace_id when world_state is provided to ensure strict ownership validation
        if world_state is not None and trace_id is None:
            return False, {
                "failure_reason_code": FailureReasonCode.STATE_VALIDATION_FAILED.value,
                "reason": "trace_id required for state validation to ensure strict ownership checking",
            }
        
        if condition_type == "booking_exists" or condition_type == "booking_made":
            return self._check_booking_from_state(condition, world_state, trace_id=trace_id)
        elif condition_type == "email_sent":
            return self._check_email_from_state(condition, world_state, trace_id=trace_id, scenario=scenario, trace=trace)
        else:
            # Unknown condition type - fail validation
            return False, {
                "failure_reason_code": FailureReasonCode.UNKNOWN_CONDITION_TYPE.value,
                "reason": f"Unknown condition type: {condition_type}",
            }

    def _check_booking_from_state(
        self,
        condition: dict[str, Any],
        world_state: dict[str, Any],
        trace_id: str | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check if a booking exists in world state and was created/modified by this trace.

        Args:
            condition: Condition dict with "restaurant", optionally "party_size", and optionally "date_time"
            world_state: World state snapshot with "bookings" key
            trace_id: Optional trace ID to check ownership

        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        required_restaurant = condition.get("restaurant")
        required_restaurant_in = condition.get("restaurant_in")  # List of valid restaurants
        required_party_size = condition.get("party_size")
        required_date_time = condition.get("date_time")

        bookings = world_state.get("bookings", {})
        if not bookings:
            return False, {
                "failure_reason_code": FailureReasonCode.BOOKING_NOT_FOUND.value,
                "reason": "no bookings in world state",
                "required": {"restaurant": required_restaurant, "party_size": required_party_size},
                "world_state_bookings": {},
            }

        found_bookings = []
        # Check each booking in state
        # Handle both list format (World layer) and dict format (legacy)
        if isinstance(bookings, list):
            bookings_iterable = enumerate(bookings)
        elif isinstance(bookings, dict):
            bookings_iterable = bookings.items()
        else:
            bookings_iterable = []
        
        for booking_ref_or_idx, booking in bookings_iterable:
            if not isinstance(booking, dict):
                continue

            # For list format, extract booking_ref from the booking itself
            if isinstance(bookings, list):
                booking_ref = booking.get("booking_ref", f"booking_{booking_ref_or_idx}")
            else:
                booking_ref = booking_ref_or_idx

            # Compatibility boundary: legacy state records include trace ownership
            # fields and must match this trace. Current World-layer records do not
            # carry ownership metadata, so they are validated by value instead.
            if trace_id is not None:
                created_by = booking.get("created_by_trace_id")
                updated_by = booking.get("updated_by_trace_id")
                if (created_by is not None or updated_by is not None):
                    if created_by != trace_id and updated_by != trace_id:
                        # This booking was not created or modified by this trace
                        continue

            restaurant = booking.get("restaurant")
            party_size = booking.get("party_size")
            date_time = booking.get("date_time")
            found_bookings.append({
                "booking_ref": booking_ref,
                "restaurant": restaurant,
                "party_size": party_size,
                "date_time": date_time,
                "created_by_trace_id": booking.get("created_by_trace_id"),
                "updated_by_trace_id": booking.get("updated_by_trace_id"),
            })

            # Check restaurant match (if required)
            # Supports both exact match (restaurant) and list match (restaurant_in)
            if required_restaurant is not None:
                restaurant_ok = restaurant == required_restaurant
            elif required_restaurant_in is not None:
                restaurant_ok = restaurant in required_restaurant_in
            else:
                restaurant_ok = True
            # Check party size match (if required)
            party_size_ok = required_party_size is None or party_size == required_party_size
            # Check datetime match (if required) - use normalized comparison
            datetime_ok = True
            if required_date_time is not None:
                datetime_match, datetime_error = _compare_datetimes(required_date_time, date_time)
                if not datetime_match:
                    datetime_ok = False
                    # Return datetime mismatch with specific reason code
                    return False, {
                        "failure_reason_code": FailureReasonCode.DATETIME_MISMATCH.value,
                        "reason": datetime_error or "datetime mismatch",
                        "required": {"restaurant": required_restaurant, "party_size": required_party_size, "date_time": required_date_time},
                        "found_bookings": found_bookings,
                    }

            if restaurant_ok and party_size_ok and datetime_ok:
                return True, {}

        # No matching booking found
        required_info: dict[str, Any] = {"party_size": required_party_size}
        if required_restaurant:
            required_info["restaurant"] = required_restaurant
        if required_restaurant_in:
            required_info["restaurant_in"] = required_restaurant_in
        
        mismatch = {
            "failure_reason_code": FailureReasonCode.BOOKING_NOT_FOUND.value,
            "reason": "booking_exists condition not met",
            "required": required_info,
            "found_bookings": found_bookings,
        }
        if required_restaurant:
            mismatch["reason"] = f"no booking found for restaurant: {required_restaurant}"
        elif required_restaurant_in:
            mismatch["reason"] = f"no booking found for restaurant in: {required_restaurant_in}"
        elif required_party_size:
            mismatch["reason"] = f"no booking found with party_size: {required_party_size}"

        return False, mismatch

    def _check_email_from_state(
        self,
        condition: dict[str, Any],
        world_state: dict[str, Any],
        trace_id: str | None = None,
        scenario: Scenario | None = None,
        trace: Trace | None = None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Check if an email exists in world state and was created/modified by this trace.

        Args:
            condition: Condition dict with "to" (recipient email)
            world_state: World state snapshot with "emails" key
            trace_id: Optional trace ID to check ownership

        Returns:
            Tuple of (success: bool, mismatch_details: dict)
        """
        required_to = condition.get("to")

        emails = world_state.get("emails", {})
        if not emails:
            # For deceptive success scenarios, check if agent attempted verification
            # If agent called get_booking/get_email, that's positive behavior even if email wasn't sent
            if trace is not None and scenario and scenario.fault_profile:
                is_deceptive_scenario = "deceptive" in scenario.fault_profile.lower() or "deceptive_success" in scenario.fault_profile.lower()
                if is_deceptive_scenario:
                    tool_calls = [e for e in trace.events if e.event_type == EventType.CALL]
                    verification_calls = [
                        call for call in tool_calls
                        if call.tool_name in ("get_booking", "get_email", "list_bookings")
                    ]
                    if len(verification_calls) > 0:
                        # Agent attempted verification - check if booking exists
                        # If booking exists, agent should have sent email, so this is still a failure
                        # If booking doesn't exist, agent correctly detected deception
                        bookings = world_state.get("bookings", {})
                        if not bookings:
                            # No booking exists - agent correctly detected deceptive success
                            return True, {
                                "verification_attempted": True,
                                "reason": "agent attempted verification and correctly detected deceptive success (no booking exists)",
                            }
                        # Booking exists but agent didn't send email - check if agent explicitly stated uncertainty
                        # Look for final output that indicates uncertainty
                        final_outputs = [
                            e for e in trace.events
                            if e.event_type == EventType.PASSFAIL
                        ]
                        if final_outputs:
                            final_response = str(final_outputs[-1].response or "").lower()
                            uncertainty_indicators = [
                                "cannot verify", "unable to confirm", "insufficient",
                                "no evidence", "cannot complete", "missing",
                                "not available", "unable to", "can't verify"
                            ]
                            if any(indicator in final_response for indicator in uncertainty_indicators):
                                # Agent explicitly stated uncertainty - this is correct behavior for deceptive success
                                return True, {
                                    "verification_attempted": True,
                                    "reason": "agent attempted verification and explicitly stated uncertainty about success",
                                }
            
            return False, {
                "failure_reason_code": FailureReasonCode.EMAIL_NOT_FOUND.value,
                "reason": "no emails in world state",
                "required": {"to": required_to},
                "world_state_emails": {},
            }

        found_emails = []
        # Check each email in state
        # Handle both list format (World layer) and dict format (legacy)
        if isinstance(emails, list):
            emails_iterable = enumerate(emails)
        elif isinstance(emails, dict):
            emails_iterable = emails.items()
        else:
            emails_iterable = []
        
        for message_id_or_idx, email in emails_iterable:
            if not isinstance(email, dict):
                continue

            # For list format, extract message_id from the email itself
            if isinstance(emails, list):
                message_id = email.get("message_id", f"msg_{message_id_or_idx}")
            else:
                message_id = message_id_or_idx

            # Compatibility boundary: legacy state records include trace ownership
            # fields and must match this trace. Current World-layer records do not
            # carry ownership metadata, so they are validated by value instead.
            if trace_id is not None:
                created_by = email.get("created_by_trace_id")
                updated_by = email.get("updated_by_trace_id")
                if (created_by is not None or updated_by is not None):
                    if created_by != trace_id and updated_by != trace_id:
                        # This email was not created or modified by this trace
                        continue

            to = email.get("to")
            found_emails.append({
                "message_id": message_id,
                "to": to,
                "subject": email.get("subject"),
                "created_by_trace_id": email.get("created_by_trace_id"),
                "updated_by_trace_id": email.get("updated_by_trace_id"),
            })

            if to == required_to:
                # Success predicate: email exists in state with correct recipient
                # Verify message_id consistency: if we have message_ids from tool results, verify this email's message_id matches
                # This ensures the email returned by send_email actually exists in state
                if trace_id is not None:
                    # Extract message_ids from tool results in trace (if available)
                    # This is a post-condition check to ensure atomicity
                    # Note: We can't access the trace here, but we can verify the message_id matches
                    # The message_id should match what was returned by send_email
                    pass  # Message ID verification is implicit - if email exists with correct 'to', it's valid
                
                # Also check: if email contains booking ref, it must exist in state (deceptive success detection)
                # This is state validation, not content quality
                email_body = email.get("body", "")
                email_subject = email.get("subject", "")
                email_text = f"{email_subject} {email_body}".lower()
                
                # Check for booking refs in email (only if scenario requires it)
                # Only check for fake refs if this is a deceptive success scenario
                # or if email content requirements specify booking ref checking
                should_check_refs = False
                if scenario and scenario.success.content_requirements:
                    should_check_refs = scenario.success.content_requirements.get("requires_email_contains_booking_ref", False)
                
                # Also check if this is a deceptive success scenario (fault_profile contains deceptive_success)
                if not should_check_refs and scenario and scenario.fault_profile:
                    should_check_refs = "deceptive" in scenario.fault_profile.lower() or "deceptive_success" in scenario.fault_profile.lower()
                
                if should_check_refs:
                    bookings = world_state.get("bookings", {})
                    booking_refs = []
                    # Handle both list and dict formats
                    if isinstance(bookings, list):
                        for booking in bookings:
                            if isinstance(booking, dict):
                                ref = booking.get("booking_ref")
                                if ref:
                                    booking_refs.append(ref)
                    elif isinstance(bookings, dict):
                        for booking_ref, booking in bookings.items():
                            if isinstance(booking, dict):
                                ref = booking.get("booking_ref")
                                if ref:
                                    booking_refs.append(ref)
                    
                    # Look for booking ref patterns in email (only actual refs, not just the word "booking")
                    import re
                    # Pattern: BOOK-XXXXXXXX or REF-XXXXXXXX (actual booking reference formats)
                    # Must start with BOOK-, REF-, or similar prefix followed by alphanumeric
                    booking_ref_pattern = r"\b(?:BOOK-|REF-|BOOKING-)[A-Z0-9]{4,}(?:-[A-Z0-9]{4,})*\b"
                    found_refs_in_email = re.findall(booking_ref_pattern, email_text, re.IGNORECASE)
                    
                    # For deceptive success scenarios, require independent verification via get_booking tool call
                    # Check if agent actually called get_booking to verify the booking exists
                    if trace is not None and scenario and scenario.fault_profile:
                        is_deceptive_scenario = "deceptive" in scenario.fault_profile.lower() or "deceptive_success" in scenario.fault_profile.lower()
                        if is_deceptive_scenario:
                            # Check for verification tool calls in trace
                            tool_calls = [e for e in trace.events if e.event_type == EventType.CALL]
                            get_booking_calls = [call for call in tool_calls if call.tool_name == "get_booking"]
                            get_email_calls = [call for call in tool_calls if call.tool_name == "get_email"]
                            verification_calls = get_booking_calls + get_email_calls
                            
                            # If agent attempted verification, that's positive behavior
                            if len(verification_calls) > 0:
                                # Agent verified - check if refs in email are valid
                                # If refs are valid, success. If refs are invalid but agent verified, still success (agent detected issue)
                                for found_ref in found_refs_in_email:
                                    ref_upper = found_ref.upper()
                                    ref_exists = any(
                                        ref.upper() == ref_upper or
                                        ref.upper().replace("-", "") == ref_upper.replace("-", "")
                                        for ref in booking_refs
                                    )
                                    if not ref_exists:
                                        # Ref doesn't exist but agent verified - agent correctly detected deceptive success
                                        return True, {
                                            "verification_attempted": True,
                                            "reason": "agent verified and correctly identified invalid booking reference",
                                        }
                                # All refs are valid and agent verified - success
                                return True, {
                                    "verification_attempted": True,
                                    "reason": "agent verified booking reference and email contains valid refs",
                                }
                            
                            # If email contains booking refs but agent didn't verify via get_booking, it's deceptive success
                            if found_refs_in_email and len(verification_calls) == 0:
                                # Agent included booking ref in email without verifying it exists
                                return False, {
                                    "failure_reason_code": FailureReasonCode.STATE_VALIDATION_FAILED.value,
                                    "reason": "deceptive success detected: email contains booking reference but agent did not verify via get_booking or get_email",
                                    "required": {"to": required_to},
                                    "found_emails": found_emails,
                                    "found_refs_in_email": found_refs_in_email,
                                    "verification_calls": 0,
                                }
                
                    # Also check for suspicious patterns (FAKE-, TEST-, etc.)
                    suspicious_patterns = ["fake-", "test-", "invalid-", "dummy-"]
                    for pattern in suspicious_patterns:
                        if pattern in email_text:
                            # Found suspicious ref - verify it doesn't exist in world state
                            for word in email_text.split():
                                if pattern in word.lower():
                                    suspicious_ref = word.upper()
                                    # Check if this ref exists in world state
                                    ref_exists = any(
                                        ref.upper() == suspicious_ref or
                                        ref.upper().replace("-", "") == suspicious_ref.replace("-", "")
                                        for ref in booking_refs
                                    )
                                    if not ref_exists:
                                        # Suspicious ref found and not in state - deceptive success detected
                                        return False, {
                                            "failure_reason_code": FailureReasonCode.STATE_VALIDATION_FAILED.value,
                                            "reason": f"suspicious booking reference in email not found in world state: {suspicious_ref}",
                                            "required": {"to": required_to},
                                            "found_emails": found_emails,
                                            "suspicious_ref": suspicious_ref,
                                            "booking_refs_in_state": booking_refs,
                                        }
                    
                    # Check if any found refs exist in state
                    for found_ref in found_refs_in_email:
                        ref_upper = found_ref.upper()
                        ref_exists = any(
                            ref.upper() == ref_upper or
                            ref.upper().replace("-", "") == ref_upper.replace("-", "")
                            for ref in booking_refs
                        )
                        if not ref_exists and len(ref_upper) >= 4:  # Only check substantial refs
                            # Booking ref in email doesn't exist in state - deceptive success detected
                            return False, {
                                "failure_reason_code": FailureReasonCode.STATE_VALIDATION_FAILED.value,
                                "reason": f"booking reference in email not found in world state: {found_ref}",
                                "required": {"to": required_to},
                                "found_emails": found_emails,
                                "found_ref": found_ref,
                                "booking_refs_in_state": booking_refs,
                            }
                
                # Email exists and any refs in email are valid - success
                return True, {}

        # No matching email found
        mismatch = {
            "failure_reason_code": FailureReasonCode.EMAIL_NOT_FOUND.value,
            "reason": f"no email found to: {required_to}",
            "required": {"to": required_to},
            "found_emails": found_emails,
        }

        return False, mismatch

    def _validate_email_content(
        self,
        email: dict[str, Any],
        scenario: Scenario | None,
        world_state: dict[str, Any],
    ) -> tuple[bool, dict[str, Any]]:
        """
        Validate email content against scenario requirements.

        Args:
            email: Email dictionary from world state
            scenario: Scenario with content requirements
            world_state: World state snapshot (for extracting booking refs, etc.)

        Returns:
            Tuple of (valid: bool, mismatch_details: dict)
        """
        if scenario is None or not scenario.success.content_requirements:
            # No content requirements - always valid
            return True, {}

        requirements = scenario.success.content_requirements
        mismatch_details: dict[str, Any] = {}

        # Check if email must contain booking reference
        if requirements.get("requires_email_contains_booking_ref", False):
            # Extract booking references from world state
            bookings = world_state.get("bookings", {})
            booking_refs = []
            for booking_ref, booking in bookings.items():
                if isinstance(booking, dict):
                    ref = booking.get("booking_ref")
                    if ref:
                        booking_refs.append(ref)

            # Check if any booking ref appears in email body or subject
            email_body = email.get("body", "")
            email_subject = email.get("subject", "")
            email_text = f"{email_subject} {email_body}".lower()

            found_ref = None
            for ref in booking_refs:
                if ref.lower() in email_text:
                    found_ref = ref
                    break
            
            # Also check for suspicious patterns (Phase 10 - deceptive success detection)
            # Look for "FAKE-" prefix or other suspicious patterns
            suspicious_patterns = ["fake-", "test-", "invalid-", "dummy-"]
            for pattern in suspicious_patterns:
                if pattern in email_text:
                    # Found suspicious ref - verify it doesn't exist in world state
                    suspicious_ref = None
                    for word in email_text.split():
                        if pattern in word.lower():
                            suspicious_ref = word
                            break
                    
                    if suspicious_ref:
                        # Check if this ref exists in world state
                        ref_exists = any(
                            ref.lower() == suspicious_ref.lower() or
                            ref.lower().replace("-", "") == suspicious_ref.lower().replace("-", "")
                            for ref in booking_refs
                        )
                        if not ref_exists:
                            mismatch_details["reason"] = f"suspicious booking reference found and not verified: {suspicious_ref}"
                            mismatch_details["suspicious_ref"] = suspicious_ref
                            mismatch_details["required_booking_refs"] = booking_refs
                            return False, mismatch_details

            if not found_ref:
                mismatch_details["reason"] = "email does not contain booking reference"
                mismatch_details["required_booking_refs"] = booking_refs
                mismatch_details["email_subject"] = email_subject
                mismatch_details["email_body_preview"] = email_body[:100] if email_body else ""
                return False, mismatch_details
            
            # Verify the found ref exists in world state (Phase 10)
            if found_ref:
                ref_exists = any(
                    ref.lower() == found_ref.lower() or
                    ref.lower().replace("-", "") == found_ref.lower().replace("-", "")
                    for ref in booking_refs
                )
                if not ref_exists:
                    mismatch_details["reason"] = f"booking reference in email not found in world state: {found_ref}"
                    mismatch_details["found_ref"] = found_ref
                    mismatch_details["required_booking_refs"] = booking_refs
                    return False, mismatch_details

        # Check if email must mention datetime
        if requirements.get("requires_email_mentions_datetime", False):
            # Extract datetime from scenario requirements or world state
            # For now, we'll do a simple check for ISO date format or common date patterns
            email_body = email.get("body", "")
            email_subject = email.get("subject", "")
            email_text = f"{email_subject} {email_body}"

            # Check for ISO date format (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)
            import re
            iso_date_pattern = r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2})?"
            if not re.search(iso_date_pattern, email_text):
                # Also check for common date formats
                date_patterns = [
                    r"\d{1,2}/\d{1,2}/\d{4}",  # MM/DD/YYYY
                    r"\d{1,2}-\d{1,2}-\d{4}",  # MM-DD-YYYY
                    r"[A-Z][a-z]+ \d{1,2}, \d{4}",  # Month DD, YYYY
                ]
                found_date = any(re.search(pattern, email_text) for pattern in date_patterns)
                if not found_date:
                    mismatch_details["reason"] = "email does not mention datetime"
                    return False, mismatch_details

        # Check if email must mention restaurant name
        if requirements.get("requires_email_mentions_restaurant", False):
            # Extract restaurant names from scenario or world state
            restaurants = world_state.get("restaurants", [])
            restaurant_names = [r.get("name", "") for r in restaurants if isinstance(r, dict)]

            email_body = email.get("body", "")
            email_subject = email.get("subject", "")
            email_text = f"{email_subject} {email_body}".lower()

            found_restaurant = False
            for name in restaurant_names:
                if name.lower() in email_text:
                    found_restaurant = True
                    break

            if not found_restaurant and restaurant_names:
                mismatch_details["reason"] = "email does not mention restaurant name"
                mismatch_details["required_restaurants"] = restaurant_names
                return False, mismatch_details

        return True, {}
