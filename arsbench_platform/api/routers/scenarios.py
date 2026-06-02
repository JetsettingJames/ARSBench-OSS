"""Scenarios router for ARSBench API."""

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..schemas import Scenario
from ..services.supabase import SupabaseService, get_supabase

router = APIRouter(prefix="/scenarios", tags=["scenarios"])

# Cache TTLs for HTTP headers (in seconds)
SCENARIOS_CACHE_TTL = 300  # 5 minutes


@router.get("", response_model=list[Scenario])
async def list_scenarios(
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[Scenario]:
    """
    List all benchmark scenarios.

    Returns scenario definitions including prompts and success criteria.
    """
    response.headers["Cache-Control"] = f"public, max-age={SCENARIOS_CACHE_TTL}"
    return await supabase.list_scenarios()


@router.get("/{scenario_id}", response_model=Scenario)
async def get_scenario(
    scenario_id: str,
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> Scenario:
    """Get a scenario by ID."""
    scenario = await supabase.get_scenario(scenario_id)
    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario {scenario_id} not found",
        )
    response.headers["Cache-Control"] = f"public, max-age={SCENARIOS_CACHE_TTL}"
    return scenario
