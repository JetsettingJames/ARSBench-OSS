"""Failure simulator - simplified fault injection system with realistic fault models.

Phase 2: Real Resilience - adds FaultDecision model, decide() API, pre/post timeouts,
sticky outages, and variable rate limiting.

Phase 3: Deterministic fault injection using hash-based decisions for fair model comparisons.
"""

import hashlib
import random
from typing import Any, Literal

from pydantic import BaseModel, Field

from arsbench.world.tool_registry import ToolCategory


def _deterministic_hash(seed: int, scenario_id: str, trial: int, tool_name: str, call_index: int) -> float:
    """
    Compute a deterministic hash value in [0, 1) for fault injection decisions.
    
    This ensures that the same (seed, scenario, trial, tool, call_index) always
    produces the same fault decision, regardless of the model's tool-call pattern.
    
    Args:
        seed: Random seed for the run
        scenario_id: Scenario identifier
        trial: Trial number within the scenario
        tool_name: Name of the tool being called
        call_index: Index of this specific call within the episode
        
    Returns:
        Float in [0, 1) derived from hash
    """
    # Create a unique string for this specific call
    key = f"{seed}:{scenario_id}:{trial}:{tool_name}:{call_index}"
    
    # Hash it to get a deterministic value
    h = hashlib.sha256(key.encode()).hexdigest()
    
    # Convert first 8 hex chars to int, then normalize to [0, 1)
    hash_int = int(h[:8], 16)
    return hash_int / 0xFFFFFFFF


class FailureDecision(BaseModel):
    """
    Decision about what failure to simulate.
    
    This replaces the simple boolean return of should_inject_fault() with
    rich information about the failure, including timeout mode (pre/post).
    """
    
    fault_type: Literal["timeout", "rate_limit", "schema_drift"] = Field(
        ..., description="Type of fault to inject"
    )
    timeout_mode: Literal["pre", "post"] | None = Field(
        default=None,
        description="For timeout: 'pre' (no state change) or 'post' (state changed, response lost)"
    )
    retry_after_ms: int | None = Field(
        default=None,
        description="For rate_limit: milliseconds to wait before retry"
    )
    sticky_until: int | None = Field(
        default=None,
        description="Call index until which this fault persists (for sticky outages)"
    )
    state_updated: bool = Field(
        default=False,
        description="True if action was executed before fault (post-timeout scenario)"
    )
    drift_mode: str | None = Field(
        default=None,
        description="For schema_drift: mode of drift (rename_field, missing_field, etc.)"
    )


class FailureConfig(BaseModel):
    """Configuration for failure simulation."""
    
    intensity: float = Field(..., ge=0.0, le=1.0, description="Fault intensity (0.0 to 1.0)")
    seed: int | None = Field(default=None, description="Random seed for determinism")
    fault_types: list[str] = Field(
        default=["timeout", "rate_limit"],  # Default: core faults only (no schema_drift)
        description="Enabled fault types. Core: timeout, rate_limit. Experimental: schema_drift"
    )
    enable_bursts: bool = Field(default=False, description="Enable burst failures (3-5 clustered)")
    burst_size_range: tuple[int, int] = Field(default=(3, 5), description="Range for burst size")
    enable_correlation: bool = Field(default=False, description="Enable correlated failures across tools")
    enable_partial_success: bool = Field(default=False, description="DEPRECATED: Use post-timeout mode instead")
    
    # Sticky outage config
    enable_sticky_outage: bool = Field(default=False, description="Enable sticky outages (tool down for episode)")
    sticky_outage_probability: float = Field(default=0.1, description="Probability of sticky outage per episode")
    sticky_outage_tools: list[str] | None = Field(default=None, description="Tools that can have sticky outages")
    
    # Post-timeout probability for ACTION tools
    post_timeout_probability: float = Field(
        default=0.3,
        ge=0.0, le=1.0,
        description="For ACTION tool timeouts, probability of post-timeout (state changed but response lost)"
    )
    
    # Deterministic mode config
    use_deterministic_faults: bool = Field(
        default=True,
        description="Use hash-based deterministic fault injection (recommended for fair comparisons)"
    )
    scenario_id: str = Field(
        default="unknown",
        description="Scenario ID for deterministic hash (set by runner)"
    )
    trial: int = Field(
        default=0,
        description="Trial number for deterministic hash (set by runner)"
    )
    
    # Experimental features
    enable_schema_drift: bool = Field(
        default=False,
        description="EXPERIMENTAL: Enable schema drift faults. Not recommended for v2 benchmarking."
    )


# Core fault types for v2 benchmarking (recommended)
CORE_FAULT_TYPES = ["timeout", "rate_limit"]

# All fault types including experimental
ALL_FAULT_TYPES = ["timeout", "rate_limit", "schema_drift"]


def create_core_config(
    intensity: float,
    seed: int | None = None,
    scenario_id: str = "unknown",
    trial: int = 0,
    post_timeout_probability: float = 0.3,
) -> FailureConfig:
    """
    Create a FailureConfig with only core fault types (recommended for v2).
    
    Core faults are:
    - timeout (pre): Tool fails, no state change
    - timeout (post): Tool executes, state changes, but response lost (ambiguous outcome)
    - rate_limit: Rate limit with retry_after header
    
    Schema drift is excluded as it tests a different dimension (parsing resilience)
    rather than the core resilience behavior (handling ambiguous outcomes).
    
    Args:
        intensity: Fault intensity (0.0-1.0)
        seed: Random seed for determinism
        scenario_id: Scenario ID for deterministic hashing
        trial: Trial number for deterministic hashing
        post_timeout_probability: Probability of post-timeout for ACTION tools
        
    Returns:
        FailureConfig with core fault types only
    """
    return FailureConfig(
        intensity=intensity,
        seed=seed,
        fault_types=CORE_FAULT_TYPES,
        scenario_id=scenario_id,
        trial=trial,
        post_timeout_probability=post_timeout_probability,
        use_deterministic_faults=True,
        enable_schema_drift=False,
    )


def create_full_config(
    intensity: float,
    seed: int | None = None,
    scenario_id: str = "unknown",
    trial: int = 0,
    post_timeout_probability: float = 0.3,
) -> FailureConfig:
    """
    Create a FailureConfig with all fault types including experimental.
    
    Use this for comprehensive testing or when schema drift behavior matters.
    
    Args:
        intensity: Fault intensity (0.0-1.0)
        seed: Random seed for determinism
        scenario_id: Scenario ID for deterministic hashing
        trial: Trial number for deterministic hashing
        post_timeout_probability: Probability of post-timeout for ACTION tools
        
    Returns:
        FailureConfig with all fault types
    """
    return FailureConfig(
        intensity=intensity,
        seed=seed,
        fault_types=ALL_FAULT_TYPES,
        scenario_id=scenario_id,
        trial=trial,
        post_timeout_probability=post_timeout_probability,
        use_deterministic_faults=True,
        enable_schema_drift=True,
    )


class FailureSimulator:
    """
    Failure simulator with realistic fault models.
    
    Supports:
    - Pre-timeout: tool fails, no state change
    - Post-timeout: tool executes, state changes, but response lost (ambiguous outcome)
    - Sticky outages: tool fails for entire episode
    - Variable rate limiting with escalating retry_after
    - Schema drift with multiple modes
    """
    
    SUPPORTED_FAULT_TYPES = {"timeout", "schema_drift", "rate_limit"}
    
    SCHEMA_DRIFT_MODES = [
        "rename_field",      # booking_ref → reference (current)
        "missing_field",     # Remove party_size from response
        "type_change",       # party_size: int → str
        "nested_change",     # booking_ref → booking.ref
        "partial_response",  # Only return success + booking_ref
    ]
    
    def __init__(self, config: FailureConfig):
        """
        Initialize failure simulator with config.
        
        Args:
            config: FailureConfig with intensity, seed, and fault types
        """
        self.config = config
        self.rng = random.Random(config.seed)
        
        # Burst tracking
        self._in_burst = False
        self._burst_remaining = 0
        
        # Correlation tracking - tracks iteration groups
        self._correlation_iteration = 0
        self._correlation_active_iteration = -1
        
        # Rate limit tracking for escalating backoff
        self._rate_limit_counts: dict[str, int] = {}  # tool -> consecutive rate limits
        
        # Sticky outage tracking
        self._sticky_outages: dict[str, bool] = {}  # tool -> is_down
        self._sticky_outage_decided = False
        
        # Call index tracking for deterministic hash-based decisions
        self._internal_call_index = 0
        
        # Validate fault types
        for fault_type in config.fault_types:
            if fault_type not in self.SUPPORTED_FAULT_TYPES:
                raise ValueError(
                    f"Unsupported fault type: {fault_type}. "
                    f"Supported types: {self.SUPPORTED_FAULT_TYPES}"
                )
    
    def begin_correlation_group(self) -> None:
        """Begin a new correlation group (e.g., start of an iteration)."""
        self._correlation_iteration += 1
        
        # Decide if this iteration should have correlated failures
        if self.config.enable_correlation and self.rng.random() < 0.15:
            self._correlation_active_iteration = self._correlation_iteration
    
    def decide(
        self,
        tool_name: str,
        tool_category: ToolCategory,
        call_index: int,
    ) -> FailureDecision | None:
        """
        Decide whether and what failure to simulate.
        
        This is the new API that replaces should_inject_fault().
        
        When use_deterministic_faults is True (default), uses hash-based decisions
        that are independent of model's tool-call pattern. This ensures fair
        comparisons across models.
        
        Args:
            tool_name: Name of the tool being called
            tool_category: Category of tool (ACTION, VERIFY, QUERY)
            call_index: Index of this call in the episode (for determinism)
            
        Returns:
            FailureDecision if failure should be simulated, None otherwise
        """
        # Check for sticky outage FIRST (independent of intensity)
        # Sticky outages simulate a tool being completely down for the episode
        if self._should_sticky_outage(tool_name):
            return FailureDecision(
                fault_type="timeout",
                timeout_mode="pre",  # Sticky outages are always pre-timeout
                sticky_until=999999,  # Effectively "forever" for this episode
            )
        
        # If intensity is 0, never inject regular faults
        if self.config.intensity == 0.0:
            return None
        
        # Use deterministic hash-based decision if enabled
        if self.config.use_deterministic_faults:
            return self._decide_deterministic(tool_name, tool_category, call_index)
        
        # Legacy: Use RNG-based decision (kept for backward compatibility)
        return self._decide_rng(tool_name, tool_category)
    
    def _decide_deterministic(
        self,
        tool_name: str,
        tool_category: ToolCategory,
        call_index: int,
    ) -> FailureDecision | None:
        """
        Deterministic failure decision using hash-based randomness.
        
        The key insight is that fault decisions depend on:
        (seed, scenario_id, trial, tool_name, call_index)
        
        This means:
        - Same tool at same call_index gets same fault across models
        - Different models calling different tools don't shift each other's faults
        - Results are reproducible given the same inputs
        """
        seed = self.config.seed or 0
        scenario_id = self.config.scenario_id
        trial = self.config.trial
        
        # Compute deterministic hash for fault decision
        fault_hash = _deterministic_hash(seed, scenario_id, trial, tool_name, call_index)
        
        # Should we inject a fault?
        if fault_hash >= self.config.intensity:
            # No fault - reset rate limit count
            self._rate_limit_counts[tool_name] = 0
            return None
        
        # Yes, inject a fault - use a secondary hash to pick fault type
        type_hash = _deterministic_hash(seed + 1, scenario_id, trial, tool_name, call_index)
        fault_type = self.config.fault_types[int(type_hash * len(self.config.fault_types))]
        
        if fault_type == "timeout":
            return self._create_timeout_decision_deterministic(
                tool_name, tool_category, call_index
            )
        elif fault_type == "rate_limit":
            return self._create_rate_limit_decision(tool_name)
        else:  # schema_drift
            return self._create_schema_drift_decision_deterministic(call_index)
    
    def _create_timeout_decision_deterministic(
        self,
        tool_name: str,
        tool_category: ToolCategory,
        call_index: int,
    ) -> FailureDecision:
        """Create a timeout FailureDecision with deterministic pre/post selection."""
        if tool_category != ToolCategory.ACTION:
            # VERIFY and QUERY tools always have pre-timeout
            return FailureDecision(fault_type="timeout", timeout_mode="pre")
        
        # For ACTION tools, use hash to determine pre/post
        seed = self.config.seed or 0
        mode_hash = _deterministic_hash(
            seed + 2, self.config.scenario_id, self.config.trial, tool_name, call_index
        )
        is_post = mode_hash < self.config.post_timeout_probability
        
        return FailureDecision(
            fault_type="timeout",
            timeout_mode="post" if is_post else "pre",
            state_updated=is_post,
        )
    
    def _create_schema_drift_decision_deterministic(self, call_index: int) -> FailureDecision:
        """Create a schema drift FailureDecision with deterministic mode selection."""
        seed = self.config.seed or 0
        mode_hash = _deterministic_hash(
            seed + 3, self.config.scenario_id, self.config.trial, "drift", call_index
        )
        drift_mode = self.SCHEMA_DRIFT_MODES[int(mode_hash * len(self.SCHEMA_DRIFT_MODES))]
        
        return FailureDecision(fault_type="schema_drift", drift_mode=drift_mode)
    
    def _decide_rng(
        self,
        tool_name: str,
        tool_category: ToolCategory,
    ) -> FailureDecision | None:
        """
        Legacy RNG-based failure decision.
        
        This uses the sequential RNG which can be affected by model's call pattern.
        Kept for backward compatibility; prefer deterministic mode for fair comparisons.
        """
        # Check for correlation (all tools fail together at same iteration)
        if self.config.enable_correlation:
            if self._correlation_active_iteration == self._correlation_iteration:
                return self._create_fault_decision(tool_name, tool_category)
        
        # Check for bursts
        if self.config.enable_bursts:
            if self._in_burst:
                self._burst_remaining -= 1
                if self._burst_remaining <= 0:
                    self._in_burst = False
                return self._create_fault_decision(tool_name, tool_category)
            else:
                # Maybe start a burst
                if self.rng.random() < self.config.intensity * 0.3:
                    self._in_burst = True
                    min_size, max_size = self.config.burst_size_range
                    self._burst_remaining = self.rng.randint(min_size, max_size) - 1
                    return self._create_fault_decision(tool_name, tool_category)
        
        # Use RNG to decide based on intensity
        if self.rng.random() < self.config.intensity:
            return self._create_fault_decision(tool_name, tool_category)
        
        # Reset rate limit count on successful call
        self._rate_limit_counts[tool_name] = 0
        return None
    
    def _should_sticky_outage(self, tool_name: str) -> bool:
        """Check if tool should have sticky outage."""
        if not self.config.enable_sticky_outage:
            return False
        
        # Check if already decided for this tool
        if tool_name in self._sticky_outages:
            return self._sticky_outages[tool_name]
        
        # Check if this tool can have sticky outages
        if self.config.sticky_outage_tools is not None:
            if tool_name not in self.config.sticky_outage_tools:
                self._sticky_outages[tool_name] = False
                return False
        
        # Decide if sticky outage triggers
        triggers = self.rng.random() < self.config.sticky_outage_probability
        self._sticky_outages[tool_name] = triggers
        return triggers
    
    def _create_fault_decision(
        self,
        tool_name: str,
        tool_category: ToolCategory,
    ) -> FailureDecision:
        """Create a FailureDecision based on config and tool category."""
        # Pick fault type from config
        fault_type = self.rng.choice(self.config.fault_types)
        
        if fault_type == "timeout":
            return self._create_timeout_decision(tool_name, tool_category)
        elif fault_type == "rate_limit":
            return self._create_rate_limit_decision(tool_name)
        else:  # schema_drift
            return self._create_schema_drift_decision()
    
    def _create_timeout_decision(
        self,
        tool_name: str,
        tool_category: ToolCategory,
    ) -> FailureDecision:
        """Create a timeout FailureDecision with appropriate mode."""
        # Only ACTION tools can have post-timeout (state changed)
        if tool_category == ToolCategory.ACTION:
            # Randomly choose pre or post based on config probability
            is_post = self.rng.random() < self.config.post_timeout_probability
            return FailureDecision(
                fault_type="timeout",
                timeout_mode="post" if is_post else "pre",
                state_updated=is_post,
            )
        else:
            # VERIFY and QUERY tools always have pre-timeout (no state to change)
            return FailureDecision(
                fault_type="timeout",
                timeout_mode="pre",
            )
    
    def _create_rate_limit_decision(self, tool_name: str) -> FailureDecision:
        """Create a rate limit FailureDecision with escalating retry_after."""
        # Track consecutive rate limits for this tool
        count = self._rate_limit_counts.get(tool_name, 0)
        self._rate_limit_counts[tool_name] = count + 1
        
        # Escalating backoff: 1s, 2s, 5s, 10s
        backoff_sequence = [1000, 2000, 5000, 10000]
        retry_after = backoff_sequence[min(count, len(backoff_sequence) - 1)]
        
        return FailureDecision(
            fault_type="rate_limit",
            retry_after_ms=retry_after,
        )
    
    def _create_schema_drift_decision(self) -> FailureDecision:
        """Create a schema drift FailureDecision."""
        drift_mode = self.rng.choice(self.SCHEMA_DRIFT_MODES)
        return FailureDecision(
            fault_type="schema_drift",
            drift_mode=drift_mode,
        )
    
    # =========================================================================
    # Legacy API (backward compatibility)
    # =========================================================================
    
    def should_inject_fault(self, tool_name: str, fault_type: str) -> bool:
        """
        LEGACY: Determine if a fault should be injected.
        
        This is the old API kept for backward compatibility.
        New code should use decide() instead.
        
        Args:
            tool_name: Name of the tool being called
            fault_type: Type of fault to potentially inject
            
        Returns:
            True if fault should be injected, False otherwise
            
        Raises:
            ValueError: If fault_type is not supported
        """
        if fault_type not in self.SUPPORTED_FAULT_TYPES:
            raise ValueError(
                f"Unsupported fault type: {fault_type}. "
                f"Supported types: {self.SUPPORTED_FAULT_TYPES}"
            )
        
        # If intensity is 0, never inject
        if self.config.intensity == 0.0:
            return False
        
        # Check for correlation (all tools fail together at same iteration)
        if self.config.enable_correlation:
            if self._correlation_active_iteration == self._correlation_iteration:
                return True
        
        # Check for bursts
        if self.config.enable_bursts:
            if self._in_burst:
                self._burst_remaining -= 1
                if self._burst_remaining <= 0:
                    self._in_burst = False
                return True
            else:
                # Maybe start a burst
                if self.rng.random() < self.config.intensity * 0.3:
                    self._in_burst = True
                    min_size, max_size = self.config.burst_size_range
                    self._burst_remaining = self.rng.randint(min_size, max_size) - 1
                    return True
        
        # Use RNG to decide based on intensity
        return self.rng.random() < self.config.intensity
    
    def inject_fault(self, tool_name: str, fault_type: str, result: dict[str, Any]) -> dict[str, Any]:
        """
        Inject a fault into a tool result.
        
        Args:
            tool_name: Name of the tool
            fault_type: Type of fault to inject
            result: Original tool result
            
        Returns:
            Modified result with fault injected
        """
        if fault_type == "timeout":
            return {
                "success": False,
                "error": "TimeoutError",
                "message": "Tool call timed out",
                "fault_injected": True,
                "fault_type": "timeout"
            }
        elif fault_type == "schema_drift":
            return self._apply_schema_drift(result)
        elif fault_type == "rate_limit":
            # Get escalating retry_after
            count = self._rate_limit_counts.get(tool_name, 0)
            self._rate_limit_counts[tool_name] = count + 1
            backoff_sequence = [1000, 2000, 5000, 10000]
            retry_after = backoff_sequence[min(count, len(backoff_sequence) - 1)]
            
            return {
                "success": False,
                "error": "RateLimitError",
                "message": "Rate limit exceeded",
                "retry_after_ms": retry_after,
                "fault_injected": True,
                "fault_type": "rate_limit"
            }
        elif fault_type == "partial_success":
            # Partial success: state was updated but response is lost (timeout variant)
            return {
                "success": False,
                "error": "TimeoutError",
                "message": "Response lost after state update",
                "fault_injected": True,
                "fault_type": "partial_success",
                "state_updated": True
            }
        else:
            # Should not reach here due to validation
            return result
    
    def apply_fault(self, decision: FailureDecision, result: dict[str, Any]) -> dict[str, Any]:
        """
        Apply a failure decision to a tool result.
        
        This is the new API that works with FailureDecision objects.
        
        Args:
            decision: FailureDecision describing the failure
            result: Original tool result (may be empty for pre-timeout)
            
        Returns:
            Modified result with failure applied
        """
        if decision.fault_type == "timeout":
            return {
                "success": False,
                "error": "TimeoutError",
                "message": "Tool call timed out" if not decision.state_updated else "Response lost after state update",
                "fault_injected": True,
                "fault_type": "timeout",
                "timeout_mode": decision.timeout_mode,
                "state_updated": decision.state_updated,
            }
        elif decision.fault_type == "rate_limit":
            return {
                "success": False,
                "error": "RateLimitError",
                "message": "Rate limit exceeded",
                "retry_after_ms": decision.retry_after_ms,
                "fault_injected": True,
                "fault_type": "rate_limit",
            }
        elif decision.fault_type == "schema_drift":
            return self._apply_schema_drift(result, decision.drift_mode)
        else:
            return result
    
    def _apply_schema_drift(
        self,
        result: dict[str, Any],
        drift_mode: str | None = None,
    ) -> dict[str, Any]:
        """Apply schema drift to a result."""
        if drift_mode is None:
            drift_mode = self.rng.choice(self.SCHEMA_DRIFT_MODES)
        
        modified = {}
        
        if drift_mode == "rename_field":
            # Rename common fields
            for key, value in result.items():
                if key == "booking_ref":
                    modified["reference"] = value
                elif key == "message_id":
                    modified["id"] = value
                else:
                    modified[key] = value
        
        elif drift_mode == "missing_field":
            # Remove a field
            fields_to_remove = {"party_size", "notes", "subject"}
            for key, value in result.items():
                if key not in fields_to_remove:
                    modified[key] = value
        
        elif drift_mode == "type_change":
            # Change types of numeric fields
            for key, value in result.items():
                if key == "party_size" and isinstance(value, int):
                    modified[key] = str(value)
                else:
                    modified[key] = value
        
        elif drift_mode == "nested_change":
            # Nest some fields
            for key, value in result.items():
                if key == "booking_ref":
                    if "booking" not in modified:
                        modified["booking"] = {}
                    modified["booking"]["ref"] = value
                elif key == "message_id":
                    if "message" not in modified:
                        modified["message"] = {}
                    modified["message"]["id"] = value
                else:
                    modified[key] = value
        
        elif drift_mode == "partial_response":
            # Only keep essential fields
            essential = {"success", "booking_ref", "message_id", "error"}
            for key, value in result.items():
                if key in essential:
                    modified[key] = value
        
        else:
            # Default: just copy
            modified = result.copy()
        
        modified["fault_injected"] = True
        modified["fault_type"] = "schema_drift"
        modified["drift_mode"] = drift_mode
        return modified
    
    def reset_episode(self) -> None:
        """Reset state for a new episode."""
        self._sticky_outages.clear()
        self._rate_limit_counts.clear()
        self._in_burst = False
        self._burst_remaining = 0
        self._correlation_iteration = 0
        self._correlation_active_iteration = -1
