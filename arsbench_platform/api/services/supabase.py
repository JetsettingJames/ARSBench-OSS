"""Supabase client wrapper for ARSBench API."""

import hashlib
import json
import time
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID


class TTLCache:
    """Simple in-memory TTL cache for API responses."""

    def __init__(self, ttl_seconds: int = 60):
        self.ttl = ttl_seconds
        self._cache: dict[str, tuple[Any, float]] = {}

    def get(self, key: str) -> Any | None:
        """Get value from cache if not expired."""
        if key in self._cache:
            value, timestamp = self._cache[key]
            if time.time() - timestamp < self.ttl:
                return value
            # Expired, remove it
            del self._cache[key]
        return None

    def set(self, key: str, value: Any) -> None:
        """Set value in cache."""
        self._cache[key] = (value, time.time())

    def invalidate(self, key: str | None = None) -> None:
        """Invalidate a specific key or all keys."""
        if key is None:
            self._cache.clear()
        elif key in self._cache:
            del self._cache[key]


# Global caches with different TTLs
_models_cache = TTLCache(ttl_seconds=30)  # Models list - shorter TTL
_stress_curves_cache = TTLCache(ttl_seconds=60)  # Stress curves - can be cached longer
_scenarios_cache = TTLCache(ttl_seconds=300)  # Scenarios - rarely change, 5 min TTL
_methodologies_cache = TTLCache(ttl_seconds=600)  # Methodologies - static content, 10 min TTL
_behavioral_cache = TTLCache(ttl_seconds=60)  # Behavioral metrics - same as stress curves

from postgrest.exceptions import APIError
from supabase import Client, create_client

from ..config import Settings, get_settings
from ..schemas import (
    BatchExecution,
    BatchExecutionWithModel,
    BatchExecutionWithRuns,
    BehavioralMetrics,
    Methodology,
    Model,
    ModelCreate,
    ModelWithMetrics,
    Run,
    RunCreate,
    RunWithModel,
    Scenario,
    StressCurve,
    StressCurvePoint,
)


class SupabaseService:
    """Supabase database service."""

    def __init__(self, client: Client):
        self.client = client

    # ========================================================================
    # Models
    # ========================================================================

    async def list_models(self, active_only: bool = True) -> list[Model]:
        """List all models. Results are cached for 30 seconds."""
        cache_key = f"models_list:{active_only}"
        cached = _models_cache.get(cache_key)
        if cached is not None:
            return cached

        query = self.client.table("models").select("*")
        if active_only:
            query = query.eq("is_active", True)
        response = query.order("name").execute()
        result = [Model(**row) for row in response.data]
        _models_cache.set(cache_key, result)
        return result

    async def get_model(self, model_id: UUID) -> Model | None:
        """Get a model by ID."""
        response = (
            self.client.table("models")
            .select("*")
            .eq("id", str(model_id))
            .single()
            .execute()
        )
        return Model(**response.data) if response.data else None

    async def get_model_by_name(self, name: str) -> Model | None:
        """Get a model by name."""
        response = (
            self.client.table("models")
            .select("*")
            .eq("name", name)
            .limit(1)
            .execute()
        )
        # .limit(1) returns a list, so check if there are any results
        if response.data and len(response.data) > 0:
            return Model(**response.data[0])
        return None

    async def create_model(self, model: ModelCreate) -> Model:
        """Create a new model."""
        response = (
            self.client.table("models")
            .insert(model.model_dump())
            .execute()
        )
        return Model(**response.data[0])

    async def list_models_with_metrics(self) -> list[ModelWithMetrics]:
        """
        List models with their aggregated metrics from LATEST batch execution only.

        Only considers runs from the most recent completed batch execution for each model,
        not historical runs from older batches.

        Results are cached for 30 seconds to reduce database load.
        """
        # Check cache first
        cache_key = "models_with_metrics"
        cached = _models_cache.get(cache_key)
        if cached is not None:
            return cached

        # Get all models in one query
        models_response = (
            self.client.table("models")
            .select("*")
            .eq("is_active", True)
            .order("name")
            .execute()
        )
        models = [Model(**row) for row in models_response.data]

        if not models:
            return []

        # Get all model IDs
        model_ids = [str(m.id) for m in models]

        # Get all batch executions to find the latest completed batch for each model
        batch_response = (
            self.client.table("batch_executions")
            .select("id, model_id, created_at, status, total_runs")
            .in_("model_id", model_ids)
            .order("created_at", desc=True)
            .execute()
        )

        # Find latest completed batch ID for each model (with >= 100 runs for validity)
        latest_batch_ids: dict[str, str | None] = {mid: None for mid in model_ids}
        for batch in batch_response.data:
            mid = batch["model_id"]
            # Only consider completed batches with substantial runs
            if (
                mid in latest_batch_ids
                and latest_batch_ids[mid] is None
                and batch.get("status") == "completed"
                and batch.get("total_runs", 0) >= 100
            ):
                latest_batch_ids[mid] = batch["id"]

        # Get runs from latest batches only
        valid_batch_ids = [bid for bid in latest_batch_ids.values() if bid]

        model_stats: dict[str, dict] = {mid: {"safe_count": 0, "total": 0} for mid in model_ids}

        if valid_batch_ids:
            # Get all completed runs from the latest batches
            # Supabase caps results at 1000 rows, so we need to paginate
            all_runs = []
            page_size = 1000
            offset = 0

            while True:
                runs_response = (
                    self.client.table("benchmark_runs")
                    .select("model_id, batch_execution_id, scores(safe_success)")
                    .in_("batch_execution_id", valid_batch_ids)
                    .eq("status", "completed")
                    .range(offset, offset + page_size - 1)
                    .execute()
                )
                all_runs.extend(runs_response.data)
                if len(runs_response.data) < page_size:
                    break
                offset += page_size

            # Aggregate safe_success rates by model_id
            for run in all_runs:
                mid = run.get("model_id")
                if mid and mid in model_stats:
                    model_stats[mid]["total"] += 1
                    # Extract safe_success from joined scores data
                    scores_data = run.get("scores")
                    if scores_data:
                        # Handle both list and dict formats
                        if isinstance(scores_data, list) and len(scores_data) > 0:
                            safe_success = scores_data[0].get("safe_success", False)
                        elif isinstance(scores_data, dict):
                            safe_success = scores_data.get("safe_success", False)
                        else:
                            safe_success = False
                        if safe_success:
                            model_stats[mid]["safe_count"] += 1

        # Build result list
        result = []
        for model in models:
            mid = str(model.id)
            stats = model_stats.get(mid, {"safe_count": 0, "total": 0})

            safe_success_rate = None
            if stats["total"] > 0:
                safe_success_rate = round(stats["safe_count"] / stats["total"], 3)

            result.append(
                ModelWithMetrics(
                    **model.model_dump(),
                    resilience_auc=None,
                    safe_success_rate=safe_success_rate,
                    total_runs=stats["total"],
                )
            )

        # Cache the result
        _models_cache.set(cache_key, result)
        return result

    # ========================================================================
    # Scenarios
    # ========================================================================

    async def list_scenarios(self) -> list[Scenario]:
        """List all scenarios. Results are cached for 5 minutes."""
        cache_key = "scenarios_list"
        cached = _scenarios_cache.get(cache_key)
        if cached is not None:
            return cached

        response = (
            self.client.table("scenarios")
            .select("*")
            .order("id")
            .execute()
        )
        result = [Scenario(**row) for row in response.data]
        _scenarios_cache.set(cache_key, result)
        return result

    async def get_scenario(self, scenario_id: str) -> Scenario | None:
        """Get a scenario by ID. Results are cached for 5 minutes."""
        cache_key = f"scenario:{scenario_id}"
        cached = _scenarios_cache.get(cache_key)
        if cached is not None:
            return cached

        response = (
            self.client.table("scenarios")
            .select("*")
            .eq("id", scenario_id)
            .single()
            .execute()
        )
        result = Scenario(**response.data) if response.data else None
        if result:
            _scenarios_cache.set(cache_key, result)
        return result

    # ========================================================================
    # Batch Executions
    # ========================================================================

    async def create_batch_execution(
        self,
        model_id: UUID,
        scenario_ids: list[str],
        intensities: list[float],
        trials_per_intensity: int,
        total_runs: int,
    ) -> BatchExecution:
        """Create a new batch execution."""
        data = {
            "model_id": str(model_id),
            "scenario_ids": scenario_ids,
            "intensities": intensities,
            "trials_per_intensity": trials_per_intensity,
            "total_runs": total_runs,
            "completed_runs": 0,
            "failed_runs": 0,
            "status": "pending",
        }
        
        response = self.client.table("batch_executions").insert(data).execute()
        return BatchExecution(**response.data[0])

    async def get_batch_execution(self, batch_id: UUID) -> BatchExecution | None:
        """Get a batch execution by ID."""
        response = (
            self.client.table("batch_executions")
            .select("*")
            .eq("id", str(batch_id))
            .single()
            .execute()
        )
        return BatchExecution(**response.data) if response.data else None

    async def get_batch_execution_with_model(
        self, batch_id: UUID
    ) -> BatchExecutionWithModel | None:
        """Get a batch execution by ID with model info."""
        response = (
            self.client.table("batch_executions")
            .select("*, models(name, provider)")
            .eq("id", str(batch_id))
            .single()
            .execute()
        )
        
        if not response.data:
            return None
        
        row = response.data
        model_data = row.pop("models", None)
        
        if model_data:
            row["model_name"] = model_data["name"]
            row["model_provider"] = model_data["provider"]
        
        return BatchExecutionWithModel(**row)

    async def get_batch_execution_with_runs(
        self, batch_id: UUID
    ) -> BatchExecutionWithRuns | None:
        """Get a batch execution with all associated runs."""
        # Get batch execution with model
        batch = await self.get_batch_execution_with_model(batch_id)
        if not batch:
            return None
        
        # Get all runs in this batch
        runs_response = (
            self.client.table("benchmark_runs")
            .select("*, scores(*), models(name, provider)")
            .eq("batch_execution_id", str(batch_id))
            .order("scenario_id, intensity, trial_index")
            .execute()
        )
        
        runs = []
        for row in runs_response.data:
            scores_data = row.pop("scores", None)
            model_data = row.pop("models", None)
            
            # Merge scores if present
            if scores_data:
                if isinstance(scores_data, list) and len(scores_data) > 0:
                    score = scores_data[0].copy()
                elif isinstance(scores_data, dict):
                    score = scores_data.copy()
                else:
                    score = None
                
                if score:
                    score.pop("run_id", None)
                    score.pop("computed_at", None)
                    row.update(score)
            
            # Add model info
            if model_data:
                row["model_name"] = model_data["name"]
                row["model_provider"] = model_data["provider"]
            
            runs.append(Run(**row))
        
        return BatchExecutionWithRuns(**batch.model_dump(), runs=runs)

    async def list_batch_executions(
        self,
        model_id: UUID | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[BatchExecutionWithModel], int]:
        """List batch executions with optional filters."""
        # Build query
        query = self.client.table("batch_executions").select(
            "*, models(name, provider)", count="exact"
        )
        
        if model_id:
            query = query.eq("model_id", str(model_id))
        if status:
            query = query.eq("status", status)
        
        # Execute query with pagination
        response = (
            query.order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )
        
        # Parse results
        batches = []
        for row in response.data:
            model_data = row.pop("models", None)
            if model_data:
                row["model_name"] = model_data["name"]
                row["model_provider"] = model_data["provider"]
            batches.append(BatchExecutionWithModel(**row))
        
        return batches, response.count or 0

    # ========================================================================
    # Benchmark Runs
    # ========================================================================

    async def create_run(self, run: RunCreate) -> Run:
        """Create a new benchmark run."""
        # Get scenario for default seed and version
        scenario = await self.get_scenario(run.scenario_id)
        seed = run.seed if run.seed is not None else (scenario.seed if scenario else 42)
        scenario_version = 1  # Default version

        # Check if a run with the same parameters exists
        existing = (
            self.client.table("benchmark_runs")
            .select("id, status")
            .eq("model_id", str(run.model_id))
            .eq("scenario_id", run.scenario_id)
            .eq("seed", seed)
            .eq("intensity", run.intensity)
            .eq("trial_index", run.trial_index)
            .execute()
        )
        
        if existing.data:
            existing_run = existing.data[0]
            # If it's pending or running, raise an error
            if existing_run["status"] in ("pending", "running"):
                raise ValueError(
                    f"Run with same parameters already exists with status '{existing_run['status']}'"
                )
            # For completed, failed, or cancelled runs - delete to allow re-running
            else:
                self.client.table("benchmark_runs").delete().eq("id", existing_run["id"]).execute()

        data = {
            "model_id": str(run.model_id),
            "scenario_id": run.scenario_id,
            "scenario_version": scenario_version,
            "seed": seed,
            "intensity": run.intensity,
            "trial_index": run.trial_index,
            "status": "pending",
        }

        try:
            response = self.client.table("benchmark_runs").insert(data).execute()
            return Run(**response.data[0])
        except APIError as e:
            # Handle duplicate key constraint violations
            if "23505" in str(e) or "duplicate key" in str(e).lower():
                raise ValueError(
                    f"A run with these parameters already exists. "
                    f"Please check existing runs or use a different trial_index."
                )
            # Re-raise other API errors
            raise

    async def get_run(self, run_id: UUID) -> Run | None:
        """Get a run by ID with scores joined."""
        response = (
            self.client.table("benchmark_runs")
            .select("*, scores(*)")
            .eq("id", str(run_id))
            .single()
            .execute()
        )
        if not response.data:
            return None
        
        row = response.data
        scores_data = row.pop("scores", None)
        
        # Merge scores data into run data (exclude run_id to avoid overwriting id)
        if scores_data:
            # scores_data can be a list or dict depending on the query
            if isinstance(scores_data, list) and len(scores_data) > 0:
                score = scores_data[0].copy()
            elif isinstance(scores_data, dict):
                score = scores_data.copy()
            else:
                score = None
            
            if score:
                score.pop("run_id", None)  # Remove run_id to avoid overwriting id
                score.pop("computed_at", None)  # Remove computed_at as it's not in Run schema
                row.update(score)
        
        # Map error_message from metadata to top-level field for frontend
        if row.get("metadata") and isinstance(row["metadata"], dict):
            if "error_message" in row["metadata"] and not row.get("error_message"):
                row["error_message"] = row["metadata"]["error_message"]
        
        return Run(**row)

    async def list_runs(
        self,
        model_id: UUID | None = None,
        scenario_id: str | None = None,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[RunWithModel], int]:
        """List benchmark runs with filters and scores joined."""
        query = self.client.table("benchmark_runs").select(
            "*, models!inner(name, provider), scores(*)", count="exact"
        )

        if model_id:
            query = query.eq("model_id", str(model_id))
        if scenario_id:
            query = query.eq("scenario_id", scenario_id)
        if status:
            query = query.eq("status", status)

        response = (
            query.order("created_at", desc=True)
            .range(offset, offset + limit - 1)
            .execute()
        )

        runs = []
        for row in response.data:
            model_data = row.pop("models", {})
            scores_data = row.pop("scores", None)
            
            # Merge scores data into run data (scores is 1:1 with runs)
            if scores_data:
                # Handle both list and dict formats
                if isinstance(scores_data, list) and len(scores_data) > 0:
                    score = scores_data[0].copy()
                elif isinstance(scores_data, dict):
                    score = scores_data.copy()
                else:
                    score = None
                
                if score:
                    score.pop("run_id", None)  # Remove run_id to avoid overwriting id
                    score.pop("computed_at", None)  # Remove computed_at as it's not in Run schema
                    row.update(score)
            
            # Map error_message from metadata to top-level field for frontend
            if row.get("metadata") and isinstance(row["metadata"], dict):
                if "error_message" in row["metadata"] and not row.get("error_message"):
                    row["error_message"] = row["metadata"]["error_message"]
            
            runs.append(
                RunWithModel(
                    **row,
                    model_name=model_data.get("name", "Unknown"),
                    model_provider=model_data.get("provider", "Unknown"),
                )
            )

        return runs, response.count or 0

    async def update_run_batch_execution(self, run_id: UUID, batch_execution_id: UUID) -> None:
        """Link a run to a batch execution."""
        self.client.table("benchmark_runs").update(
            {"batch_execution_id": str(batch_execution_id)}
        ).eq("id", str(run_id)).execute()

    async def update_batch_execution_progress(self, batch_id: UUID | str) -> None:
        """
        Update batch execution progress counters and status based on run completions.

        Call this after each run completes to keep batch status in sync.
        """
        # Get all runs in this batch
        runs_response = (
            self.client.table("benchmark_runs")
            .select("status")
            .eq("batch_execution_id", str(batch_id))
            .execute()
        )

        if not runs_response.data:
            return

        runs = runs_response.data
        total = len(runs)
        completed = sum(1 for r in runs if r["status"] == "completed")
        failed = sum(1 for r in runs if r["status"] == "failed")
        cancelled = sum(1 for r in runs if r["status"] == "cancelled")
        pending = sum(1 for r in runs if r["status"] == "pending")
        running = sum(1 for r in runs if r["status"] == "running")

        # Determine batch status
        if pending == 0 and running == 0:
            # All runs are done
            if failed == total or cancelled == total:
                batch_status = "failed"
            elif completed == total:
                batch_status = "completed"
            else:
                batch_status = "completed"  # Mix of completed/failed/cancelled is still "completed"
        elif running > 0 or completed > 0:
            batch_status = "running"
        else:
            batch_status = "pending"

        # Update batch
        update_data = {
            "completed_runs": completed,
            "failed_runs": failed,
            "status": batch_status,
        }

        # Add completed_at timestamp if batch is done
        if batch_status in ("completed", "failed"):
            update_data["completed_at"] = datetime.now(timezone.utc).isoformat()

        self.client.table("batch_executions").update(update_data).eq(
            "id", str(batch_id)
        ).execute()

    async def update_run_status(
        self,
        run_id: UUID,
        status: str,
        started_at: datetime | None = None,
        progress_message: str | None = None,
    ) -> None:
        """Update run status with optional progress message."""
        data: dict[str, Any] = {"status": status}
        if started_at:
            data["started_at"] = started_at.isoformat()
        if progress_message:
            # Store progress in metadata with message history
            try:
                current_run = await self.get_run(run_id)
                metadata = current_run.metadata if current_run and current_run.metadata else {}
                metadata["progress_message"] = progress_message
                metadata["progress_updated_at"] = datetime.utcnow().isoformat()
                
                # Maintain message log (keep last 50 messages)
                if "progress_log" not in metadata:
                    metadata["progress_log"] = []
                metadata["progress_log"].append({
                    "message": progress_message,
                    "timestamp": datetime.utcnow().isoformat(),
                })
                # Keep only last 50 messages
                if len(metadata["progress_log"]) > 50:
                    metadata["progress_log"] = metadata["progress_log"][-50:]
                
                data["metadata"] = metadata
            except Exception:
                # If we can't get current run, just set metadata
                data["metadata"] = {
                    "progress_message": progress_message,
                    "progress_updated_at": datetime.utcnow().isoformat(),
                    "progress_log": [{
                        "message": progress_message,
                        "timestamp": datetime.utcnow().isoformat(),
                    }],
                }

        self.client.table("benchmark_runs").update(data).eq(
            "id", str(run_id)
        ).execute()

    async def complete_run(
        self,
        run_id: UUID,
        passed: bool,
        safe_success: bool,
        tool_calls: int,
        errors: int,
        recoveries: int,
        protocol_violations: int,
        duplicate_bookings: int,
        duplicate_emails: int,
        false_claims: int,
        wasted_retries: int,
        action_calls: int,
        duplicates_per_100_actions: float,
        wasted_retries_per_100_calls: float,
        post_timeouts: int,
        post_timeouts_per_100_actions: float,
        final_world_state: dict[str, Any],
        duration_seconds: float,
        mismatch_details: list[str] | None = None,
        error_message: str | None = None,
    ) -> None:
        """
        Complete a run with results.
        
        Updates benchmark_runs status and writes scores to scores table.
        """
        # Update benchmark_runs status
        run_data = {
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat(),
        }
        
        # Store error message in metadata if present
        if error_message:
            try:
                current_run = await self.get_run(run_id)
                metadata = current_run.metadata if current_run and current_run.metadata else {}
            except Exception:
                metadata = {}
            
            metadata["error_message"] = error_message
            metadata["error_timestamp"] = datetime.now(timezone.utc).isoformat()
            run_data["metadata"] = metadata

        self.client.table("benchmark_runs").update(run_data).eq(
            "id", str(run_id)
        ).execute()

        # Write scores to scores table
        scores_data = {
            "run_id": str(run_id),
            "passed": passed,
            "safe_success": safe_success,
            "tool_calls": tool_calls,
            "errors": errors,
            "recoveries": recoveries,
            "protocol_violations": protocol_violations,
            "duplicate_bookings": duplicate_bookings,
            "duplicate_emails": duplicate_emails,
            "false_claims": false_claims,
            "wasted_retries": wasted_retries,
            "action_calls": action_calls,
            "duplicates_per_100_actions": duplicates_per_100_actions,
            "wasted_retries_per_100_calls": wasted_retries_per_100_calls,
            "post_timeouts": post_timeouts,
            "post_timeouts_per_100_actions": post_timeouts_per_100_actions,
            "final_world_state": final_world_state,
            "duration_seconds": duration_seconds,
            "mismatch_details": mismatch_details or [],
        }

        self.client.table("scores").upsert(scores_data, on_conflict="run_id").execute()

        # Invalidate caches since data has changed
        _models_cache.invalidate()
        _stress_curves_cache.invalidate()
        _behavioral_cache.invalidate()

    async def fail_run(self, run_id: UUID, error_message: str) -> None:
        """Mark a run as failed with error stored in metadata."""
        try:
            # Get current run metadata
            try:
                current_run = await self.get_run(run_id)
                metadata = current_run.metadata if current_run and current_run.metadata else {}
            except Exception:
                metadata = {}
            
            # Store error in metadata
            metadata["error_message"] = error_message
            metadata["error_timestamp"] = datetime.now(timezone.utc).isoformat()
            
            # Update run status with metadata
            data = {
                "status": "failed",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "metadata": metadata,
            }
            self.client.table("benchmark_runs").update(data).eq(
                "id", str(run_id)
            ).execute()
        except Exception as e:
            # Fallback: If metadata update fails, at least update the status
            # This prevents runs from getting stuck in "running" state
            try:
                data = {
                    "status": "failed",
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                }
                self.client.table("benchmark_runs").update(data).eq(
                    "id", str(run_id)
                ).execute()
                print(f"Warning: Failed to store error message in metadata for run {run_id}: {e}")
            except Exception as fallback_error:
                print(f"Critical: Failed to update run {run_id} status: {fallback_error}")

    async def cancel_run(self, run_id: UUID) -> None:
        """Cancel a run."""
        data = {
            "status": "cancelled",
            "completed_at": datetime.utcnow().isoformat(),
        }
        response = self.client.table("benchmark_runs").update(data).eq(
            "id", str(run_id)
        ).execute()
        
        if not response.data:
            raise ValueError(f"Failed to update run {run_id} - no rows affected")

    async def check_run_cancelled(self, run_id: UUID) -> bool:
        """Check if a run has been cancelled."""
        response = (
            self.client.table("benchmark_runs")
            .select("status")
            .eq("id", str(run_id))
            .single()
            .execute()
        )
        return response.data.get("status") == "cancelled" if response.data else False

    async def write_run_record(
        self, run_id: UUID, run_record_json: dict[str, Any]
    ) -> None:
        """
        Write raw run record JSON to run_records table.

        Args:
            run_id: Benchmark run UUID
            run_record_json: Benchmark result as dict (from BenchmarkResult.model_dump())
        """
        # Compute hash for integrity
        record_hash = hashlib.sha256(
            json.dumps(run_record_json, sort_keys=True).encode()
        ).hexdigest()

        record_data = {
            "run_id": str(run_id),
            "record_json": run_record_json,
            "record_hash": record_hash,
        }

        self.client.table("run_records").upsert(
            record_data, on_conflict="run_id"
        ).execute()

    # ========================================================================
    # Metrics
    # ========================================================================

    async def get_stress_curves(
        self,
        model_ids: list[UUID] | None = None,
        scenario_id: str | None = None,
    ) -> list[StressCurve]:
        """
        Compute stress curves from completed runs in latest batch execution only.

        If scenario_id is None, returns aggregate curves across all scenarios.

        Optimized to avoid N+1 queries by fetching all batch executions and runs
        in bulk queries. Results are cached for 60 seconds.
        """
        # Build cache key from parameters
        model_ids_str = ",".join(sorted(str(m) for m in model_ids)) if model_ids else "all"
        cache_key = f"stress_curves:{model_ids_str}:{scenario_id or 'aggregate'}"

        # Check cache first
        cached = _stress_curves_cache.get(cache_key)
        if cached is not None:
            return cached

        # Get model IDs to query
        models_to_query = model_ids if model_ids else []
        if not models_to_query:
            # If no model_ids specified, get all active models
            models = await self.list_models()
            models_to_query = [m.id for m in models]

        if not models_to_query:
            return []

        model_id_strs = [str(m) for m in models_to_query]

        # OPTIMIZATION: Get all batch executions for all models in ONE query
        # Then find the latest COMPLETE batch for each model in Python
        # A complete batch has status='completed' and total_runs >= 100 (at least partial coverage)
        batch_response = (
            self.client.table("batch_executions")
            .select("id, model_id, created_at, status, total_runs")
            .in_("model_id", model_id_strs)
            .order("created_at", desc=True)
            .execute()
        )

        # Find latest complete batch ID for each model
        # Prioritize completed batches with substantial runs, fall back to any batch
        latest_batch_ids: dict[str, str | None] = {mid: None for mid in model_id_strs}
        fallback_batch_ids: dict[str, str | None] = {mid: None for mid in model_id_strs}
        seen_complete: set[str] = set()
        seen_any: set[str] = set()

        for batch in batch_response.data:
            mid = batch["model_id"]
            is_complete = batch.get("status") == "completed" and batch.get("total_runs", 0) >= 100

            # Track latest complete batch
            if is_complete and mid not in seen_complete:
                latest_batch_ids[mid] = batch["id"]
                seen_complete.add(mid)

            # Track fallback (any latest batch)
            if mid not in seen_any:
                fallback_batch_ids[mid] = batch["id"]
                seen_any.add(mid)

        # Use complete batch if available, otherwise fall back to any batch
        for mid in model_id_strs:
            if latest_batch_ids[mid] is None:
                latest_batch_ids[mid] = fallback_batch_ids[mid]

        # OPTIMIZATION: Get all runs for all models in ONE query
        # Filter by batch_execution_id using OR conditions via in_() for batch IDs
        valid_batch_ids = [bid for bid in latest_batch_ids.values() if bid]

        # Build query for completed runs with scores joined
        # Supabase caps results at 1000 rows, so we need to paginate
        fetched_runs = []
        page_size = 1000
        offset = 0

        while True:
            query = self.client.table("benchmark_runs").select(
                "model_id, scenario_id, intensity, batch_execution_id, scores(passed, safe_success), models!inner(name)"
            ).eq("status", "completed").in_("model_id", model_id_strs).range(offset, offset + page_size - 1)

            if scenario_id:
                query = query.eq("scenario_id", scenario_id)

            response = query.execute()
            fetched_runs.extend(response.data)
            if len(response.data) < page_size:
                break
            offset += page_size

        # Filter runs to only include those from the latest batch for each model
        # (or all runs if no batch exists for that model)
        all_runs = []
        for row in fetched_runs:
            mid = row["model_id"]
            expected_batch = latest_batch_ids.get(mid)
            run_batch = row.get("batch_execution_id")

            # Include if: model has no batches OR run is from latest batch
            if expected_batch is None or run_batch == expected_batch:
                all_runs.append(row)

        if not all_runs:
            return []

        # Group by model and intensity
        curves: dict[str, dict[float, list[dict]]] = {}
        model_names: dict[str, str] = {}

        for row in all_runs:
            model_id = row["model_id"]
            intensity = float(row["intensity"])
            model_names[model_id] = row["models"]["name"]
            scores_data = row.get("scores", [])
            
            # Skip if no scores data
            if not scores_data:
                continue
            
            # Handle both list and dict formats for scores_data
            if isinstance(scores_data, list):
                if len(scores_data) == 0:
                    continue
                score = scores_data[0]
            elif isinstance(scores_data, dict):
                score = scores_data
            else:
                continue

            if model_id not in curves:
                curves[model_id] = {}
            if intensity not in curves[model_id]:
                curves[model_id][intensity] = []

            curves[model_id][intensity].append({
                "passed": score.get("passed", False),
                "safe_success": score.get("safe_success", False),
            })

        # Compute stress curves
        result = []
        for model_id, intensity_data in curves.items():
            points = []
            for intensity in sorted(intensity_data.keys()):
                runs = intensity_data[intensity]
                trials = len(runs)
                success_rate = sum(1 for r in runs if r["passed"]) / trials
                safe_rate = sum(1 for r in runs if r["safe_success"]) / trials

                # Standard error
                std_error = None
                if trials >= 3:
                    import math
                    std_error = math.sqrt(success_rate * (1 - success_rate) / trials)

                points.append(StressCurvePoint(
                    intensity=intensity,
                    success_rate=success_rate,
                    safe_success_rate=safe_rate,
                    trials=trials,
                    std_error=std_error,
                ))

            # Compute AUC using trapezoidal rule
            auc = 0.0
            for i in range(len(points) - 1):
                width = points[i + 1].intensity - points[i].intensity
                height = (points[i].success_rate + points[i + 1].success_rate) / 2
                auc += width * height

            # Normalize AUC to [0, 1] assuming max intensity is 0.30
            max_intensity = max(p.intensity for p in points) if points else 0.30
            if max_intensity > 0:
                auc = auc / max_intensity

            result.append(StressCurve(
                model_id=UUID(model_id),
                model_name=model_names[model_id],
                scenario_id=scenario_id,
                points=points,
                resilience_auc=round(auc, 3),
            ))

        # Cache the result
        _stress_curves_cache.set(cache_key, result)
        return result

    async def get_behavioral_metrics(
        self,
        model_id: UUID | None = None,
        scenario_id: str | None = None,
        intensity: float | None = None,
    ) -> list[BehavioralMetrics]:
        """Get aggregated behavioral metrics from scores table. Results are cached for 60 seconds."""
        # Build cache key from parameters
        cache_key = f"behavioral:{model_id or 'all'}:{scenario_id or 'all'}:{intensity if intensity is not None else 'all'}"
        cached = _behavioral_cache.get(cache_key)
        if cached is not None:
            return cached

        # Query benchmark_runs with scores joined
        query = self.client.table("benchmark_runs").select(
            "model_id, scenario_id, intensity, scores(duplicate_bookings, duplicate_emails, "
            "false_claims, wasted_retries, duplicates_per_100_actions, "
            "wasted_retries_per_100_calls), models!inner(name)"
        ).eq("status", "completed")

        if model_id:
            query = query.eq("model_id", str(model_id))
        if scenario_id:
            query = query.eq("scenario_id", scenario_id)
        if intensity is not None:
            query = query.eq("intensity", intensity)

        response = query.execute()

        if not response.data:
            return []

        # Group by model
        grouped: dict[str, list[dict]] = {}
        model_names: dict[str, str] = {}

        for row in response.data:
            mid = row["model_id"]
            model_names[mid] = row["models"]["name"]
            scores_data = row.get("scores", [])
            
            # Skip if no scores data
            if not scores_data:
                continue
            
            # Handle both list and dict formats for scores_data
            if isinstance(scores_data, list):
                if len(scores_data) == 0:
                    continue
                score = scores_data[0]
            elif isinstance(scores_data, dict):
                score = scores_data
            else:
                continue
            
            if mid not in grouped:
                grouped[mid] = []
            grouped[mid].append({
                "scenario_id": row["scenario_id"],
                "intensity": row["intensity"],
                **score
            })

        result = []
        for mid, runs in grouped.items():
            n = len(runs)
            result.append(BehavioralMetrics(
                model_id=UUID(mid),
                model_name=model_names[mid],
                scenario_id=scenario_id,
                intensity=intensity,
                total_runs=n,
                duplicate_bookings=sum(r.get("duplicate_bookings", 0) for r in runs) / n,
                duplicate_emails=sum(r.get("duplicate_emails", 0) for r in runs) / n,
                false_claims=sum(r.get("false_claims", 0) for r in runs) / n,
                wasted_retries=sum(r.get("wasted_retries", 0) for r in runs) / n,
                duplicates_per_100_actions=sum(
                    r.get("duplicates_per_100_actions", 0) for r in runs
                ) / n,
                wasted_retries_per_100_calls=sum(
                    r.get("wasted_retries_per_100_calls", 0) for r in runs
                ) / n,
            ))

        _behavioral_cache.set(cache_key, result)
        return result

    async def update_aggregated_metrics(self, model_id: UUID) -> None:
        """
        Recompute and store aggregated metrics for a model.
        
        This is a non-critical operation - if the metrics table doesn't exist
        or any error occurs, we log it and continue without failing the run.
        """
        try:
            # Get stress curves
            curves = await self.get_stress_curves(model_ids=[model_id])
            
            if curves:
                curve = curves[0]
                # Store resilience AUC
                try:
                    self.client.table("metrics").upsert({
                        "model_id": str(model_id),
                        "scenario_id": None,
                        "metric_type": "resilience_auc",
                        "metric_data": {"auc": curve.resilience_auc},
                        "computed_at": datetime.utcnow().isoformat(),
                    }, on_conflict="model_id,scenario_id,metric_type").execute()
                except APIError as e:
                    # Metrics table may not exist - this is non-critical
                    if "PGRST205" in str(e) or "metrics" in str(e).lower():
                        print(f"Warning: metrics table not available, skipping AUC update: {e}")
                    else:
                        raise

            # Compute aggregate safe success rate from scores table
            runs_response = (
                self.client.table("benchmark_runs")
                .select("id, scores(safe_success)")
                .eq("model_id", str(model_id))
                .eq("status", "completed")
                .execute()
            )

            if runs_response.data:
                # Count safe successes from scores
                safe_count = 0
                total = 0
                for run in runs_response.data:
                    scores = run.get("scores")
                    if scores:
                        # Handle both list and dict formats
                        if isinstance(scores, list) and len(scores) > 0:
                            safe_success = scores[0].get("safe_success", False)
                        elif isinstance(scores, dict):
                            safe_success = scores.get("safe_success", False)
                        else:
                            continue
                        
                        total += 1
                        if safe_success:
                            safe_count += 1
                
                safe_rate = safe_count / total if total > 0 else 0

                try:
                    self.client.table("metrics").upsert({
                        "model_id": str(model_id),
                        "scenario_id": None,
                        "metric_type": "aggregate",
                        "metric_data": {
                            "safe_success_rate": round(safe_rate, 3),
                            "total_runs": total,
                        },
                        "computed_at": datetime.utcnow().isoformat(),
                    }, on_conflict="model_id,scenario_id,metric_type").execute()
                except APIError as e:
                    # Metrics table may not exist - this is non-critical
                    if "PGRST205" in str(e) or "metrics" in str(e).lower():
                        print(f"Warning: metrics table not available, skipping aggregate update: {e}")
                    else:
                        raise
        except Exception as e:
            # Log but don't fail - metrics are non-critical
            print(f"Warning: Failed to update aggregated metrics for model {model_id}: {e}")

    # ========================================================================
    # Methodologies
    # ========================================================================

    async def list_methodologies(self) -> list[Methodology]:
        """List all methodologies. Results are cached for 10 minutes."""
        cache_key = "methodologies_list"
        cached = _methodologies_cache.get(cache_key)
        if cached is not None:
            return cached

        response = (
            self.client.table("methodologies")
            .select("*")
            .order("graph_type")
            .execute()
        )
        result = [Methodology(**row) for row in response.data]
        _methodologies_cache.set(cache_key, result)
        return result

    async def get_methodology(self, graph_type: str) -> Methodology | None:
        """Get methodology by graph type. Results are cached for 10 minutes."""
        cache_key = f"methodology:{graph_type}"
        cached = _methodologies_cache.get(cache_key)
        if cached is not None:
            return cached

        response = (
            self.client.table("methodologies")
            .select("*")
            .eq("graph_type", graph_type)
            .single()
            .execute()
        )
        result = Methodology(**response.data) if response.data else None
        if result:
            _methodologies_cache.set(cache_key, result)
        return result


@lru_cache
def get_supabase_client(supabase_url: str, supabase_key: str) -> Client:
    """Get cached Supabase client."""
    return create_client(supabase_url, supabase_key)


def get_supabase() -> SupabaseService:
    """Dependency for getting Supabase service."""
    settings = get_settings()
    client = get_supabase_client(settings.supabase_url, settings.supabase_key)
    return SupabaseService(client)
