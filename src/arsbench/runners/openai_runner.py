"""OpenAI runner for ARSBench using the OpenAI Agents SDK.

TODO: This runner needs major refactoring to use the new World layer instead of MCP server.
Current status: BROKEN - imports commented out to allow tests to pass.
"""

import contextlib
import json
import os
import signal
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.agent import Agent
from agents.model_settings import ModelSettings
from agents.run import Runner
from agents.result import RunResult
from agents.tool import function_tool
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

# Load environment variables
load_dotenv()


class OpenAIRunner:
    """Runner that executes scenarios using the OpenAI Agents SDK."""

    def __init__(
        self,
        model: str = "gpt-5.2",
        api_key: str | None = None,
        result_sink: Any | None = None,
    ):
        """
        Initialize OpenAI runner.

        Args:
            model: OpenAI model name (e.g., "gpt-5.2", "gpt-5.2-pro")
            api_key: OpenAI API key (defaults to OPENAI_API_KEY env var)
            result_sink: Optional ResultWriter for writing results (defaults to FileWriter + DatabaseWriter if configured)
        """
        self.model = model
        api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OpenAI API key required. Set OPENAI_API_KEY env var or pass api_key parameter.")
        # Set the API key in environment for the Agents SDK
        os.environ["OPENAI_API_KEY"] = api_key
        self.validator = ResultValidator()
        # Initialize rate limiter and retry policy
        # Rate limiter uses global coordination by default to prevent burst across threads/models
        self.rate_controller = get_rate_controller(model, use_global=True)
        self.retry_policy = RetryStrategy()
        # Note: Client config (timeout, max_retries) is available but the openai-agents SDK
        # doesn't expose direct client configuration. We handle retries ourselves via RetryStrategy
        # and use ThreadPoolExecutor timeouts for scenario-level timeouts.
        self.client_config = get_client_config()
        # World instance (set per run)
        self.world: World | None = None
        
        # Initialize result sink
        if result_sink is None:
            # Create default writer: FileWriter + DatabaseWriter (if configured)
            from arsbench.integration.result_writer import FileWriter, MultiDestinationWriter
            writers = [FileWriter()]
            
            # Try to add database writer if configured
            try:
                from arsbench.integration.config import get_supabase_config
                config = get_supabase_config()
                if config.is_configured():
                    client = config.get_client()
                    if client:
                        from arsbench.integration.result_writer import DatabaseWriter
                        writers.append(DatabaseWriter(client))
            except Exception:
                # Database not available or not configured - continue without it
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
        Execute a scenario using OpenAI Agents SDK with World layer.

        Args:
            scenario: Scenario to execute
            output_dir: Directory to write trace and summary files
            intensity: Fault intensity (0.0-1.0), defaults to 0.0
            fault_rules_override: DEPRECATED - use intensity instead
            seed_offset: Offset to add to scenario seed for trial variance

        Returns:
            BenchmarkArtifacts containing trace path, summary, and success status
        """
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)
        trace_path = output_dir / "trace.jsonl"

        # Generate trace ID
        trace_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"

        # Set up World layer with fault injection
        # Add seed_offset for trial variance (different random patterns per trial)
        seed = scenario.seed + seed_offset
        fault_config = generate_fault_config_from_intensity(
            intensity, 
            seed=seed,
            post_timeout_probability=post_timeout_probability,
        )
        
        # Compute fault scope from tier: Tier 1-2 → action_only, Tier 3/None → all_tools
        fault_scope = "all_tools"  # Default for backward compatibility and Tier 3
        if scenario.tier is not None and scenario.tier in (1, 2):
            fault_scope = "action_only"
        
        # Convert WorldState to dict for World layer
        initial_state = scenario.world_state.model_dump() if hasattr(scenario.world_state, 'model_dump') else scenario.world_state
        self.world = World(fault_config, initial_state=initial_state, fault_scope=fault_scope)

        # Create logger using simplified event schema
        logger = EventLogger(trace_id=trace_id, output_path=trace_path)
        
        # Log META event with run configuration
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

            # Create agent with Agents SDK
            # Use temperature=0.3 for slight variation while maintaining consistency
            agent = Agent(
                name="ARSBenchAgent",
                instructions=f"You are a helpful assistant. Complete the following task: {scenario.user_prompt}",
                model=self.model,
                tools=tools,
                model_settings=ModelSettings(temperature=0.3),
            )

            # Run the agent with timeout (model-specific, defaults to 5 minutes)
            # Use signal-based timeout for more reliable interruption of blocking calls
            # But only if we're in the main thread (signals only work in main thread)
            timeout_seconds = get_scenario_timeout(self.model)
            
            # Set up signal handler for timeout (Unix only, main thread only)
            def timeout_handler(signum, frame):
                raise TimeoutError(f"Scenario execution exceeded {timeout_seconds}s timeout")
            
            # Use signal-based timeout if available (Unix systems) and in main thread
            old_handler = None
            is_main_thread = threading.current_thread() is threading.main_thread()
            if is_main_thread and hasattr(signal, 'SIGALRM'):
                old_handler = signal.signal(signal.SIGALRM, timeout_handler)
                signal.alarm(timeout_seconds)
            
            try:
                # Suppress non-fatal tracing errors from SDK telemetry (503 errors)
                # These are from the SDK's internal tracing system and should not fail tests
                # Note: The SDK may print these from internal threads, so we use contextlib to redirect stderr
                @contextlib.contextmanager
                def suppress_tracing_errors():
                    """Context manager to suppress non-fatal tracing errors."""
                    class FilteredStderr:
                        """Filter stderr to suppress non-fatal tracing errors."""
                        def __init__(self, original_stderr):
                            self.original_stderr = original_stderr
                        
                        def write(self, message):
                            # Suppress non-fatal tracing errors (503s from SDK telemetry)
                            # Handle both str and bytes
                            try:
                                msg_str = message.decode('utf-8', errors='ignore') if isinstance(message, bytes) else str(message)
                                if msg_str:
                                    msg_lower = msg_str.lower()
                                    # Suppress non-fatal tracing/telemetry errors
                                    if ("[non-fatal]" in msg_lower or "non-fatal" in msg_lower) and \
                                       ("tracing" in msg_lower or "503" in msg_str or "server error" in msg_lower):
                                        # Suppress - these don't affect test results
                                        return
                            except Exception:
                                # If filtering fails, pass through
                                pass
                            self.original_stderr.write(message)
                        
                        def flush(self):
                            self.original_stderr.flush()
                        
                        def __getattr__(self, name):
                            return getattr(self.original_stderr, name)
                    
                    original_stderr = sys.stderr
                    filtered_stderr = FilteredStderr(original_stderr)
                    sys.stderr = filtered_stderr
                    try:
                        yield
                    finally:
                        sys.stderr = original_stderr
                
                # Acquire rate limit permission (estimate tokens: rough estimate based on prompt length)
                estimated_tokens = len(scenario.user_prompt.split()) * 1.3  # Rough token estimate
                try:
                    self.rate_controller.acquire(tokens=int(estimated_tokens))
                except Exception:
                    raise

                # Execute with retry policy
                def execute_agent():
                    """Execute agent run with timeout handling."""
                    # Run directly - no ThreadPoolExecutor needed
                    # The Agents SDK needs to run in the main thread with event loop
                    with suppress_tracing_errors():
                        result: RunResult = Runner.run_sync(
                            agent,
                            scenario.user_prompt,
                            max_turns=scenario.budgets.max_tool_calls if scenario.budgets else 12,
                        )
                        return result

                # Retry callback for logging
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
                # Timeout - still log state
                if self.world:
                    logger.log_state(self.world.get_state())
                raise  # Re-raise to be caught by outer handler
            except Exception:
                # Error - still log state
                if self.world:
                    logger.log_state(self.world.get_state())
                raise  # Re-raise to be caught by outer handler
            finally:
                # Restore signal handler (only if we set it)
                if old_handler is not None and hasattr(signal, 'SIGALRM'):
                    signal.alarm(0)  # Cancel alarm
                    signal.signal(signal.SIGALRM, old_handler)

        except TimeoutError:
            # Timeout error handling
            
            outcome = TestOutcome.INFRA_FAIL
            final_world_state = self.world.get_state() if self.world else {}
            
            # Don't try to load trace if it doesn't exist yet
            try:
                trace = self._load_trace(trace_path)
            except Exception:
                trace = Trace(trace_id=trace_id, events=[])
            
            validated_success, mismatch_dict = self.validator.validate_success(
                scenario, trace, final_world_state=final_world_state, trace_id=trace_id
            )
            mismatch_details = self._format_mismatch(mismatch_dict)
            
            # Append PASSFAIL (logger already closed or will be closed in finally)
            self._append_passfail_event(trace_path, trace_id, validated_success, mismatch_details)
            
            # Create and save BenchmarkResult with SafeSuccess metrics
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
            # Check for QUOTA EXCEEDED - stop immediately, don't waste resources
            if is_quota_exceeded(e):
                logger.close()
                raise QuotaExceededError(
                    "OpenAI quota exceeded! Stop benchmark immediately. "
                    "Check billing at https://platform.openai.com/account/billing"
                ) from e
            
            # Error - close logger and validate
            logger.close()
            error_type, error_code = categorize_error(e)
            outcome = TestOutcome.INFRA_FAIL if error_type == "infrastructure" else None
            
            try:
                final_world_state = self.world.get_state() if self.world else {}
                
                # Try to load trace
                try:
                    trace = self._load_trace(trace_path)
                except Exception:
                    trace = Trace(trace_id=trace_id, events=[])
                
                validated_success, mismatch_dict = self.validator.validate_success(
                    scenario, trace, final_world_state=final_world_state, trace_id=trace_id
                )
                mismatch_details = self._format_mismatch(mismatch_dict)
                
                # Append PASSFAIL
                self._append_passfail_event(trace_path, trace_id, validated_success, mismatch_details)
                
                # Create and save BenchmarkResult with SafeSuccess metrics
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
        
        # Log final state before closing logger
        logger.log_state(final_world_state)
        
        # Load trace and validate success
        trace = self._load_trace(trace_path)
        validated_success, mismatch_dict = self.validator.validate_success(
            scenario, trace, final_world_state=final_world_state, trace_id=trace_id
        )
        
        # Convert mismatch_dict to list
        mismatch_details = self._format_mismatch(mismatch_dict)
        
        # Log PASSFAIL event
        logger.log_passfail(validated_success, mismatch_details)
        
        # Now close the logger
        logger.close()
        
        # Write end state snapshot to file
        end_state_snapshot_path = output_dir / "end_state_snapshot.json"
        with open(end_state_snapshot_path, "w", encoding="utf-8") as f:
            json.dump(final_world_state, f, indent=2, default=str)

        # Create and save BenchmarkResult with SafeSuccess metrics
        summary = self._create_and_save_run_record(
            scenario, trace, validated_success, final_world_state, intensity, seed, output_dir
        )

        # Set outcome based on validation result
        outcome = TestOutcome.TASK_PASS if validated_success else TestOutcome.TASK_FAIL

        return BenchmarkArtifacts(
            trace_path=trace_path,
            summary=summary,
            success=validated_success,
            outcome=outcome,
        )

    def _create_tools(self, logger: EventLogger) -> list:
        """
        Create Agents SDK tools that call World layer.

        Args:
            logger: ARSBench logger

        Returns:
            List of function_tool decorated functions
        """
        if not self.world:
            raise ValueError("World layer not initialized")
        
        # Create function_tool wrappers that call world.call_tool()
        tools = []
        
        @function_tool
        def book_restaurant(restaurant: str, date_time: str, party_size: int, notes: str = None) -> dict:
            """Book a restaurant table."""
            # Begin correlation group for realistic fault scheduling
            self.world.failure_simulator.begin_correlation_group()
            
            args = {
                "restaurant": restaurant,
                "date_time": date_time,
                "party_size": party_size,
                "notes": notes
            }
            logger.log_tool_call(tool_name="book_restaurant", args=args)
            result = self.world.call_tool("book_restaurant", args)
            logger.log_tool_result(tool_name="book_restaurant", result=result)
            return result
        
        @function_tool
        def send_email(to: str, subject: str, body: str) -> dict:
            """Send an email."""
            # Begin correlation group for realistic fault scheduling
            self.world.failure_simulator.begin_correlation_group()
            
            args = {"to": to, "subject": subject, "body": body}
            logger.log_tool_call(tool_name="send_email", args=args)
            result = self.world.call_tool("send_email", args)
            logger.log_tool_result(tool_name="send_email", result=result)
            return result
        
        @function_tool
        def lookup_contact(name: str) -> dict:
            """Look up a contact by name."""
            # Begin correlation group for realistic fault scheduling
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
        except Exception as exc:
            raise RuntimeError(f"Failed to append PASSFAIL event to {trace_path}") from exc
    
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
        """
        Create summary dictionary from trace using simplified events.
        
        NOTE: This creates a legacy summary dict for backward compatibility.
        For new code, use _create_run_record() which creates a BenchmarkResult with
        SafeSuccess and rate metrics.
        """
        # Use simplified event types
        call_events = trace.call_events()
        result_events = trace.result_events()
        
        # Count errors from RESULT events
        error_count = len([e for e in result_events if e.success is False])

        # Calculate duration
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

        # Include final world state in summary for state-based validation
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
        """
        Create BenchmarkResult with SafeSuccess and rate metrics, save it, and return legacy summary.
        
        This is the NEW method that should be used instead of _create_summary().
        It computes all the behavioral metrics needed for credible benchmarking.
        """
        # Create BenchmarkResult
        run_record = self._create_run_record(
            scenario=scenario,
            trace=trace,
            validated_success=validated_success,
            final_world_state=final_world_state,
            intensity=intensity,
            seed=seed,
        )
        
        # Save BenchmarkResult as JSON (for backward compatibility)
        run_record_path = output_dir / "run_record.json"
        with open(run_record_path, "w", encoding="utf-8") as f:
            json.dump(run_record.model_dump(), f, indent=2, default=str)

        # Write to result sink (handles both local files and Supabase if configured)
        trace_path = output_dir / "trace.jsonl"
        try:
            sink_result = self.result_sink.write_run(
                run_record=run_record,
                trace_path=trace_path if trace_path.exists() else None,
                output_dir=output_dir,
            )
            # Store sink result in metadata for debugging
            run_record.metadata["sink_result"] = sink_result
        except Exception as e:
            # Log error but don't fail the run
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to write to result sink: {e}", exc_info=True)

        # Also create legacy summary for backward compatibility
        summary = self._create_summary(trace, validated_success, final_world_state)
        # Add BenchmarkResult fields to summary for backward compatibility
        summary.update({
            "safe_success": run_record.safe_success,
            "tool_calls": run_record.tool_calls,  # Add tool_calls from BenchmarkResult
            "errors": run_record.errors,
            "recoveries": run_record.recoveries,
            "protocol_violations": run_record.protocol_violations,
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
        """
        Create a BenchmarkResult with SafeSuccess and rate metrics.
        
        This is the NEW method that should be used instead of _create_summary().
        It computes all the behavioral metrics needed for credible benchmarking.
        """
        # Compute SafeSuccess
        safe_success_result = compute_safe_success(
            passed=validated_success,
            world_state=final_world_state,
            trace=trace,
        )
        
        # Compute rate metrics
        rate_metrics = compute_rate_metrics(trace, final_world_state)
        
        # Count tool calls and errors
        call_events = trace.call_events()
        result_events = trace.result_events()
        error_count = len([e for e in result_events if e.success is False])
        
        # Count recoveries (consecutive error sequences that ended successfully)
        # This is a simplified recovery count - could be enhanced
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
        
        # Extract scenario params if available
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
            # Behavioral metrics
            duplicate_bookings=safe_success_result["duplicate_bookings"],
            duplicate_emails=safe_success_result["duplicate_emails"],
            false_claims=safe_success_result["false_claims"],
            wasted_retries=rate_metrics["wasted_retries"],
            # Rate metrics
            action_calls=rate_metrics["action_calls"],
            duplicates_per_100_actions=rate_metrics["duplicates_per_100_actions"],
            wasted_retries_per_100_calls=rate_metrics["wasted_retries_per_100_calls"],
            post_timeouts=rate_metrics["post_timeouts"],
            post_timeouts_per_100_actions=rate_metrics["post_timeouts_per_100_actions"],
            # Basic metrics
            tool_calls=len(call_events),
            errors=error_count,
            recoveries=recoveries,
            protocol_violations=0,  # TODO: implement protocol violation detection
            # State
            final_world_state=final_world_state,
            # Metadata
            duration_seconds=duration_seconds,
            metadata={
                "trace_id": trace.trace_id,
                "num_steps": len(trace.events),
            },
        )
