"""Simplified event schema - 5 event types only (Phase 3.2)."""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Simplified event type enumeration - ONLY 5 types."""
    
    CALL = "CALL"  # Tool invocation (tool name + args hash)
    RESULT = "RESULT"  # Tool response (ok/error + payload hash + fault metadata)
    STATE = "STATE"  # World state snapshot
    META = "META"  # Run metadata (scenario, seed, intensity, budgets)
    PASSFAIL = "PASSFAIL"  # Oracle verdict (pass/fail + mismatch details)


class Event(BaseModel):
    """Simplified event - compact representation."""
    
    # Core fields (all events)
    trace_id: str = Field(..., description="Unique trace identifier")
    event_id: str = Field(..., description="Unique event identifier")
    timestamp: datetime = Field(..., description="Event timestamp")
    event_type: EventType = Field(..., description="Event type")
    
    # CALL event fields
    tool_name: str | None = Field(None, description="Tool name (CALL events)")
    args_hash: str | None = Field(None, description="Hash of arguments (CALL events)")
    
    # RESULT event fields
    success: bool | None = Field(None, description="Success flag (RESULT events)")
    payload_hash: str | None = Field(None, description="Hash of response payload (RESULT events)")
    error: str | None = Field(None, description="Error type (RESULT events)")
    fault_injected: bool | None = Field(None, description="Fault was injected (RESULT events)")
    fault_type: str | None = Field(None, description="Type of injected fault (RESULT events)")
    
    # STATE event fields
    state_snapshot: dict[str, Any] | None = Field(None, description="World state snapshot (STATE events)")
    
    # META event fields
    scenario_id: str | None = Field(None, description="Scenario ID (META events)")
    seed: int | None = Field(None, description="Random seed (META events)")
    fault_intensity: float | None = Field(None, description="Fault intensity 0.0-1.0 (META events)")
    budgets: dict[str, Any] | None = Field(None, description="Resource budgets (META events)")
    model_name: str | None = Field(None, description="Model name (META events)")
    
    # PASSFAIL event fields
    passed: bool | None = Field(None, description="Task passed (PASSFAIL events)")
    mismatch_details: list[str] | None = Field(None, description="Why task failed (PASSFAIL events)")
    
    # Backward compatibility fields (deprecated - for validator compatibility)
    request: dict[str, Any] | None = Field(None, description="Tool request args (CALL events, deprecated)")
    response: dict[str, Any] | None = Field(None, description="Tool response (RESULT events, deprecated)")
    
    # Generic metadata
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class Trace(BaseModel):
    """A trace containing simplified events."""
    
    trace_id: str = Field(..., description="Unique trace identifier")
    events: list[Event] = Field(default_factory=list, description="All events in trace")
    
    def sorted_events(self) -> list[Event]:
        """Return events sorted by timestamp."""
        return sorted(self.events, key=lambda e: e.timestamp)
    
    def call_events(self) -> list[Event]:
        """Return all CALL events."""
        return [e for e in self.events if e.event_type == EventType.CALL]
    
    def result_events(self) -> list[Event]:
        """Return all RESULT events."""
        return [e for e in self.events if e.event_type == EventType.RESULT]
    
    def get_meta_event(self) -> Event | None:
        """Return META event if exists."""
        meta_events = [e for e in self.events if e.event_type == EventType.META]
        return meta_events[0] if meta_events else None
    
    def get_passfail_event(self) -> Event | None:
        """Return PASSFAIL event if exists."""
        pf_events = [e for e in self.events if e.event_type == EventType.PASSFAIL]
        return pf_events[0] if pf_events else None
