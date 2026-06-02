"""Metrics router for ARSBench API."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from ..schemas import BehavioralMetrics, StressCurve
from ..services.supabase import SupabaseService, get_supabase

router = APIRouter(prefix="/metrics", tags=["metrics"])

# Cache TTLs for HTTP headers (in seconds)
METRICS_CACHE_TTL = 60  # 1 minute


@router.get("/stress-curves", response_model=list[StressCurve])
async def get_stress_curves(
    response: Response,
    model_ids: list[UUID] | None = Query(None, description="Filter by model IDs"),
    scenario_id: str | None = Query(None, description="Filter by scenario ID (null for aggregate)"),
    supabase: SupabaseService = Depends(get_supabase),
) -> list[StressCurve]:
    """
    Get stress curves for models.

    Returns success rate at each fault intensity tested.
    Includes resilience AUC (area under curve).

    If scenario_id is not provided, returns aggregate curves across all scenarios.
    """
    response.headers["Cache-Control"] = f"public, max-age={METRICS_CACHE_TTL}"
    return await supabase.get_stress_curves(
        model_ids=model_ids,
        scenario_id=scenario_id,
    )


@router.get("/behavioral", response_model=list[BehavioralMetrics])
async def get_behavioral_metrics(
    response: Response,
    model_id: UUID | None = Query(None, description="Filter by model ID"),
    scenario_id: str | None = Query(None, description="Filter by scenario ID"),
    intensity: float | None = Query(None, ge=0, le=1, description="Filter by intensity"),
    supabase: SupabaseService = Depends(get_supabase),
) -> list[BehavioralMetrics]:
    """
    Get behavioral metrics (duplicates, wasted retries, false claims).

    Returns aggregated metrics across matching runs.
    """
    response.headers["Cache-Control"] = f"public, max-age={METRICS_CACHE_TTL}"
    return await supabase.get_behavioral_metrics(
        model_id=model_id,
        scenario_id=scenario_id,
        intensity=intensity,
    )


@router.get("/comparison")
async def get_comparison(
    response: Response,
    metric: str = Query("resilience_auc", description="Metric to compare"),
    scenario_id: str | None = Query(None, description="Scenario to compare on"),
    supabase: SupabaseService = Depends(get_supabase),
) -> dict:
    """
    Get comparison data for models on a specific metric.

    Useful for bar charts comparing models.
    """
    response.headers["Cache-Control"] = f"public, max-age={METRICS_CACHE_TTL}"
    models = await supabase.list_models_with_metrics()
    
    comparison = {
        "metric": metric,
        "scenario_id": scenario_id,
        "models": [],
    }
    
    for model in models:
        value = None
        if metric == "resilience_auc":
            value = model.resilience_auc
        elif metric == "safe_success_rate":
            value = model.safe_success_rate
        elif metric == "total_runs":
            value = model.total_runs
        
        if value is not None:
            comparison["models"].append({
                "id": str(model.id),
                "name": model.name,
                "provider": model.provider,
                "value": value,
            })
    
    # Sort by value descending
    comparison["models"].sort(key=lambda x: x["value"] or 0, reverse=True)
    
    return comparison
