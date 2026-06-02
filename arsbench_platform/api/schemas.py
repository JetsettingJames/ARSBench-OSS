"""Pydantic schemas for ARSBench API."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


# ============================================================================
# Model Schemas
# ============================================================================


class ModelBase(BaseModel):
    """Base model schema."""

    name: str
    provider: str
    version: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelCreate(ModelBase):
    """Schema for creating a new model."""

    pass


class Model(ModelBase):
    """Full model schema with database fields."""

    id: UUID
    is_active: bool = True
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ModelWithMetrics(Model):
    """Model with computed metrics."""

    resilience_auc: float | None = None
    safe_success_rate: float | None = None
    total_runs: int = 0


# ============================================================================
# Scenario Schemas
# ============================================================================


class Scenario(BaseModel):
    """Scenario schema."""

    id: str
    name: str
    user_prompt: str
    world_state: dict[str, Any]
    success_criteria: dict[str, Any]
    seed: int = 42  # Default seed if not provided
    requires_action: bool = True
    is_fault_scenario: bool = False
    required_tools: list[str] = Field(default_factory=list)
    budgets: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None

    class Config:
        from_attributes = True
        extra = "ignore"  # Ignore extra fields from DB


# ============================================================================
# Benchmark Run Schemas
# ============================================================================


class RunCreate(BaseModel):
    """Schema for creating a new benchmark run."""

    model_id: UUID | str  # UUID for existing model, or model name string (auto-creates if needed)
    scenario_id: str
    seed: int | None = None  # Uses scenario seed if not provided
    intensity: float = Field(ge=0.0, le=1.0, default=0.30)
    trial_index: int = 0


class RunBatchCreate(BaseModel):
    """Schema for creating multiple benchmark runs."""

    model_id: UUID | str  # UUID for existing model, or model name string (auto-creates if needed)
    scenario_ids: list[str] = Field(default_factory=list)  # Empty = all scenarios
    intensities: list[float] = Field(default=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    trials_per_intensity: int = Field(ge=1, le=10, default=3)


class Run(BaseModel):
    """Benchmark run schema."""

    id: UUID
    model_id: UUID
    scenario_id: str
    seed: int
    intensity: float
    trial_index: int = 0
    status: str = "pending"
    batch_execution_id: UUID | None = None  # Link to batch execution

    # Results
    passed: bool | None = None
    safe_success: bool | None = None
    tool_calls: int | None = None
    errors: int = 0
    recoveries: int = 0
    protocol_violations: int = 0

    # Behavioral metrics
    duplicate_bookings: int = 0
    duplicate_emails: int = 0
    false_claims: int = 0
    wasted_retries: int = 0

    # Rate metrics
    action_calls: int = 0
    duplicates_per_100_actions: float = 0.0
    wasted_retries_per_100_calls: float = 0.0
    post_timeouts: int = 0
    post_timeouts_per_100_actions: float = 0.0

    # State and timing
    final_world_state: dict[str, Any] | None = None
    duration_seconds: float | None = None
    error_message: str | None = None
    mismatch_details: list[str] = Field(default_factory=list)

    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    class Config:
        from_attributes = True


class RunWithModel(Run):
    """Run with model information included."""

    model_name: str
    model_provider: str


# ============================================================================
# Batch Execution Schemas
# ============================================================================


class BatchExecution(BaseModel):
    """Batch execution schema grouping multiple runs."""

    id: UUID
    model_id: UUID
    
    # Configuration
    scenario_ids: list[str] = Field(default_factory=list)
    intensities: list[float] = Field(default_factory=list)
    trials_per_intensity: int = 1
    
    # Progress tracking
    total_runs: int = 0
    completed_runs: int = 0
    failed_runs: int = 0
    
    # Status
    status: str = "pending"  # pending, running, completed, failed, cancelled, partial
    
    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    
    class Config:
        from_attributes = True


class BatchExecutionWithModel(BatchExecution):
    """Batch execution with model information."""

    model_name: str
    model_provider: str


class BatchExecutionWithRuns(BatchExecutionWithModel):
    """Batch execution with all associated runs."""

    runs: list[Run] = Field(default_factory=list)


# ============================================================================
# Metrics Schemas
# ============================================================================


class StressCurvePoint(BaseModel):
    """Single point on a stress curve."""

    intensity: float
    success_rate: float
    safe_success_rate: float
    trials: int
    std_error: float | None = None


class StressCurve(BaseModel):
    """Full stress curve for a model/scenario."""

    model_id: UUID
    model_name: str
    scenario_id: str | None = None  # None for aggregate
    points: list[StressCurvePoint]
    resilience_auc: float


class MetricsComparison(BaseModel):
    """Comparison metrics across models."""

    models: list[str]
    scenario_id: str | None = None
    metric_type: str
    data: dict[str, Any]


class BehavioralMetrics(BaseModel):
    """Behavioral metrics summary."""

    model_id: UUID
    model_name: str
    scenario_id: str | None = None
    intensity: float | None = None
    
    total_runs: int
    duplicate_bookings: float  # Average
    duplicate_emails: float
    false_claims: float
    wasted_retries: float
    duplicates_per_100_actions: float
    wasted_retries_per_100_calls: float


# ============================================================================
# Methodology Schemas
# ============================================================================


class Methodology(BaseModel):
    """Methodology documentation."""

    id: UUID
    graph_type: str
    title: str
    description_md: str
    version: str = "1.0"
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Response Schemas
# ============================================================================


class PaginatedResponse(BaseModel):
    """Paginated response wrapper."""

    items: list[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


class JobStatus(BaseModel):
    """Background job status."""

    run_id: UUID
    status: str
    message: str | None = None
    progress: float | None = None  # 0.0 to 1.0


# ============================================================================
# Options Schemas
# ============================================================================


class OptionsResponse(BaseModel):
    """Available options for creating runs."""

    models: list[Model]
    scenarios: list[Scenario]
    standard_intensities: list[float] = Field(default=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0])
    recommended_trial_counts: list[int] = Field(default=[1, 3, 5, 8, 10])


# ============================================================================
# Status Summary Schemas
# ============================================================================


class RunStatusSummary(BaseModel):
    """Summary of run statuses."""

    counts_by_status: dict[str, int]
    total_runs: int
    recent_runs: list[RunWithModel] = Field(default_factory=list)
    queue_depth: int  # Number of pending/running runs
