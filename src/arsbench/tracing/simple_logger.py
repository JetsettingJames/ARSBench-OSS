"""Simplified event logger for ARSBench (temporary adapter)."""

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from arsbench.tracing.events import Event, EventType


class EventLogger:
    """Simplified logger that writes events directly in the new 5-event schema."""
    
    def __init__(self, trace_id: str, output_path: Path):
        self.trace_id = trace_id
        self.output_path = Path(output_path)
        self.output_file = open(self.output_path, "w", encoding="utf-8")
        self.event_counter = 0
    
    def _generate_event_id(self) -> str:
        """Generate unique event ID."""
        self.event_counter += 1
        return f"evt_{self.event_counter:04d}"
    
    def _write_event(self, event: Event) -> None:
        """Write event to JSONL."""
        json_line = event.model_dump_json(exclude_none=True)
        self.output_file.write(json_line + "\n")
        self.output_file.flush()
    
    def _hash_data(self, data: Any) -> str:
        """Create hash of data for compact representation."""
        json_str = json.dumps(data, sort_keys=True, default=str)
        return hashlib.md5(json_str.encode()).hexdigest()[:12]
    
    def log_meta(self, scenario_id: str, seed: int, intensity: float, 
                 model_name: str, budgets: dict[str, Any] | None = None) -> None:
        """Log META event."""
        event = Event(
            trace_id=self.trace_id,
            event_id=self._generate_event_id(),
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.META,
            scenario_id=scenario_id,
            seed=seed,
            fault_intensity=intensity,
            model_name=model_name,
            budgets=budgets or {},
        )
        self._write_event(event)
    
    def log_tool_call(self, tool_name: str, args: dict[str, Any]) -> None:
        """Log CALL event."""
        event = Event(
            trace_id=self.trace_id,
            event_id=self._generate_event_id(),
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.CALL,
            tool_name=tool_name,
            args_hash=self._hash_data(args),
        )
        self._write_event(event)
    
    def log_tool_result(self, tool_name: str, result: dict[str, Any]) -> None:
        """Log RESULT event."""
        success = result.get("success", True)
        fault_injected = result.get("fault_injected", False)
        fault_type = result.get("fault_type")
        error = result.get("error")
        state_updated = result.get("state_updated", False)
        
        # Store full result in response field for backward compatibility and detailed analysis
        # This includes state_updated flag for post-timeout detection
        response_data = result.copy()
        
        event = Event(
            trace_id=self.trace_id,
            event_id=self._generate_event_id(),
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.RESULT,
            tool_name=tool_name,
            success=success,
            payload_hash=self._hash_data(result),
            error=error,
            fault_injected=fault_injected,
            fault_type=fault_type,
            response=response_data,  # Store full result for backward compat and state_updated detection
            metadata={"state_updated": state_updated} if state_updated else {},
        )
        self._write_event(event)
    
    def log_state(self, state: dict[str, Any]) -> None:
        """Log STATE event."""
        event = Event(
            trace_id=self.trace_id,
            event_id=self._generate_event_id(),
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.STATE,
            state_snapshot=state,
        )
        self._write_event(event)
    
    def log_passfail(self, passed: bool, mismatch_details: list[str] | None = None) -> None:
        """Log PASSFAIL event."""
        event = Event(
            trace_id=self.trace_id,
            event_id=self._generate_event_id(),
            timestamp=datetime.now(timezone.utc),
            event_type=EventType.PASSFAIL,
            passed=passed,
            mismatch_details=mismatch_details or [],
        )
        self._write_event(event)
    
    def close(self) -> None:
        """Close the output file."""
        if hasattr(self, 'output_file') and self.output_file:
            self.output_file.close()
