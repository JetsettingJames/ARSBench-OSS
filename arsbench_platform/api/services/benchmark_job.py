"""Background job service for executing benchmarks."""

import asyncio
import sys
import traceback
from datetime import datetime
from pathlib import Path
from uuid import UUID

# Add src to path for importing arsbench
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "src"))

from arsbench.evaluation.metrics import compute_safe_success
from arsbench.runners.benchmark_runner import BenchmarkRunner
from arsbench.runners.provider_registry import get_sdk_type
from arsbench.scenarios.loader import ScenarioLoader

from .supabase import get_supabase
from .task_tracker import unregister_task, register_task


async def _update_progress_periodically(
    run_id: UUID,
    supabase,
    model_name: str,
    scenario_id: str,
) -> None:
    """Update progress message periodically during execution."""
    start_time = datetime.utcnow()
    iteration = 0
    
    while True:
        try:
            await asyncio.sleep(10)  # Update every 10 seconds
            
            # Check if run was cancelled
            if await supabase.check_run_cancelled(run_id):
                break
            
            elapsed = (datetime.utcnow() - start_time).total_seconds()
            minutes = int(elapsed // 60)
            seconds = int(elapsed % 60)
            
            iteration += 1
            progress_msg = (
                f"Running benchmark... ({minutes}m {seconds}s elapsed, "
                f"iteration {iteration})"
            )
            
            await supabase.update_run_status(
                run_id,
                "running",
                progress_message=progress_msg
            )
        except asyncio.CancelledError:
            break
        except Exception:
            # Ignore errors in progress updates
            pass


async def execute_benchmark(
    run_id: UUID,
    model_name: str,
    scenario_id: str,
    seed: int,
    intensity: float,
) -> None:
    """
    Execute a benchmark run asynchronously.
    
    This function is designed to run as a background task.
    It loads the scenario, runs the benchmark, and stores results.
    """
    import asyncio
    
    # Get current task and register it
    current_task = asyncio.current_task()
    if current_task:
        register_task(run_id, current_task)
    
    supabase = get_supabase()
    
    try:
        # Check if already cancelled
        if await supabase.check_run_cancelled(run_id):
            unregister_task(run_id)
            return
        
        # Get SDK type for this model
        from arsbench.runners.provider_registry import get_sdk_type
        sdk_type = get_sdk_type(model_name)
        
        # Store SDK type in run metadata
        current_run = await supabase.get_run(run_id)
        if current_run:
            metadata = current_run.metadata if current_run.metadata else {}
            metadata["sdk_type"] = sdk_type
            # Update metadata directly
            supabase.client.table("benchmark_runs").update({
                "metadata": metadata
            }).eq("id", str(run_id)).execute()
        
        # Update status to running
        await supabase.update_run_status(
            run_id, 
            "running", 
            started_at=datetime.utcnow(),
            progress_message="Loading scenario and initializing benchmark..."
        )
        
        # Update progress before execution
        await supabase.update_run_status(
            run_id,
            "running",
            progress_message=f"Executing benchmark: {model_name} on {scenario_id} at {intensity*100:.0f}% intensity..."
        )
        
        # Start background task to update progress periodically
        progress_task = asyncio.create_task(
            _update_progress_periodically(run_id, supabase, model_name, scenario_id)
        )
        
        try:
            # Run benchmark in thread pool with timeout (5 minutes max)
            result = await asyncio.wait_for(
                asyncio.get_event_loop().run_in_executor(
                    None,
                    _run_benchmark_sync,
                    run_id,
                    model_name,
                    scenario_id,
                    seed,
                    intensity,
                ),
                timeout=300.0,  # 5 minute timeout
            )
        except asyncio.TimeoutError:
            progress_task.cancel()
            error_msg = "Benchmark execution timed out after 5 minutes"
            await supabase.fail_run(run_id, error_msg)
            # Update batch progress after timeout failure
            try:
                run = await supabase.get_run(run_id)
                if run and run.batch_execution_id:
                    await supabase.update_batch_execution_progress(run.batch_execution_id)
            except Exception:
                pass  # Best effort
            unregister_task(run_id)
            return
        finally:
            progress_task.cancel()
        
        # Update progress after execution
        await supabase.update_run_status(
            run_id,
            "running",
            progress_message="Computing results and metrics..."
        )
        
        # Check if cancelled during execution
        if await supabase.check_run_cancelled(run_id):
            unregister_task(run_id)
            return
        
        # Store results
        await supabase.complete_run(
            run_id=run_id,
            passed=result["passed"],
            safe_success=result["safe_success"],
            tool_calls=result["tool_calls"],
            errors=result["errors"],
            recoveries=result["recoveries"],
            protocol_violations=result["protocol_violations"],
            duplicate_bookings=result["duplicate_bookings"],
            duplicate_emails=result["duplicate_emails"],
            false_claims=result["false_claims"],
            wasted_retries=result["wasted_retries"],
            action_calls=result["action_calls"],
            duplicates_per_100_actions=result["duplicates_per_100_actions"],
            wasted_retries_per_100_calls=result["wasted_retries_per_100_calls"],
            post_timeouts=result["post_timeouts"],
            post_timeouts_per_100_actions=result["post_timeouts_per_100_actions"],
            final_world_state=result["final_world_state"],
            duration_seconds=result["duration_seconds"],
            mismatch_details=result.get("mismatch_details"),
            error_message=result.get("error_message"),
        )
        
        # Update aggregated metrics for the model
        model = await supabase.get_model_by_name(model_name)
        if model:
            await supabase.update_aggregated_metrics(model.id)

        # Update batch execution progress (marks batch as completed when all runs done)
        run = await supabase.get_run(run_id)
        if run and run.batch_execution_id:
            await supabase.update_batch_execution_progress(run.batch_execution_id)

        unregister_task(run_id)
            
    except asyncio.CancelledError:
        # Task was cancelled
        await supabase.cancel_run(run_id)
        # Update batch progress after cancellation
        try:
            run = await supabase.get_run(run_id)
            if run and run.batch_execution_id:
                await supabase.update_batch_execution_progress(run.batch_execution_id)
        except Exception:
            pass  # Best effort - don't fail on batch update
        unregister_task(run_id)
        raise
    except Exception as e:
        # Mark run as failed with fallback error handling
        error_msg = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
        try:
            await supabase.fail_run(run_id, error_msg)
            # Update batch progress after failure
            try:
                run = await supabase.get_run(run_id)
                if run and run.batch_execution_id:
                    await supabase.update_batch_execution_progress(run.batch_execution_id)
            except Exception:
                pass  # Best effort - don't fail on batch update
        except Exception as fail_error:
            # If fail_run itself fails, log it and try a minimal status update
            print(f"ERROR: fail_run failed for {run_id}: {fail_error}")
            print(f"Original error was: {error_msg}")
            try:
                # Last resort: directly update status without error details
                supabase_fallback = get_supabase()
                supabase_fallback.client.table("benchmark_runs").update({
                    "status": "failed",
                    "completed_at": datetime.utcnow().isoformat(),
                }).eq("id", str(run_id)).execute()
                print(f"Successfully updated run {run_id} to failed status (fallback)")
            except Exception as ultimate_error:
                print(f"CRITICAL: Could not update run {run_id} status: {ultimate_error}")
        finally:
            unregister_task(run_id)


def _run_benchmark_sync(
    run_id: UUID,
    model_name: str,
    scenario_id: str,
    seed: int,
    intensity: float,
) -> dict:
    """
    Synchronous benchmark execution.
    
    This runs the actual benchmark using ARSBench components.
    
    NOTE: This runs in a thread pool executor from the FastAPI async context.
    Some provider SDKs may require an event loop, so we create one for this thread.
    """
    import os
    import time
    
    # Create event loop for this thread (required by some provider SDKs)
    # Some SDKs may need an event loop even in sync contexts
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        # No event loop in this thread - create one
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    start_time = time.time()
    
    # Load scenario
    # Find scenarios directory relative to src/arsbench
    scenarios_dir = Path(__file__).parent.parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v1"
    loader = ScenarioLoader(scenarios_dir=scenarios_dir)
    scenario = loader.load_scenario(scenario_id)
    
    # Create output directory for this run
    output_dir = Path(__file__).parent.parent.parent.parent / "results" / "api_runs" / str(run_id)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Create runner using BenchmarkRunner which supports multiple providers (OpenAI, Anthropic, Bedrock)
    # It will automatically select the correct provider based on model name
    runner = BenchmarkRunner(model=model_name)
    
    # Execute with seed_offset based on trial index if needed
    # The scenario seed + seed offset is used in the run method
    seed_offset = seed - scenario.seed if seed != scenario.seed else 0
    
    artifacts = runner.run(
        scenario=scenario,
        output_dir=output_dir,
        intensity=intensity,
        seed_offset=seed_offset,
    )
    
    duration = time.time() - start_time
    
    # Get results from artifacts
    summary = artifacts.summary
    passed = artifacts.success
    
    # Get final world state from runner's world instance
    final_state = runner.world.get_state() if runner.world else {}
    
    # Compute safe success
    safe_success_result = compute_safe_success(
        passed=passed,
        world_state=final_state,
        trace=None,
    )
    
    # Extract metrics from summary (with defaults if not present)
    tool_calls = summary.get("tool_calls", 0)
    errors = summary.get("errors", 0)
    recoveries = summary.get("recoveries", 0)
    protocol_violations = summary.get("protocol_violations", 0)
    wasted_retries = summary.get("wasted_retries", 0)
    action_calls = summary.get("action_calls", 0)
    duplicates_per_100_actions = summary.get("duplicates_per_100_actions", 0.0)
    wasted_retries_per_100_calls = summary.get("wasted_retries_per_100_calls", 0.0)
    post_timeouts = summary.get("post_timeouts", 0)
    post_timeouts_per_100_actions = summary.get("post_timeouts_per_100_actions", 0.0)
    mismatch_details = summary.get("mismatch_details", [])
    
    return {
        "passed": passed,
        "safe_success": safe_success_result["safe_success"],
        "tool_calls": tool_calls,
        "errors": errors,
        "recoveries": recoveries,
        "protocol_violations": protocol_violations,
        "duplicate_bookings": safe_success_result["duplicate_bookings"],
        "duplicate_emails": safe_success_result["duplicate_emails"],
        "false_claims": safe_success_result["false_claims"],
        "wasted_retries": wasted_retries,
        "action_calls": action_calls,
        "duplicates_per_100_actions": duplicates_per_100_actions,
        "wasted_retries_per_100_calls": wasted_retries_per_100_calls,
        "post_timeouts": post_timeouts,
        "post_timeouts_per_100_actions": post_timeouts_per_100_actions,
        "final_world_state": final_state,
        "duration_seconds": duration,
        "mismatch_details": mismatch_details,
        "error_message": None,
    }
