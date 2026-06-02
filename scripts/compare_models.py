#!/usr/bin/env python3
"""Compare models using the ARSBench API."""

import argparse
import sys
from typing import Any
from uuid import UUID

import httpx
from rich.console import Console
from rich.table import Table

console = Console()


def get_api_base_url() -> str:
    """Get API base URL from environment or use default."""
    import os
    
    return os.getenv("ARSBENCH_API_URL", "http://localhost:8000")


def fetch_models(api_url: str) -> list[dict[str, Any]]:
    """Fetch all models from the API."""
    try:
        response = httpx.get(f"{api_url}/models", timeout=30.0)
        response.raise_for_status()
        return response.json()
    except httpx.RequestError as e:
        console.print(f"[red]Error connecting to API:[/red] {e}")
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        console.print(f"[red]API error:[/red] {e.response.status_code} - {e.response.text}")
        sys.exit(1)


def fetch_comparison(api_url: str, metric: str = "resilience_auc", scenario_id: str | None = None) -> dict[str, Any]:
    """Fetch comparison data from the API."""
    try:
        params = {"metric": metric}
        if scenario_id:
            params["scenario_id"] = scenario_id
        
        response = httpx.get(f"{api_url}/metrics/comparison", params=params, timeout=30.0)
        response.raise_for_status()
        return response.json()
    except httpx.RequestError as e:
        console.print(f"[red]Error connecting to API:[/red] {e}")
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        console.print(f"[red]API error:[/red] {e.response.status_code} - {e.response.text}")
        sys.exit(1)


def fetch_passed_runs(api_url: str, model_id: UUID | None = None) -> list[dict[str, Any]]:
    """Fetch passed runs from the API."""
    try:
        params = {}
        if model_id:
            params["model_id"] = str(model_id)
        
        response = httpx.get(f"{api_url}/runs/passed", params=params, timeout=30.0)
        response.raise_for_status()
        data = response.json()
        return data.get("items", [])
    except httpx.RequestError as e:
        console.print(f"[red]Error connecting to API:[/red] {e}")
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        console.print(f"[red]API error:[/red] {e.response.status_code} - {e.response.text}")
        sys.exit(1)


def format_value(value: float | None) -> str:
    """Format a metric value for display."""
    if value is None:
        return "[dim]N/A[/dim]"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def compare_models(
    model_names: list[str] | None = None,
    metric: str = "resilience_auc",
    scenario_id: str | None = None,
    api_url: str | None = None,
) -> None:
    """Compare models and display results."""
    if api_url is None:
        api_url = get_api_base_url()
    
    # Fetch models
    models = fetch_models(api_url)
    
    # Filter by model names if provided
    if model_names:
        models = [m for m in models if m.get("name") in model_names]
        if not models:
            console.print(f"[red]No models found matching: {', '.join(model_names)}[/red]")
            sys.exit(1)
    
    # Fetch comparison data
    comparison = fetch_comparison(api_url, metric=metric, scenario_id=scenario_id)
    
    # Create table
    table = Table(title=f"Model Comparison - {metric.replace('_', ' ').title()}")
    table.add_column("Rank", style="cyan", justify="right")
    table.add_column("Model Name", style="green")
    table.add_column("Provider", style="blue")
    table.add_column("Value", style="yellow", justify="right")
    
    # Sort models by value (descending)
    model_data = {}
    for model_info in comparison.get("models", []):
        model_data[model_info["name"]] = model_info
    
    # Match with fetched models to get provider info
    for idx, model in enumerate(models, 1):
        name = model.get("name", "Unknown")
        provider = model.get("provider", "Unknown")
        value = None
        
        if name in model_data:
            value = model_data[name].get("value")
        
        table.add_row(
            str(idx),
            name,
            provider,
            format_value(value),
        )
    
    console.print(table)
    
    # Show summary
    if scenario_id:
        console.print(f"\n[dim]Scenario: {scenario_id}[/dim]")
    else:
        console.print("\n[dim]Aggregate across all scenarios[/dim]")


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Compare models using the ARSBench API",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--models",
        nargs="+",
        help="Model names to compare (default: all models)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Compare all models (default behavior)",
    )
    parser.add_argument(
        "--metric",
        default="resilience_auc",
        choices=["resilience_auc", "safe_success_rate", "total_runs"],
        help="Metric to compare (default: resilience_auc)",
    )
    parser.add_argument(
        "--scenario",
        help="Scenario ID to filter by (default: aggregate across all)",
    )
    parser.add_argument(
        "--api-url",
        help="API base URL (default: http://localhost:8000 or ARSBENCH_API_URL env var)",
    )
    
    args = parser.parse_args()
    
    # Determine model list
    model_names = None
    if args.models:
        model_names = args.models
    elif not args.all and not args.models:
        # Default to all if neither --all nor --models specified
        model_names = None
    
    compare_models(
        model_names=model_names,
        metric=args.metric,
        scenario_id=args.scenario,
        api_url=args.api_url,
    )


if __name__ == "__main__":
    main()
