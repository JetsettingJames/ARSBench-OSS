"""Runs router for ARSBench API."""

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from ..auth import verify_admin_token
from ..config import Settings, get_settings
from ..schemas import (
    BatchExecutionWithModel,
    BatchExecutionWithRuns,
    JobStatus,
    Model,
    ModelCreate,
    PaginatedResponse,
    Run,
    RunBatchCreate,
    RunCreate,
    RunStatusSummary,
    RunWithModel,
)
from ..services.benchmark_job import execute_benchmark
from ..services.supabase import SupabaseService, get_supabase
from ..services.task_tracker import cancel_task

router = APIRouter(prefix="/runs", tags=["runs"])


def _infer_provider_from_model_name(model_name: str) -> str:
    """Infer provider from model name."""
    model_lower = model_name.lower()

    # OpenRouter models (provider/model format)
    if "/" in model_lower:
        provider = model_lower.split("/")[0]
        return provider

    # OpenAI models
    if model_lower.startswith("gpt"):
        return "openai"

    # Anthropic/Claude models
    if model_lower.startswith("claude"):
        return "anthropic"

    # Bedrock format (provider.model:version)
    if "." in model_lower:
        provider = model_lower.split(".")[0]
        return provider

    return "unknown"


async def _resolve_model_id(
    model_id_or_name: UUID | str,
    supabase: SupabaseService,
) -> tuple[UUID, Model]:
    """
    Resolve model_id to a UUID and Model object.

    If model_id_or_name is a UUID, looks up the model.
    If it's a string model name, looks up by name or auto-creates it.

    Returns:
        Tuple of (model_uuid, model_object)

    Raises:
        HTTPException if model not found (for UUID) or creation fails
    """
    # Check if it's already a UUID
    if isinstance(model_id_or_name, UUID):
        model = await supabase.get_model(model_id_or_name)
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model {model_id_or_name} not found",
            )
        return model_id_or_name, model

    # It's a string - try to parse as UUID first
    try:
        model_uuid = UUID(model_id_or_name)
        model = await supabase.get_model(model_uuid)
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model {model_id_or_name} not found",
            )
        return model_uuid, model
    except ValueError:
        # Not a valid UUID - treat as model name
        pass

    # Look up by name
    model = await supabase.get_model_by_name(model_id_or_name)
    if model:
        return model.id, model

    # Auto-create the model
    provider = _infer_provider_from_model_name(model_id_or_name)
    model_create = ModelCreate(
        name=model_id_or_name,
        provider=provider,
    )

    try:
        model = await supabase.create_model(model_create)
        return model.id, model
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to auto-create model '{model_id_or_name}': {str(e)}",
        )


# ============================================================================
# Batch Execution Endpoints
# ============================================================================


@router.get("/batches", response_model=PaginatedResponse)
async def list_batch_executions(
    model_id: UUID | None = Query(None, description="Filter by model ID"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    supabase: SupabaseService = Depends(get_supabase),
) -> PaginatedResponse:
    """
    List batch executions with optional filters.
    
    Returns batch executions (groups of runs) with pagination.
    """
    offset = (page - 1) * page_size
    batches, total = await supabase.list_batch_executions(
        model_id=model_id,
        status=status_filter,
        limit=page_size,
        offset=offset,
    )
    
    total_pages = (total + page_size - 1) // page_size
    
    return PaginatedResponse(
        items=batches,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/batches/{batch_id}", response_model=BatchExecutionWithRuns)
async def get_batch_execution(
    batch_id: UUID,
    supabase: SupabaseService = Depends(get_supabase),
) -> BatchExecutionWithRuns:
    """
    Get a batch execution by ID with all associated runs.
    
    Returns detailed information about the batch and all runs within it.
    """
    batch = await supabase.get_batch_execution_with_runs(batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch execution {batch_id} not found",
        )
    return batch


@router.delete("/batches/{batch_id}", status_code=status.HTTP_200_OK)
async def delete_batch_execution(
    batch_id: UUID,
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Delete a batch execution.

    Only allows deletion of batches with no runs or only failed/cancelled runs.
    """
    batch = await supabase.get_batch_execution_with_runs(batch_id)
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Batch execution {batch_id} not found",
        )

    # Check if batch can be deleted (no completed runs)
    completed_runs = [r for r in batch.runs if r.status == "completed"]
    if completed_runs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete batch with {len(completed_runs)} completed runs",
        )

    # Delete the batch (cascade will handle runs)
    supabase.client.table("batch_executions").delete().eq("id", str(batch_id)).execute()

    return {"deleted": str(batch_id), "message": "Batch execution deleted"}


# ============================================================================
# Individual Run Endpoints
# ============================================================================


@router.get("", response_model=PaginatedResponse)
async def list_runs(
    model_id: UUID | None = Query(None, description="Filter by model ID"),
    scenario_id: str | None = Query(None, description="Filter by scenario ID"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    supabase: SupabaseService = Depends(get_supabase),
) -> PaginatedResponse:
    """
    List benchmark runs with optional filters.
    
    Supports pagination and filtering by model, scenario, or status.
    """
    offset = (page - 1) * page_size
    runs, total = await supabase.list_runs(
        model_id=model_id,
        scenario_id=scenario_id,
        status=status_filter,
        limit=page_size,
        offset=offset,
    )
    
    total_pages = (total + page_size - 1) // page_size
    
    return PaginatedResponse(
        items=runs,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/{run_id}/cancel", response_model=JobStatus, status_code=status.HTTP_200_OK)
async def cancel_run(
    run_id: UUID,
    supabase: SupabaseService = Depends(get_supabase),
) -> JobStatus:
    """
    Cancel a running or pending benchmark run.
    
    If the run is currently executing, attempts to cancel the task.
    The run status will be updated to 'cancelled'.
    """
    try:
        # Get current run status
        run = await supabase.get_run(run_id)
        if not run:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Run {run_id} not found",
            )
        
        # Check if run can be cancelled
        if run.status in ("completed", "failed", "cancelled"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot cancel run with status '{run.status}'",
            )
        
        # Try to cancel the task if it's running
        task_cancelled = False
        try:
            task_cancelled = cancel_task(run_id)
        except Exception as e:
            # If task cancellation fails, still mark as cancelled in DB
            print(f"Task cancellation failed for {run_id}: {e}")
        
        # Mark as cancelled in database
        try:
            await supabase.cancel_run(run_id)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to cancel run in database: {str(e)}",
            )
        
        return JobStatus(
            run_id=run_id,
            status="cancelled",
            message="Run cancelled successfully" if task_cancelled else "Run marked as cancelled (task will stop on next check)",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error cancelling run: {str(e)}",
        )


@router.get("/{run_id}", response_model=Run)
async def get_run(
    run_id: UUID,
    detailed: bool = Query(False, description="Include detailed status information"),
    supabase: SupabaseService = Depends(get_supabase),
) -> Run:
    """
    Get a benchmark run by ID.
    
    Use ?detailed=true to include additional status information.
    Returns progress_message in metadata if available.
    """
    run = await supabase.get_run(run_id)
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run {run_id} not found",
        )
    return run


@router.post("/check-stuck", status_code=status.HTTP_200_OK)
async def check_stuck_runs(
    max_age_minutes: int = Query(30, ge=1, description="Mark runs as stuck if running longer than this"),
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Check for runs that have been running too long and mark them as failed.
    
    Useful for cleaning up stuck runs.
    """
    # Get all running runs
    runs, _ = await supabase.list_runs(status="running", limit=1000, offset=0)
    
    stuck_runs = []
    cutoff_time = datetime.utcnow() - timedelta(minutes=max_age_minutes)
    
    for run in runs:
        if run.started_at and run.started_at < cutoff_time:
            # Mark as failed
            error_msg = f"Run marked as stuck after running for more than {max_age_minutes} minutes"
            await supabase.fail_run(run.id, error_msg)
            stuck_runs.append(str(run.id))
    
    return {
        "stuck_runs_found": len(stuck_runs),
        "stuck_run_ids": stuck_runs,
        "message": f"Marked {len(stuck_runs)} run(s) as failed"
    }


@router.post("/fix-batch-statuses", status_code=status.HTTP_200_OK)
async def fix_batch_statuses(
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Fix batch execution statuses that are stuck in 'pending' state.

    Scans all batch executions and updates their status based on run completions.
    Use this to fix historical data after the batch status bug fix.
    """
    # Get all batch executions that aren't completed
    batches_response = (
        supabase.client.table("batch_executions")
        .select("id, status")
        .neq("status", "completed")
        .execute()
    )

    fixed_batches = []
    for batch in batches_response.data:
        batch_id = batch["id"]
        old_status = batch["status"]

        # Update batch progress (this will compute and set the correct status)
        await supabase.update_batch_execution_progress(batch_id)

        # Check if status changed
        updated_batch = await supabase.get_batch_execution(batch_id)
        if updated_batch and updated_batch.status != old_status:
            fixed_batches.append({
                "batch_id": batch_id,
                "old_status": old_status,
                "new_status": updated_batch.status,
            })

    return {
        "batches_checked": len(batches_response.data),
        "batches_fixed": len(fixed_batches),
        "fixed_batches": fixed_batches,
        "message": f"Fixed {len(fixed_batches)} batch(es) status"
    }


@router.get("/status/summary", response_model=RunStatusSummary)
async def get_status_summary(
    limit: int = Query(10, ge=1, le=50, description="Number of recent runs to return"),
    supabase: SupabaseService = Depends(get_supabase),
) -> RunStatusSummary:
    """
    Get summary of run statuses.
    
    Returns counts by status, recent runs, and queue depth.
    """
    # Get all runs to compute status counts
    all_runs, total = await supabase.list_runs(limit=10000, offset=0)
    
    # Count by status
    counts_by_status: dict[str, int] = {
        "pending": 0,
        "running": 0,
        "completed": 0,
        "failed": 0,
        "cancelled": 0,
    }
    
    for run in all_runs:
        status_key = run.status
        if status_key in counts_by_status:
            counts_by_status[status_key] += 1
        else:
            counts_by_status[status_key] = 1
    
    # Get recent runs
    recent_runs, _ = await supabase.list_runs(limit=limit, offset=0)
    
    # Queue depth = pending + running
    queue_depth = counts_by_status.get("pending", 0) + counts_by_status.get("running", 0)
    
    return RunStatusSummary(
        counts_by_status=counts_by_status,
        total_runs=total,
        recent_runs=recent_runs,
        queue_depth=queue_depth,
    )


@router.get("/passed", response_model=PaginatedResponse)
async def get_passed_runs(
    model_id: UUID | None = Query(None, description="Filter by model ID"),
    scenario_id: str | None = Query(None, description="Filter by scenario ID"),
    intensity: float | None = Query(None, ge=0.0, le=1.0, description="Filter by intensity"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
    supabase: SupabaseService = Depends(get_supabase),
) -> PaginatedResponse:
    """
    Get only passed/completed runs.
    
    Returns runs with status='completed' and passed=true.
    Supports filtering by model, scenario, and intensity.
    """
    offset = (page - 1) * page_size
    
    # Get completed runs
    runs, total = await supabase.list_runs(
        model_id=model_id,
        scenario_id=scenario_id,
        status="completed",
        limit=10000,  # Get all to filter by passed
        offset=0,
    )
    
    # Filter to only passed runs
    passed_runs = [run for run in runs if run.passed is True]
    
    # Apply intensity filter if provided
    if intensity is not None:
        passed_runs = [run for run in passed_runs if abs(run.intensity - intensity) < 0.001]
    
    # Apply pagination
    total_passed = len(passed_runs)
    paginated_runs = passed_runs[offset : offset + page_size]
    total_pages = (total_passed + page_size - 1) // page_size
    
    return PaginatedResponse(
        items=paginated_runs,
        total=total_passed,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("", response_model=JobStatus, status_code=status.HTTP_202_ACCEPTED)
async def create_run(
    request: RunCreate,
    background_tasks: BackgroundTasks,
    supabase: SupabaseService = Depends(get_supabase),
    settings: Settings = Depends(get_settings),
) -> JobStatus:
    """
    Create and start a new benchmark run.

    The benchmark executes asynchronously in the background.
    Returns immediately with the run ID for status polling.

    model_id can be either:
    - A UUID for an existing model in the database
    - A model name string (e.g., "moonshotai/kimi-k2") which will be auto-created if needed
    """
    # Resolve model (auto-creates if needed)
    model_uuid, model = await _resolve_model_id(request.model_id, supabase)

    # Update request with resolved UUID for downstream processing
    request.model_id = model_uuid
    
    # Validate scenario exists
    scenario = await supabase.get_scenario(request.scenario_id)
    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario {request.scenario_id} not found",
        )
    
    # Create a single-item batch execution for consistency
    batch = await supabase.create_batch_execution(
        model_id=request.model_id,
        scenario_ids=[request.scenario_id],
        intensities=[request.intensity],
        trials_per_intensity=1,
        total_runs=1,
    )
    
    # Create the run record
    try:
        run = await supabase.create_run(request)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    
    # Link run to batch execution
    await supabase.update_run_batch_execution(run.id, batch.id)
    
    # Queue the benchmark execution (task will self-register)
    background_tasks.add_task(
        execute_benchmark,
        run_id=run.id,
        model_name=model.name,
        scenario_id=request.scenario_id,
        seed=run.seed,
        intensity=request.intensity,
    )
    
    return JobStatus(
        run_id=run.id,
        status="pending",
        message="Benchmark queued for execution",
    )


@router.post("/batch", response_model=list[JobStatus], status_code=status.HTTP_202_ACCEPTED)
async def create_batch_runs(
    request: RunBatchCreate,
    background_tasks: BackgroundTasks,
    supabase: SupabaseService = Depends(get_supabase),
    settings: Settings = Depends(get_settings),
) -> list[JobStatus]:
    """
    Create multiple benchmark runs.

    Creates runs for:
    - All specified scenarios (or all if empty)
    - All specified intensities
    - Specified number of trials per intensity

    model_id can be either:
    - A UUID for an existing model in the database
    - A model name string (e.g., "moonshotai/kimi-k2") which will be auto-created if needed
    """
    try:
        # Resolve model (auto-creates if needed)
        model_uuid, model = await _resolve_model_id(request.model_id, supabase)

        # Update request with resolved UUID for downstream processing
        request.model_id = model_uuid
        
        # Get scenarios
        if request.scenario_ids:
            scenario_ids = request.scenario_ids
        else:
            scenarios = await supabase.list_scenarios()
            scenario_ids = [s.id for s in scenarios]
        
        # Validate intensities
        for intensity in request.intensities:
            if intensity < 0 or intensity > 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid intensity {intensity}. Must be between 0 and 1.",
                )
        
        # Calculate total runs
        total_runs = len(scenario_ids) * len(request.intensities) * request.trials_per_intensity
        
        # Create batch execution
        batch = await supabase.create_batch_execution(
            model_id=request.model_id,
            scenario_ids=scenario_ids,
            intensities=request.intensities,
            trials_per_intensity=request.trials_per_intensity,
            total_runs=total_runs,
        )
        
        # Find the max trial_index for this model to avoid duplicates
        # This allows re-running benchmarks by auto-incrementing trial indices
        existing_runs = (
            supabase.client.table("benchmark_runs")
            .select("trial_index")
            .eq("model_id", str(request.model_id))
            .order("trial_index", desc=True)
            .limit(1)
            .execute()
        )
        trial_offset = 0
        if existing_runs.data:
            trial_offset = existing_runs.data[0]["trial_index"] + 1

        # Create runs
        job_statuses = []
        runs_created = 0
        runs_skipped = 0

        for scenario_id in scenario_ids:
            scenario = await supabase.get_scenario(scenario_id)
            if not scenario:
                continue

            for intensity in request.intensities:
                for trial in range(request.trials_per_intensity):
                    actual_trial_index = trial_offset + trial
                    run_create = RunCreate(
                        model_id=request.model_id,
                        scenario_id=scenario_id,
                        seed=scenario.seed + actual_trial_index,  # Vary seed per trial
                        intensity=intensity,
                        trial_index=actual_trial_index,
                    )
                    
                    try:
                        run = await supabase.create_run(run_create)
                        
                        # Link run to batch execution
                        await supabase.update_run_batch_execution(run.id, batch.id)
                        
                        # Queue the benchmark execution (task will self-register)
                        background_tasks.add_task(
                            execute_benchmark,
                            run_id=run.id,
                            model_name=model.name,
                            scenario_id=scenario_id,
                            seed=run.seed,
                            intensity=intensity,
                        )
                        
                        job_statuses.append(JobStatus(
                            run_id=run.id,
                            status="pending",
                            message=f"Queued: {scenario_id} @ {intensity:.0%} trial {actual_trial_index}",
                        ))
                        runs_created += 1

                    except ValueError as e:
                        # Skip runs that already exist (shouldn't happen with trial_offset)
                        if "already" in str(e).lower():
                            runs_skipped += 1
                            job_statuses.append(JobStatus(
                                run_id=batch.id,  # Use batch ID as placeholder
                                status="skipped",
                                message=f"Skipped (exists): {scenario_id} @ {intensity:.0%} trial {actual_trial_index}",
                            ))
                        else:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail=str(e),
                            )
        
        # Update batch execution total_runs to reflect actual runs created
        if runs_created < total_runs:
            # Update the batch to reflect actual number of runs (sync call, no await)
            supabase.client.table("batch_executions").update(
                {"total_runs": runs_created}
            ).eq("id", str(batch.id)).execute()

        # If no runs were created (all skipped), delete the empty batch and return error
        if runs_created == 0:
            supabase.client.table("batch_executions").delete().eq("id", str(batch.id)).execute()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"All {runs_skipped} runs already exist for this model. No new batch created.",
            )

        return job_statuses
        
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        # Catch any other errors and return proper error response
        import traceback
        error_detail = f"{type(e).__name__}: {str(e)}"
        print(f"Error creating batch runs: {error_detail}")
        print(traceback.format_exc())
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=error_detail,
        )
