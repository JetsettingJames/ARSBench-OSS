"""Supabase integration for writing benchmark results."""

import hashlib
import json
from pathlib import Path
from typing import Any
from uuid import UUID

from arsbench.scenarios.loader import ScenarioLoader
from arsbench.tracing.benchmark_result import BenchmarkResult


class SupabaseIntegration:
    """Integration with Supabase database for storing benchmark results."""

    def __init__(self, supabase_client: Any):
        """
        Initialize Supabase integration.

        Args:
            supabase_client: Supabase client instance from supabase-py
        """
        self.client = supabase_client

    def _compute_content_hash(self, user_prompt: str, success_criteria: dict[str, Any]) -> str:
        """
        Compute content hash for scenario versioning.

        Args:
            user_prompt: Scenario user prompt
            success_criteria: Success criteria dict

        Returns:
            SHA256 hash as hex string
        """
        content = json.dumps(
            {"user_prompt": user_prompt, "success_criteria": success_criteria},
            sort_keys=True,
        )
        return hashlib.sha256(content.encode()).hexdigest()

    def _compute_record_hash(self, record_json: dict[str, Any]) -> str:
        """
        Compute hash of run record JSON for integrity checking.

        Args:
            record_json: Run record as dict

        Returns:
            SHA256 hash as hex string
        """
        content = json.dumps(record_json, sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()

    def get_or_create_model(self, model_name: str) -> UUID:
        """
        Get or create a model in the database.

        Args:
            model_name: Model name (e.g., "gpt-4o")

        Returns:
            Model UUID
        """
        # Try to get existing model
        response = (
            self.client.table("models")
            .select("id")
            .eq("name", model_name)
            .single()
            .execute()
        )

        if response.data:
            return UUID(response.data["id"])

        # Infer provider from model name
        provider = "openai"
        if model_name.startswith("claude"):
            provider = "anthropic"
        elif model_name.startswith("gemini"):
            provider = "google"

        # Extract version if present (e.g., "gpt-4o-2024-08-06")
        version = None
        if "-" in model_name:
            parts = model_name.split("-")
            if len(parts) >= 3 and parts[-1].count("-") == 2:
                version = parts[-1]

        # Create new model
        response = (
            self.client.table("models")
            .insert(
                {
                    "name": model_name,
                    "provider": provider,
                    "version": version,
                    "is_active": True,
                    "metadata": {},
                }
            )
            .execute()
        )

        return UUID(response.data[0]["id"])

    def ensure_scenario_exists(
        self, scenario_id: str, scenarios_dir: Path | None = None
    ) -> dict[str, Any]:
        """
        Ensure scenario exists in database, creating or updating if needed.

        Args:
            scenario_id: Scenario ID (e.g., "s001")
            scenarios_dir: Optional scenarios directory (defaults to pack_v1)

        Returns:
            Dict with scenario_id, scenario_version, content_hash
        """
        # Load scenario from file
        if scenarios_dir is None:
            # Default to pack_v1
            scenarios_dir = (
                Path(__file__).parent.parent.parent / "arsbench" / "scenarios" / "pack_v1"
            )

        loader = ScenarioLoader(scenarios_dir=scenarios_dir)
        scenario = loader.load_scenario(scenario_id)

        # Compute content hash
        success_criteria = scenario.success.model_dump() if hasattr(scenario.success, "model_dump") else scenario.success
        content_hash = self._compute_content_hash(scenario.user_prompt, success_criteria)

        # Check if scenario exists with this hash
        response = (
            self.client.table("scenarios")
            .select("id, scenario_version, content_hash")
            .eq("id", scenario_id)
            .eq("content_hash", content_hash)
            .maybe_single()
            .execute()
        )

        if response.data:
            # Scenario exists with same hash, return existing version
            return {
                "scenario_id": scenario_id,
                "scenario_version": response.data["scenario_version"],
                "content_hash": content_hash,
            }

        # Check if scenario exists with different hash (new version)
        response = (
            self.client.table("scenarios")
            .select("scenario_version")
            .eq("id", scenario_id)
            .order("scenario_version", desc=True)
            .limit(1)
            .execute()
        )

        if response.data:
            # Increment version
            new_version = response.data[0]["scenario_version"] + 1
        else:
            # First version
            new_version = 1

        # Prepare scenario data
        world_state = scenario.world_state.model_dump() if hasattr(scenario.world_state, "model_dump") else scenario.world_state
        success_criteria_dict = scenario.success.model_dump() if hasattr(scenario.success, "model_dump") else success_criteria
        budgets = scenario.budgets.model_dump() if scenario.budgets and hasattr(scenario.budgets, "model_dump") else (scenario.budgets if scenario.budgets else {})

        scenario_data = {
            "id": scenario_id,
            "name": scenario.name,
            "user_prompt": scenario.user_prompt,
            "world_state": world_state,
            "success_criteria": success_criteria_dict,
            "scenario_version": new_version,
            "content_hash": content_hash,
            "pack": "pack_v1",  # Could be extracted from path
            "tags": [],
            "budgets": budgets,
            "is_active": True,
        }

        # Upsert scenario
        self.client.table("scenarios").upsert(scenario_data, on_conflict="id").execute()

        return {
            "scenario_id": scenario_id,
            "scenario_version": new_version,
            "content_hash": content_hash,
        }

    def create_benchmark_run(
        self,
        model_id: UUID,
        scenario_id: str,
        scenario_version: int,
        seed: int,
        intensity: float,
        trial_index: int = 0,
    ) -> UUID:
        """
        Create a benchmark run record.

        Args:
            model_id: Model UUID
            scenario_id: Scenario ID
            scenario_version: Scenario version at run time
            seed: Random seed
            intensity: Fault intensity (0.0-1.0)
            trial_index: Trial index for multiple trials

        Returns:
            Run UUID
        """
        # Check for existing run (enforce uniqueness)
        response = (
            self.client.table("benchmark_runs")
            .select("id")
            .eq("model_id", str(model_id))
            .eq("scenario_id", scenario_id)
            .eq("seed", seed)
            .eq("intensity", intensity)
            .eq("trial_index", trial_index)
            .maybe_single()
            .execute()
        )

        if response.data:
            # Run already exists, return existing ID
            return UUID(response.data["id"])

        # Create new run
        run_data = {
            "model_id": str(model_id),
            "scenario_id": scenario_id,
            "scenario_version": scenario_version,
            "seed": seed,
            "intensity": intensity,
            "trial_index": trial_index,
            "status": "completed",  # We're writing after completion
            "completed_at": "now()",
        }

        response = self.client.table("benchmark_runs").insert(run_data).execute()

        return UUID(response.data[0]["id"])

    def write_scores(self, run_id: UUID, run_record: BenchmarkResult) -> None:
        """
        Write scores/metrics to scores table.

        Args:
            run_id: Benchmark run UUID
            run_record: Run record with all metrics
        """
        scores_data = {
            "run_id": str(run_id),
            "passed": run_record.passed,
            "safe_success": run_record.safe_success,
            "tool_calls": run_record.tool_calls,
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
            "final_world_state": run_record.final_world_state,
            "duration_seconds": run_record.duration_seconds,
            "mismatch_details": run_record.mismatch_details,
        }

        self.client.table("scores").upsert(scores_data, on_conflict="run_id").execute()

    def _write_run_record_json(self, run_id: UUID, run_record: BenchmarkResult) -> None:
        """
        Write raw run record JSON to run_records table (internal helper).

        Args:
            run_id: Benchmark run UUID
            run_record: Run record to store
        """
        record_json = run_record.model_dump()
        record_hash = self._compute_record_hash(record_json)

        record_data = {
            "run_id": str(run_id),
            "record_json": record_json,
            "record_hash": record_hash,
        }

        self.client.table("run_records").upsert(record_data, on_conflict="run_id").execute()

    def write_run_events(self, run_id: UUID, trace_path: Path) -> None:
        """
        Write run events from trace.jsonl to run_events table (optional).

        Args:
            run_id: Benchmark run UUID
            trace_path: Path to trace.jsonl file
        """
        if not trace_path or not trace_path.exists():
            return

        events = []
        with open(trace_path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, start=1):
                if not line.strip():
                    continue

                try:
                    event = json.loads(line)
                    # Extract relevant fields
                    events.append({
                        "run_id": str(run_id),
                        "event_index": line_num - 1,
                        "event_type": event.get("event_type", ""),
                        "tool_name": event.get("tool_name"),
                        "args_json": event.get("args") if "args" in event else None,
                        "args_hash": event.get("args_hash"),
                        "result_json": event.get("response") if "response" in event else None,
                        "success": event.get("success"),
                        "error": event.get("error"),
                        "fault_type": event.get("fault_type"),
                        "timestamp": event.get("timestamp"),
                        "metadata": event.get("metadata", {}),
                    })
                except json.JSONDecodeError:
                    # Skip invalid JSON lines
                    continue

        if events:
            # Insert events in batches (Supabase has limits)
            batch_size = 1000
            for i in range(0, len(events), batch_size):
                batch = events[i : i + batch_size]
                self.client.table("run_events").insert(batch).execute()

    def write_run_record(
        self, run_record: BenchmarkResult, trace_path: Path | None = None
    ) -> UUID:
        """
        Write a complete run record to Supabase (main entry point).

        This method:
        1. Ensures model exists
        2. Ensures scenario exists (with versioning)
        3. Creates benchmark run
        4. Writes scores
        5. Writes run record JSON
        6. Optionally writes run events

        Args:
            run_record: Run record to write
            trace_path: Optional path to trace.jsonl

        Returns:
            Run UUID
        """
        # Get or create model
        if not run_record.model_name:
            raise ValueError("run_record.model_name is required")

        model_id = self.get_or_create_model(run_record.model_name)

        # Ensure scenario exists
        scenario_info = self.ensure_scenario_exists(run_record.scenario_id)

        # Create benchmark run
        run_id = self.create_benchmark_run(
            model_id=model_id,
            scenario_id=run_record.scenario_id,
            scenario_version=scenario_info["scenario_version"],
            seed=run_record.seed,
            intensity=run_record.intensity,
            trial_index=run_record.metadata.get("trial_index", 0),
        )

        # Write scores
        self.write_scores(run_id, run_record)

        # Write run record JSON
        self._write_run_record_json(run_id, run_record)

        # Optionally write events
        if trace_path:
            self.write_run_events(run_id, trace_path)

        return run_id
