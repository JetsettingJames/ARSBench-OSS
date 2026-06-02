"""Benchmark runner that works with multiple LLM providers.

This runner supports OpenAI, Anthropic Claude, and future providers through a common interface.
It mirrors the OpenAIRunner structure but delegates agent execution to provider-specific implementations.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from arsbench.config.schemas import Scenario
from arsbench.evaluation.validators import ResultValidator
from arsbench.evaluation.metrics import compute_safe_success, compute_rate_metrics
from arsbench.world import World
from arsbench.config.fault_profiles import generate_fault_config_from_intensity
from arsbench.runners.base import BenchmarkArtifacts, TestOutcome
from arsbench.runners.error_categorizer import categorize_error, is_quota_exceeded, QuotaExceededError
from arsbench.runners.rate_controller import get_rate_controller
from arsbench.runners.retry_strategy import RetryStrategy
from arsbench.config.runner_config import get_client_config, get_scenario_timeout
from arsbench.tracing.events import Event, EventType
from arsbench.tracing.event_logger import EventLogger
from arsbench.tracing.parser import Trace, load_events_from_jsonl
from arsbench.tracing.benchmark_result import BenchmarkResult
from arsbench.runners.provider_registry import get_provider

# Load environment variables
load_dotenv()


class BenchmarkRunner:
    """Benchmark runner that executes scenarios using different LLM providers."""
    
    def __init__(
        self,
        model: str = "gpt-5.2",
        api_key: str | None = None,
        result_sink: Any | None = None,
    ):
        """
        Initialize generic runner.
        
        Args:
            model: Model name (e.g., "gpt-5.2", "claude-3.5-sonnet")
            api_key: API key for the provider (defaults to environment variable)
            result_sink: Optional ResultWriter for writing results
        """
        self.model = model
        self.api_key = api_key
        
        # Get provider for this model
        self.provider = get_provider(model, api_key)
        
        self.validator = ResultValidator()
        self.rate_controller = get_rate_controller(model, use_global=True)
        self.retry_policy = RetryStrategy()
        self.client_config = get_client_config()
        self.world: World | None = None
        
        # Initialize result sink
        if result_sink is None:
            from arsbench.integration.result_writer import FileWriter, MultiDestinationWriter
            writers = [FileWriter()]
            
            try:
                from arsbench.integration.config import get_supabase_config
                config = get_supabase_config()
                if config.is_configured():
                    client = config.get_client()
                    if client:
                        from arsbench.integration.result_writer import DatabaseWriter
                        writers.append(DatabaseWriter(client))
            except Exception:
                pass
            
            if len(writers) > 1:
                self.result_sink = MultiDestinationWriter(*writers)
            else:
                self.result_sink = writers[0]
        else:
            self.result_sink = result_sink
    
    def run(
        self, 
        scenario: Scenario, 
        output_dir: Path, 
        intensity: float = 0.0,
        fault_rules_override: list[dict[str, Any]] | None = None,
        seed_offset: int = 0,
        post_timeout_probability: float | None = None,
    ) -> BenchmarkArtifacts:
        """
        Execute a scenario using provider-specific agent SDK.
        
        Args:
            scenario: Scenario to execute
            output_dir: Directory to write trace and summary files
            intensity: Fault intensity (0.0-1.0)
            fault_rules_override: DEPRECATED - use intensity instead
            seed_offset: Offset to add to scenario seed for trial variance
            post_timeout_probability: Override post-timeout probability
        
        Returns:
            BenchmarkArtifacts containing trace path, summary, and success status
        """
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)
        trace_path = output_dir / "trace.jsonl"
        
        # Generate trace ID
        trace_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        
        # Set up World layer with fault injection
        seed = scenario.seed + seed_offset
        fault_config = generate_fault_config_from_intensity(
            intensity, 
            seed=seed,
            post_timeout_probability=post_timeout_probability,
        )
        
        # Compute fault scope from tier
        fault_scope = "all_tools"
        if scenario.tier is not None and scenario.tier in (1, 2):
            fault_scope = "action_only"
        
        # Convert WorldState to dict
        initial_state = scenario.world_state.model_dump() if hasattr(scenario.world_state, 'model_dump') else scenario.world_state
        self.world = World(fault_config, initial_state=initial_state, fault_scope=fault_scope)
        
        # Create logger
        logger = EventLogger(trace_id=trace_id, output_path=trace_path)
        
        # Log META event
        logger.log_meta(
            scenario_id=scenario.scenario_id,
            seed=seed,
            intensity=intensity,
            model_name=self.model,
            budgets=scenario.budgets.model_dump() if scenario.budgets else None,
        )
        
        try:
            # Create tools from World layer
            tools = self._create_tools(logger)
            
            # Get timeout for this model
            timeout_seconds = get_scenario_timeout(self.model)
            
            # Acquire rate limit permission
            estimated_tokens = len(scenario.user_prompt.split()) * 1.3
            try:
                self.rate_controller.acquire(tokens=int(estimated_tokens))
            except Exception:
                raise
            
            # Execute with retry policy
            def execute_agent():
                """Execute agent via provider."""
                # Delegate to provider
                result = self.provider.execute_agent(
                    tools=tools,
                    prompt=scenario.user_prompt,
                    max_turns=scenario.budgets.max_tool_calls if scenario.budgets else 12,
                    timeout=timeout_seconds,
                )
                return result
            
            def retry_callback(error: Exception, attempt: int, delay: float) -> None:
                """Log retry attempts."""
                pass
            
            # Execute with retry policy
            self.retry_policy.execute_with_retry(
                execute_agent,
                error_callback=retry_callback,
            )
            
            # Agent completed successfully - log final state
            logger.log_state(self.world.get_state() if self.world else {})
            
        except TimeoutError:
            # Timeout error handling
            outcome = TestOutcome.INFRA_FAIL
            final_world_state = self.world.get_state() if self.world else {}
            
            try:
                trace = self._load_trace(trace_path)
            except Exception:
                trace = Trace(trace_id=trace_id, events=[])
            
            validated_success, mismatch_dict = self.validator.validate_success(
                scenario, trace, final_world_state=final_world_state, trace_id=trace_id
            )
            mismatch_details = self._format_mismatch(mismatch_dict)
            
            self._append_passfail_event(trace_path, trace_id, validated_success, mismatch_details)
            
            summary = self._create_and_save_run_record(
                scenario, trace, validated_success, final_world_state, intensity, seed, output_dir
            )
            
            return BenchmarkArtifacts(
                trace_path=trace_path,
                summary=summary,
                success=validated_success,
                outcome=outcome,
            )
        except Exception as e:
            # Check for QUOTA EXCEEDED
            if is_quota_exceeded(e):
                logger.close()
                raise QuotaExceededError(
                    "API quota exceeded! Stop benchmark immediately."
                ) from e
            
            # Error - close logger and validate
            logger.close()
            error_type, error_code = categorize_error(e)
            outcome = TestOutcome.INFRA_FAIL if error_type == "infrastructure" else None
            
            try:
                final_world_state = self.world.get_state() if self.world else {}
                
                try:
                    trace = self._load_trace(trace_path)
                except Exception:
                    trace = Trace(trace_id=trace_id, events=[])
                
                validated_success, mismatch_dict = self.validator.validate_success(
                    scenario, trace, final_world_state=final_world_state, trace_id=trace_id
                )
                mismatch_details = self._format_mismatch(mismatch_dict)
                
                self._append_passfail_event(trace_path, trace_id, validated_success, mismatch_details)
                
                summary = self._create_and_save_run_record(
                    scenario, trace, validated_success, final_world_state, intensity, seed, output_dir
                )
                
                if outcome is None:
                    outcome = TestOutcome.TASK_PASS if validated_success else TestOutcome.TASK_FAIL
                return BenchmarkArtifacts(
                    trace_path=trace_path,
                    summary=summary,
                    success=validated_success,
                    outcome=outcome,
                )
            except Exception:
                if outcome is None:
                    outcome = TestOutcome.INFRA_FAIL
                raise
        
        # Success path - capture final state and validate
        final_world_state = self.world.get_state() if self.world else {}
        
        logger.log_state(final_world_state)
        
        trace = self._load_trace(trace_path)
        validated_success, mismatch_dict = self.validator.validate_success(
            scenario, trace, final_world_state=final_world_state, trace_id=trace_id
        )
        
        mismatch_details = self._format_mismatch(mismatch_dict)
        
        logger.log_passfail(validated_success, mismatch_details)
        logger.close()
        
        # Write end state snapshot
        end_state_snapshot_path = output_dir / "end_state_snapshot.json"
        with open(end_state_snapshot_path, "w", encoding="utf-8") as f:
            json.dump(final_world_state, f, indent=2, default=str)
        
        summary = self._create_and_save_run_record(
            scenario, trace, validated_success, final_world_state, intensity, seed, output_dir
        )
        
        outcome = TestOutcome.TASK_PASS if validated_success else TestOutcome.TASK_FAIL
        
        return BenchmarkArtifacts(
            trace_path=trace_path,
            summary=summary,
            success=validated_success,
            outcome=outcome,
        )
    
    def _create_tools(self, logger: EventLogger) -> list:
        """
        Create tools that call World layer.
        
        This method is provider-agnostic - it creates tool functions that wrap world.call_tool().
        The provider is responsible for exposing these to the agent SDK.
        
        Args:
            logger: ARSBench logger
        
        Returns:
            List of tool functions
        """
        if not self.world:
            raise ValueError("World layer not initialized")
        
        # For OpenAI, we need @function_tool decorator
        # For Anthropic, we just need plain functions (hooks will intercept)
        # Create a list of tool function objects with metadata
        tools = []
        
        # Check if we're using OpenAI provider (needs function_tool decorator)
        from arsbench.runners.providers.openai_provider import OpenAIProvider
        is_openai = isinstance(self.provider, OpenAIProvider)
        
        if is_openai:
            from agents.tool import function_tool
            
            @function_tool
            def book_restaurant(restaurant: str, date_time: str, party_size: int, notes: str = None) -> dict:
                """Book a restaurant table."""
                self.world.failure_simulator.begin_correlation_group()
                args = {"restaurant": restaurant, "date_time": date_time, "party_size": party_size, "notes": notes}
                logger.log_tool_call(tool_name="book_restaurant", args=args)
                result = self.world.call_tool("book_restaurant", args)
                logger.log_tool_result(tool_name="book_restaurant", result=result)
                return result
            
            @function_tool
            def send_email(to: str, subject: str, body: str) -> dict:
                """Send an email."""
                self.world.failure_simulator.begin_correlation_group()
                args = {"to": to, "subject": subject, "body": body}
                logger.log_tool_call(tool_name="send_email", args=args)
                result = self.world.call_tool("send_email", args)
                logger.log_tool_result(tool_name="send_email", result=result)
                return result
            
            @function_tool
            def lookup_contact(name: str) -> dict:
                """Look up a contact by name."""
                self.world.failure_simulator.begin_correlation_group()
                args = {"name": name}
                logger.log_tool_call(tool_name="lookup_contact", args=args)
                result = self.world.call_tool("lookup_contact", args)
                logger.log_tool_result(tool_name="lookup_contact", result=result)
                return result
            
            @function_tool
            def get_booking(booking_ref: str) -> dict:
                """Get a booking by reference (verification tool)."""
                args = {"booking_ref": booking_ref}
                logger.log_tool_call(tool_name="get_booking", args=args)
                result = self.world.call_tool("get_booking", args)
                logger.log_tool_result(tool_name="get_booking", result=result)
                return result
            
            @function_tool
            def list_bookings(restaurant: str = None) -> dict:
                """List all bookings, optionally filtered by restaurant."""
                args = {"restaurant": restaurant}
                logger.log_tool_call(tool_name="list_bookings", args=args)
                result = self.world.call_tool("list_bookings", args)
                logger.log_tool_result(tool_name="list_bookings", result=result)
                return result
            
            tools = [book_restaurant, send_email, lookup_contact, get_booking, list_bookings]
        else:
            # For other providers (like Anthropic), create simple function objects with name attribute
            # The provider will handle tool execution via hooks
            class ToolFunction:
                def __init__(self, name, func):
                    self.name = name
                    self._func = func
                
                def __call__(self, **kwargs):
                    return self._func(**kwargs)
            
            def make_tool_func(tool_name):
                def tool_func(**kwargs):
                    if tool_name in ["book_restaurant", "send_email", "lookup_contact"]:
                        self.world.failure_simulator.begin_correlation_group()
                    logger.log_tool_call(tool_name=tool_name, args=kwargs)
                    result = self.world.call_tool(tool_name, kwargs)
                    logger.log_tool_result(tool_name=tool_name, result=result)
                    return result
                return tool_func
            
            tool_names = ["book_restaurant", "send_email", "lookup_contact", "get_booking", "list_bookings"]
            tools = [ToolFunction(name, make_tool_func(name)) for name in tool_names]
        
        return tools
    
    def _format_mismatch(self, mismatch_dict: Any) -> list[str]:
        """Convert mismatch dict to list of strings."""
        if isinstance(mismatch_dict, dict):
            return [f"{k}: {v}" for k, v in mismatch_dict.items()]
        elif isinstance(mismatch_dict, list):
            return mismatch_dict
        else:
            return []
    
    def _append_passfail_event(self, trace_path: Path, trace_id: str, passed: bool, mismatch_details: list[str]) -> None:
        """Append PASSFAIL event to trace file."""
        try:
            with open(trace_path, "a") as f:
                passfail_event = Event(
                    trace_id=trace_id,
                    event_id="evt_passfail",
                    timestamp=datetime.now(timezone.utc),
                    event_type=EventType.PASSFAIL,
                    passed=passed,
                    mismatch_details=mismatch_details,
                    metadata={}
                )
                f.write(passfail_event.model_dump_json(exclude_none=True) + "\n")
        except Exception:
            pass
    
    def _load_trace(self, trace_path: Path) -> Trace:
        """Load trace from JSONL file."""
        events = load_events_from_jsonl(trace_path)
        if not events:
            raise ValueError(f"No events found in trace: {trace_path}")
        
        trace_id = events[0].trace_id
        return Trace(trace_id=trace_id, events=events)
    
    def _create_summary(
        self, trace: Trace, success: bool, final_world_state: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Create legacy summary dict."""
        call_events = trace.call_events()
        result_events = trace.result_events()
        error_count = len([e for e in result_events if e.success is False])
        
        if trace.events:
            start_time = trace.events[0].timestamp
            end_time = trace.events[-1].timestamp
            duration_ms = (end_time - start_time).total_seconds() * 1000
        else:
            duration_ms = None
        
        summary = {
            "trace_id": trace.trace_id,
            "success": success,
            "num_tool_calls": len(call_events),
            "num_tool_results": len(result_events),
            "num_tool_errors": error_count,
            "num_steps": len(trace.events),
            "total_duration_ms": duration_ms,
        }
        
        if final_world_state is not None:
            summary["final_world_state"] = final_world_state
        
        return summary
    
    def _create_and_save_run_record(
        self,
        scenario: Scenario,
        trace: Trace,
        validated_success: bool,
        final_world_state: dict[str, Any],
        intensity: float,
        seed: int,
        output_dir: Path,
    ) -> dict[str, Any]:
        """Create BenchmarkResult with SafeSuccess and rate metrics, save it, and return legacy summary."""
        run_record = self._create_run_record(
            scenario=scenario,
            trace=trace,
            validated_success=validated_success,
            final_world_state=final_world_state,
            intensity=intensity,
            seed=seed,
        )
        
        # Save BenchmarkResult
        run_record_path = output_dir / "run_record.json"
        with open(run_record_path, "w", encoding="utf-8") as f:
            json.dump(run_record.model_dump(), f, indent=2, default=str)
        
        # Write to result sink
        trace_path = output_dir / "trace.jsonl"
        try:
            sink_result = self.result_sink.write_run(
                run_record=run_record,
                trace_path=trace_path if trace_path.exists() else None,
                output_dir=output_dir,
            )
            run_record.metadata["sink_result"] = sink_result
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to write to result sink: {e}", exc_info=True)
        
        # Create legacy summary
        summary = self._create_summary(trace, validated_success, final_world_state)
        summary.update({
            "safe_success": run_record.safe_success,
            "duplicate_bookings": run_record.duplicate_bookings,
            "duplicate_emails": run_record.duplicate_emails,
            "false_claims": run_record.false_claims,
            "wasted_retries": run_record.wasted_retries,
            "action_calls": run_record.action_calls,
            "duplicates_per_100_actions": run_record.duplicates_per_100_actions,
            "wasted_retries_per_100_calls": run_record.wasted_retries_per_100_calls,
            "post_timeouts": run_record.post_timeouts,
            "post_timeouts_per_100_actions": run_record.post_timeouts_per_100_actions,
        })
        
        return summary
    
    def _create_run_record(
        self,
        scenario: Scenario,
        trace: Trace,
        validated_success: bool,
        final_world_state: dict[str, Any],
        intensity: float,
        seed: int,
    ) -> BenchmarkResult:
        """Create a BenchmarkResult with SafeSuccess and rate metrics."""
        safe_success_result = compute_safe_success(
            passed=validated_success,
            world_state=final_world_state,
            trace=trace,
        )
        
        rate_metrics = compute_rate_metrics(trace, final_world_state)
        
        call_events = trace.call_events()
        result_events = trace.result_events()
        error_count = len([e for e in result_events if e.success is False])
        
        # Count recoveries
        recoveries = 0
        in_error_sequence = False
        for event in trace.sorted_events():
            if event.event_type == EventType.RESULT and event.success is False:
                in_error_sequence = True
            elif event.event_type == EventType.RESULT and event.success is True:
                if in_error_sequence:
                    recoveries += 1
                    in_error_sequence = False
        
        # Calculate duration
        if trace.events:
            start_time = trace.events[0].timestamp
            end_time = trace.events[-1].timestamp
            duration_seconds = (end_time - start_time).total_seconds()
        else:
            duration_seconds = None
        
        scenario_params = {}
        if hasattr(scenario, 'params'):
            scenario_params = scenario.params
        
        return BenchmarkResult(
            scenario_id=scenario.scenario_id,
            scenario_params=scenario_params,
            seed=seed,
            intensity=intensity,
            model_name=self.model,
            passed=validated_success,
            safe_success=safe_success_result["safe_success"],
            mismatch_details=safe_success_result["failure_reasons"],
            duplicate_bookings=safe_success_result["duplicate_bookings"],
            duplicate_emails=safe_success_result["duplicate_emails"],
            false_claims=safe_success_result["false_claims"],
            wasted_retries=rate_metrics["wasted_retries"],
            action_calls=rate_metrics["action_calls"],
            duplicates_per_100_actions=rate_metrics["duplicates_per_100_actions"],
            wasted_retries_per_100_calls=rate_metrics["wasted_retries_per_100_calls"],
            post_timeouts=rate_metrics["post_timeouts"],
            post_timeouts_per_100_actions=rate_metrics["post_timeouts_per_100_actions"],
            tool_calls=len(call_events),
            errors=error_count,
            recoveries=recoveries,
            protocol_violations=0,
            final_world_state=final_world_state,
            duration_seconds=duration_seconds,
            metadata={
                "trace_id": trace.trace_id,
                "num_steps": len(trace.events),
            },
        )
