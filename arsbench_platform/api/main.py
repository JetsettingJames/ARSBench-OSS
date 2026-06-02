"""Main FastAPI application for ARSBench API."""

import traceback
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .routers import (
    methodology_router,
    metrics_router,
    models_router,
    options_router,
    runs_router,
    scenarios_router,
)

settings = get_settings()

app = FastAPI(
    title="ARSBench API",
    description="""
    ARSBench - Agent Resilience Score Benchmark API
    
    This API provides access to benchmark results, metrics, and the ability
    to trigger new benchmark runs for AI agent resilience testing.
    
    ## Features
    
    - **Models**: View and manage LLM models under test
    - **Runs**: View benchmark run history and trigger new runs
    - **Metrics**: Access stress curves, resilience AUC, and behavioral metrics
    - **Methodology**: Documentation for each metric type
    
    ## Authentication
    
    Most endpoints are publicly readable. Admin endpoints (creating models,
    triggering runs) require an `X-Admin-Token` header.
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handler for better error messages
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch all unhandled exceptions and return proper error responses."""
    error_detail = f"{type(exc).__name__}: {str(exc)}"
    print(f"Unhandled exception: {error_detail}")
    print(traceback.format_exc())
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": error_detail,
            "type": type(exc).__name__,
        },
    )


# Include routers
app.include_router(models_router)
app.include_router(scenarios_router)
app.include_router(options_router)
app.include_router(runs_router)
app.include_router(metrics_router)
app.include_router(methodology_router)


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "ARSBench API",
        "version": "1.0.0",
        "docs": "/docs",
        "description": "Agent Resilience Score Benchmark API",
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}
