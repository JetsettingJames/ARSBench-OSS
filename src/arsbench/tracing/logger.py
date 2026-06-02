"""ARSBench event logger for capturing agent execution traces."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from arsbench.tracing.events import Event, EventType


class ARSBenchLogger:
    """Logger for ARSBench events that outputs JSONL format."""

    def __init__(
        self,
        trace_id: str,
        agent_name: str,
        output_path: Path,
        scenario_id: Optional[str] = None,
    ):
        """
        Initialize the ARSBench logger.

        Args:
            trace_id: Unique identifier for this trace
            agent_name: Name of the agent being logged
            output_path: Path to output JSONL file
            scenario_id: Optional scenario identifier
        """
        self.trace_id = trace_id
        self.agent_name = agent_name
        self.output_path = Path(output_path)
        self.scenario_id = scenario_id

        self.event_counter = 0
        self.step_index = 0
        self.current_parent_id: Optional[str] = None
        self.output_file = open(self.output_path, "w", encoding="utf-8")

    def _generate_event_id(self) -> str:
        """Generate a unique event ID."""
        self.event_counter += 1
        return f"evt_{self.event_counter:03d}"

    def _write_event(self, event: Event) -> None:
        """Write an event to the JSONL file."""
        event_dict = event.model_dump(mode="json", exclude_none=True)
        # Convert datetime to ISO 8601 string if not already a string
        if "timestamp" in event_dict and hasattr(event_dict["timestamp"], "isoformat"):
            event_dict["timestamp"] = event_dict["timestamp"].isoformat()
        json_line = json.dumps(event_dict, ensure_ascii=False)
        self.output_file.write(json_line + "\n")
        self.output_file.flush()

    def _is_fault_tool(self, tool_name: Optional[str]) -> bool:
        """Check if a tool name indicates a fault injection tool."""
        if not tool_name:
            return False
        fault_tools = [
            "flaky_customer_profile",
            "versioned_order_summary",
            "sometimes_times_out",
            "rate_limited_search",
            "streaming_interrupt_example",
            "flaky_stateful_kv_store",
        ]
        return tool_name in fault_tools

    def _extract_error_type(self, error: Exception) -> str:
        """Extract error type from exception."""
        error_msg = str(error)
        error_type = type(error).__name__

        # Map common error patterns to ARSBench error types
        if "RATE_LIMITED" in error_msg or "429" in error_msg:
            return "RATE_LIMITED"
        elif "TIMEOUT" in error_msg.upper() or "timeout" in error_msg.lower():
            return "TIMEOUT"
        elif "MALFORMED" in error_msg.upper() or "invalid json" in error_msg.lower():
            return "MALFORMED_RESPONSE"
        elif "SERIALISATION" in error_msg.upper() or "serialization" in error_msg.lower():
            return "SERIALISATION_ERROR"
        elif "STREAM_INTERRUPTED" in error_msg:
            return "STREAM_INTERRUPTED"
        elif "CONTEXT_LOSS" in error_msg:
            return "CONTEXT_LOSS"
        elif "STALE_VALUE" in error_msg:
            return "STALE_VALUE"
        elif "SCHEMA" in error_msg.upper():
            return "SCHEMA_VALIDATION"
        else:
            return error_type

    def log_run_start(
        self,
        runner: str,
        model: str,
        seed: Optional[int] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log a RUN_START event.

        Args:
            runner: Name of the runner
            model: Model name
            seed: Optional seed for deterministic runs
            metadata: Optional additional metadata

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        run_metadata = {
            "runner": runner,
            "model": model,
            **(metadata or {}),
        }
        if seed is not None:
            run_metadata["seed"] = seed

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=None,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.RUN_START,
            step_index=0,
            agent_name=self.agent_name,
            model_name=model,
            tool_name=None,
            request=None,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=run_metadata,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def log_run_end(
        self,
        success: bool,
        reason: Optional[str] = None,
        timings: Optional[dict[str, Any]] = None,
        counters: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log a RUN_END event.

        Args:
            success: Whether the run succeeded
            reason: Optional reason for success/failure
            timings: Optional timing information
            counters: Optional counter information

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        metadata = {}
        if timings:
            metadata.update(timings)
        if counters:
            metadata.update(counters)
        if reason:
            metadata["reason"] = reason

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.RUN_END,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response={"success": success},
            error_type=None,
            error_message=reason if not success else None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=metadata if metadata else None,
        )
        self._write_event(event)
        return event_id

    def log_system(
        self,
        action: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log a SYSTEM event.

        Args:
            action: Action description (e.g., "start", "abort")
            metadata: Optional metadata dictionary

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=None,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.SYSTEM,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata={"action": action, **(metadata or {})},
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def log_agent_message(
        self,
        content: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log an AGENT_MESSAGE event.

        Args:
            content: Agent message content
            metadata: Optional metadata (e.g., tool plans)

        Returns:
            Event ID
        """
        self.step_index += 1
        event_id = self._generate_event_id()
        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.AGENT_MESSAGE,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response=content,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=metadata,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def log_llm_call(
        self,
        model_name: str,
        request: dict[str, Any],
        response: dict[str, Any],
    ) -> str:
        """
        Log an LLM_CALL event.

        Args:
            model_name: Name of the LLM model
            request: Request payload (messages)
            response: Response payload

        Returns:
            Event ID
        """
        self.step_index += 1
        event_id = self._generate_event_id()
        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.LLM_CALL,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=model_name,
            tool_name=None,
            request=request,
            response=response,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=None,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def log_tool_call(
        self,
        tool_name: str,
        request: dict[str, Any],
        call_id: Optional[str] = None,
    ) -> str:
        """
        Log a TOOL_CALL event.

        Args:
            tool_name: Name of the tool being called
            request: Tool call request payload
            call_id: Optional call ID for tracking

        Returns:
            Event ID
        """
        self.step_index += 1
        event_id = self._generate_event_id()
        fault_injected = self._is_fault_tool(tool_name)
        metadata = {}
        if call_id:
            metadata["call_id"] = call_id

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.TOOL_CALL,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=tool_name,
            request=request,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=fault_injected,
            metadata=metadata if metadata else None,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def log_tool_result(
        self,
        tool_name: str,
        request: dict[str, Any],
        response: dict[str, Any] | str,
        call_id: Optional[str] = None,
        parse_status: Optional[str] = None,
        parse_error_message: Optional[str] = None,
    ) -> str:
        """
        Log a TOOL_RESULT event.

        Args:
            tool_name: Name of the tool
            request: Original tool call request
            response: Tool result response
            call_id: Optional call ID for tracking
            parse_status: Optional parse status ("ok", "parse_error", "schema_error")
            parse_error_message: Optional error message if parse/validation failed

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        fault_injected = self._is_fault_tool(tool_name)
        metadata = {}
        if call_id:
            metadata["call_id"] = call_id
        
        # Detect parse/validation status if not provided
        if parse_status is None:
            parse_status, parse_error_message = self._detect_parse_status(response)
        
        # Add parse/validation metadata
        if parse_status:
            metadata["parse_status"] = parse_status
        if parse_error_message:
            metadata["parse_error_message"] = parse_error_message
        if isinstance(response, str):
            metadata["is_malformed_json"] = parse_status in ("parse_error", "schema_error")

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.TOOL_RESULT,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=tool_name,
            request=request,
            response=response,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=fault_injected,
            metadata=metadata if metadata else None,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id
    
    def _detect_parse_status(self, response: dict[str, Any] | str) -> tuple[str | None, str | None]:
        """
        Detect parse and validation status of a tool response.
        
        Args:
            response: Tool response (can be dict, list, str, etc.)
            
        Returns:
            Tuple of (parse_status, parse_error_message)
            parse_status: "ok", "parse_error", "schema_error", or None if not applicable
            parse_error_message: Error message if parsing/validation failed
        """
        # If response is already a dict/list, it's already parsed
        if isinstance(response, dict):
            return "ok", None
        
        # If response is a string, try to parse as JSON
        if isinstance(response, str):
            try:
                parsed = json.loads(response)
                # Successfully parsed - check if it's a valid structure
                if isinstance(parsed, (dict, list)):
                    return "ok", None
                else:
                    # Parsed but not a dict/list (e.g., just a string or number)
                    return "ok", None
            except json.JSONDecodeError as e:
                # Parse error - malformed JSON
                return "parse_error", str(e)
            except Exception as e:
                # Other error during parsing
                return "parse_error", str(e)
        
        # Not a string and not a dict - assume it's fine (e.g., int, bool, None)
        return "ok", None

    def log_tool_error(
        self,
        tool_name: str,
        request: dict[str, Any],
        error: Exception,
        call_id: Optional[str] = None,
    ) -> str:
        """
        Log a TOOL_ERROR event.

        Args:
            tool_name: Name of the tool that failed
            request: Original tool call request
            error: Exception that occurred
            call_id: Optional call ID for tracking

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        fault_injected = self._is_fault_tool(tool_name)
        error_type = self._extract_error_type(error)
        metadata = {}
        if call_id:
            metadata["call_id"] = call_id

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.TOOL_ERROR,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=tool_name,
            request=request,
            response=None,
            error_type=error_type,
            error_message=str(error),
            scenario_id=self.scenario_id,
            fault_injected=fault_injected,
            metadata=metadata if metadata else None,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def log_fault_injected(
        self,
        fault_type: str,
        params: dict[str, Any],
        call_id: str,
        decision_details: Optional[dict[str, Any]] = None,
        fault_instance_id: Optional[str] = None,
    ) -> str:
        """
        Log a FAULT_INJECTED event.

        Args:
            fault_type: Type of fault injected
            params: Fault parameters
            call_id: ID of the call where fault was injected
            decision_details: Optional deterministic decision details
            fault_instance_id: Optional fault instance ID for deterministic tracking

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        metadata = {
            "fault_type": fault_type,
            "params": params,
            "call_id": call_id,
        }
        if decision_details:
            metadata["decision_details"] = decision_details
        if fault_instance_id:
            metadata["fault_instance_id"] = fault_instance_id

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.FAULT_INJECTED,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=True,
            metadata=metadata,
        )
        self._write_event(event)
        return event_id

    def log_retry(
        self,
        call_id: str,
        strategy: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log a RETRY event.

        Args:
            call_id: ID of the call being retried
            strategy: Retry strategy (e.g., "backoff", "repair", "re-ask")
            metadata: Optional additional metadata

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        retry_metadata = {
            "call_id": call_id,
            "strategy": strategy,
            **(metadata or {}),
        }

        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.RETRY,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=retry_metadata,
        )
        self._write_event(event)
        return event_id

    def log_recovery_episode_start(
        self,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log a RECOVERY_EPISODE_START event.

        Args:
            metadata: Optional metadata about the episode

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.RECOVERY_EPISODE_START,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response=None,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=metadata,
        )
        self._write_event(event)
        return event_id

    def log_recovery_episode_end(
        self,
        recovered: bool,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        Log a RECOVERY_EPISODE_END event.

        Args:
            recovered: Whether recovery was successful
            metadata: Optional metadata about the episode

        Returns:
            Event ID
        """
        event_id = self._generate_event_id()
        episode_metadata = {"recovered": recovered, **(metadata or {})}
        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.RECOVERY_EPISODE_END,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response={"recovered": recovered},
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=episode_metadata,
        )
        self._write_event(event)
        return event_id

    def log_final_output(
        self,
        response: str,
    ) -> str:
        """
        Log a FINAL_OUTPUT event.

        Args:
            response: Final output from the agent

        Returns:
            Event ID
        """
        self.step_index += 1
        event_id = self._generate_event_id()
        event = Event(
            trace_id=self.trace_id,
            event_id=event_id,
            parent_event_id=self.current_parent_id,
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.FINAL_OUTPUT,
            step_index=self.step_index,
            agent_name=self.agent_name,
            model_name=None,
            tool_name=None,
            request=None,
            response=response,
            error_type=None,
            error_message=None,
            scenario_id=self.scenario_id,
            fault_injected=False,
            metadata=None,
        )
        self._write_event(event)
        self.current_parent_id = event_id
        return event_id

    def close(self) -> None:
        """Close the output file."""
        if self.output_file:
            self.output_file.close()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

