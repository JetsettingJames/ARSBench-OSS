"""Methodology router for ARSBench API."""

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..schemas import Methodology
from ..services.supabase import SupabaseService, get_supabase

router = APIRouter(prefix="/methodology", tags=["methodology"])

# Cache TTLs for HTTP headers (in seconds)
METHODOLOGY_CACHE_TTL = 600  # 10 minutes


@router.get("", response_model=list[Methodology])
async def list_methodologies(
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> list[Methodology]:
    """
    List all methodology documentation.

    Returns methodology for each graph/metric type.
    """
    response.headers["Cache-Control"] = f"public, max-age={METHODOLOGY_CACHE_TTL}"
    return await supabase.list_methodologies()


@router.get("/{graph_type}", response_model=Methodology)
async def get_methodology(
    graph_type: str,
    response: Response,
    supabase: SupabaseService = Depends(get_supabase),
) -> Methodology:
    """
    Get methodology for a specific graph type.

    Valid graph types: stress_curve, resilience_auc, safe_success, behavioral, comparison
    """
    methodology = await supabase.get_methodology(graph_type)
    if not methodology:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Methodology for '{graph_type}' not found",
        )
    response.headers["Cache-Control"] = f"public, max-age={METHODOLOGY_CACHE_TTL}"
    return methodology
