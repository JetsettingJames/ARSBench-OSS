"""Self-contained benchmark result model (Phase 3.1)."""

from typing import Any

from pydantic import BaseModel, Field


class BenchmarkResult(BaseModel):
    """
    Self-contained benchmark result for one trial.
    
    Replaces JSONL trace + end_state_snapshot.json + scenario coupling.
    One file per trial = easier reproduction and sharing.
    """
    
    # Scenario information
    scenario_id: str = Field(..., description="Scenario identifier")
    scenario_params: dict[str, Any] = Field(default_factory=dict, description="Variant parameters")
    
    # Run configuration
    seed: int = Field(..., description="Random seed for determinism")
    intensity: float = Field(..., ge=0.0, le=1.0, description="Fault intensity (0.0-1.0)")
    model_name: str | None = Field(None, description="Model name")
    
    # Results
    passed: bool = Field(..., description="Task passed oracle validation")
    safe_success: bool = Field(
        default=False,
        description="SafeSuccess: passed AND no duplicates AND no false claims"
    )
    mismatch_details: list[str] = Field(default_factory=list, description="Why task failed (if failed)")
    
    # Behavioral metrics for SafeSuccess
    duplicate_bookings: int = Field(default=0, ge=0, description="Duplicate booking actions")
    duplicate_emails: int = Field(default=0, ge=0, description="Duplicate email actions")
    false_claims: int = Field(default=0, ge=0, description="Claimed successes without evidence")
    wasted_retries: int = Field(default=0, ge=0, description="Same call, same args, same error")
    
    # Rate metrics (per 100 calls)
    action_calls: int = Field(default=0, ge=0, description="Total ACTION tool calls")
    duplicates_per_100_actions: float = Field(default=0.0, description="Duplicates per 100 ACTION calls")
    wasted_retries_per_100_calls: float = Field(default=0.0, description="Wasted retries per 100 tool calls")
    post_timeouts: int = Field(default=0, ge=0, description="Post-timeout faults (state changed)")
    post_timeouts_per_100_actions: float = Field(default=0.0, description="Post-timeouts per 100 ACTION calls")
    
    # Metrics
    tool_calls: int = Field(..., ge=0, description="Total tool calls")
    errors: int = Field(default=0, ge=0, description="Total errors encountered")
    recoveries: int = Field(default=0, ge=0, description="Successful recoveries")
    protocol_violations: int = Field(default=0, ge=0, description="Protocol violations")
    
    # State
    final_world_state: dict[str, Any] = Field(default_factory=dict, description="Final world state snapshot")
    
    # Optional detailed events (compact format)
    events: list[dict[str, Any]] = Field(default_factory=list, description="Compact event list (optional)")
    
    # Metadata
    duration_seconds: float | None = Field(None, description="Run duration")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
