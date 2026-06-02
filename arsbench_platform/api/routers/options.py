"""Options router for ARSBench API."""

from fastapi import APIRouter, Depends, Response

from ..schemas import OptionsResponse
from ..services.supabase import SupabaseService, get_supabase

router = APIRouter(prefix="/options", tags=["options"])

# Cache TTLs for HTTP headers (in seconds)
OPTIONS_CACHE_TTL = 60  # 1 minute


@router.get("", response_model=OptionsResponse)
async def get_options(
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> OptionsResponse:
    """
    Get all available options for creating benchmark runs.

    Returns:
    - Available models (with IDs)
    - Available scenarios (with IDs)
    - Standard fault intensities
    - Recommended trial counts
    """
    response.headers["Cache-Control"] = f"public, max-age={OPTIONS_CACHE_TTL}"
    models = await supabase.list_models(active_only=True)
    scenarios = await supabase.list_scenarios()

    return OptionsResponse(
        models=models,
        scenarios=scenarios,
        standard_intensities=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
        recommended_trial_counts=[1, 3, 5, 8, 10],
    )
