"""API routers for ARSBench."""

from .methodology import router as methodology_router
from .metrics import router as metrics_router
from .models import router as models_router
from .options import router as options_router
from .runs import router as runs_router
from .scenarios import router as scenarios_router

__all__ = [
    "models_router",
    "options_router",
    "runs_router",
    "metrics_router",
    "methodology_router",
    "scenarios_router",
]
