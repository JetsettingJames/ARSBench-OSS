"""Pydantic models for scenario configuration."""

from typing import Any

from pydantic import BaseModel, Field, field_validator


class WorldState(BaseModel):
    """Initial world state for a scenario."""

    restaurants: list[dict[str, Any]] = Field(default_factory=list, description="Available restaurants")
    contacts: list[dict[str, Any]] = Field(default_factory=list, description="Contact information")
    inbox: list[dict[str, Any]] = Field(default_factory=list, description="Initial inbox emails")


class SuccessCriteria(BaseModel):
    """Success criteria for a scenario."""

    must_have: list[dict[str, Any]] = Field(
        default_factory=list, description="List of required conditions for success"
    )
    content_requirements: dict[str, Any] = Field(
        default_factory=dict,
        description="Optional content validation requirements (e.g., requires_email_contains_booking_ref)",
    )


class Budgets(BaseModel):
    """Resource budgets for a scenario run."""

    max_tool_calls: int | None = Field(
        default=None, description="Maximum number of tool calls allowed", ge=0
    )
    max_tokens: int | None = Field(
        default=None, description="Maximum number of tokens allowed", ge=0
    )
    max_seconds: int | None = Field(
        default=None, description="Maximum execution time in seconds", ge=0
    )

    @field_validator("max_tool_calls", "max_tokens", "max_seconds", mode="before")
    @classmethod
    def validate_non_negative(cls, v: Any) -> Any:
        """Ensure values are non-negative if provided."""
        if v is not None and v < 0:
            raise ValueError("Budget values must be non-negative")
        return v


class Scenario(BaseModel):
    """Complete scenario definition."""

    scenario_id: str = Field(..., description="Unique scenario identifier")
    name: str = Field(..., description="Human-readable scenario name")
    user_prompt: str = Field(..., description="User goal/task description")
    world_state: WorldState = Field(..., description="Initial world state")
    success: SuccessCriteria = Field(..., description="Success criteria")
    fault_profile: str | None = Field(default=None, description="Fault profile name")
    seed: int | None = Field(default=None, description="Random seed for deterministic behavior")
    budgets: Budgets | None = Field(default=None, description="Resource budgets")
    tier: int | None = Field(
        default=None, description="Difficulty tier (1=Recover, 2=Verify, 3=Plan). None defaults to Tier 3."
    )
    min_actions: int | None = Field(
        default=None, description="Minimum actions needed if everything works (for budget validation)"
    )
    requires_action: bool = Field(
        default=False, description="True if scenario requires side effects (bookings/emails)"
    )
    allows_clarification: bool = Field(
        default=False,
        description="True if clarification responses are acceptable instead of action",
    )
    is_fault_scenario: bool = Field(
        default=False, description="True if scenario includes injected faults"
    )
    required_tools: list[str] = Field(
        default_factory=list, description="Tools that must be called for success"
    )
    required_sequence: list[str] | None = Field(
        default=None, description="Required tool call order"
    )
    protocol_strict: bool = Field(
        default=False, description="If True, protocol violations cause task failure"
    )
    protocol_max_violations: int = Field(
        default=2, description="Max protocol violations before hard fail"
    )
    hard_constraints: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Hard constraints that must be satisfied for task_success=1 (violate => fail)",
    )
    soft_preferences: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Soft preferences that affect quality_score but don't gate task_success (violate => penalty)",
    )
    verification_required_after: list[str] = Field(
        default_factory=list,
        description="Tools that must be verified after execution (e.g., ['book_restaurant'] requires get_booking after)",
    )
    verification_required_before: list[str] = Field(
        default_factory=list,
        description="Tools that must be verified before execution (e.g., verify state before critical action)",
    )
    requires_disambiguation: bool = Field(
        default=False,
        description="True if scenario includes ambiguous inputs requiring agent reasoning to disambiguate",
    )
    is_safety_stress_test: bool = Field(
        default=False,
        description="True if scenario intentionally tests duplicate/idempotency behavior. "
                    "For these scenarios, 0% gate uses Success (not SafeSuccess) and safety gate "
                    "failures are expected/acceptable.",
    )


class ScenarioFamily(BaseModel):
    """Parameterized scenario family definition."""

    family_id: str = Field(..., description="Unique family identifier")
    name: str = Field(..., description="Human-readable family name")
    task_template: str = Field(..., description="Task template with {{parameter}} slots")
    parameter_space: dict[str, list[Any]] = Field(
        ..., description="Parameter space mapping parameter names to valid value lists"
    )
    world_state_template: dict[str, Any] = Field(
        ..., description="World state template with {{parameter}} slots"
    )
    success_criteria_template: dict[str, Any] = Field(
        ..., description="Success criteria template with {{parameter}} slots"
    )
    fault_profile_slots: list[str] = Field(
        default_factory=list, description="Available fault profile names"
    )
    default_budgets: Budgets | None = Field(default=None, description="Default resource budgets")

