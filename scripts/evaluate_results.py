#!/usr/bin/env python3
"""Comprehensive evaluation of benchmark results with SafeSuccess metrics, CIs, and behavioral analysis."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from arsbench.evaluation.stress_curves import (
    bootstrap_auc_ci,
    bootstrap_auc_difference_ci,
    compute_stress_curve,
    compute_stress_curve_with_ci,
    validate_zero_percent_gate,
)
from arsbench.tracing.run_record import RunRecord
from rich.console import Console
from rich.table import Table

console = Console()


def load_run_records(results_dir: Path, model_name: str) -> list[RunRecord]:
    """Load all RunRecord objects from a model's result directory."""
    records = []
    
    # Try loading from aggregated results JSON first
    results_json = results_dir / f"{model_name}_results.json"
    if results_json.exists():
        with open(results_json, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Extract run records from the JSON structure
        if "run_records" in data:
            for record_data in data["run_records"]:
                try:
                    records.append(RunRecord.model_validate(record_data))
                except Exception as e:
                    console.print(f"[yellow]Warning:[/yellow] Failed to parse record: {e}")
                    continue
    
    # Also try loading from individual run directories
    pattern = f"{model_name}_*"
    for run_dir in results_dir.glob(pattern):
        if not run_dir.is_dir():
            continue
        
        run_record_path = run_dir / "run_record.json"
        if run_record_path.exists():
            try:
                with open(run_record_path, "r", encoding="utf-8") as f:
                    record = RunRecord.model_validate_json(f.read())
                    records.append(record)
            except Exception as e:
                console.print(f"[yellow]Warning:[/yellow] Failed to load {run_record_path}: {e}")
                continue
    
    return records


def group_records_by_intensity(records: list[RunRecord]) -> dict[float, list[RunRecord]]:
    """Group RunRecords by intensity level."""
    grouped = defaultdict(list)
    for record in records:
        grouped[record.intensity].append(record)
    return dict(grouped)


def audit_benchmark_integrity(
    all_records: dict[str, list[RunRecord]],
    all_metrics: dict[str, dict[str, Any]],
    min_success_rate_at_zero: float = 0.95,
) -> list[str]:
    """
    Audit benchmark results for integrity issues.
    
    Flags scenarios where:
    - 0% Success < threshold (scenario likely unsolvable/broken)
    - Success increases with intensity (curve inversion - red flag)
    - AUC is 0.0 or 1.0 for all models (dead scenarios)
    
    Args:
        all_records: Records per model
        all_metrics: Computed metrics per model
        min_success_rate_at_zero: Minimum expected success rate at 0%
        
    Returns:
        List of issue descriptions
    """
    issues = []
    
    # Group records by scenario across all models
    scenario_records: dict[str, dict[str, list[RunRecord]]] = {}
    for model, records in all_records.items():
        for record in records:
            scenario_id = record.scenario_id
            if scenario_id not in scenario_records:
                scenario_records[scenario_id] = {}
            if model not in scenario_records[scenario_id]:
                scenario_records[scenario_id][model] = []
            scenario_records[scenario_id][model].append(record)
    
    for scenario_id, model_records in scenario_records.items():
        scenario_issues = []
        
        # Check each model for this scenario
        for model, records in model_records.items():
            records_by_int = group_records_by_intensity(records)
            
            # Check 0% success rate
            if 0.0 in records_by_int:
                zero_records = records_by_int[0.0]
                zero_success_rate = sum(1 for r in zero_records if r.passed) / len(zero_records)
                
                if zero_success_rate < min_success_rate_at_zero:
                    scenario_issues.append(
                        f"[{scenario_id}] {model}: 0% Success={zero_success_rate:.0%} < {min_success_rate_at_zero:.0%} threshold (scenario may be broken)"
                    )
            
            # Check for curve inversion (success increases with intensity)
            intensities = sorted(records_by_int.keys())
            if len(intensities) >= 2:
                success_rates = []
                for intensity in intensities:
                    int_records = records_by_int[intensity]
                    rate = sum(1 for r in int_records if r.passed) / len(int_records)
                    success_rates.append(rate)
                
                # Check if success rate increases from 0% to higher intensity
                if success_rates[0] < success_rates[-1] and success_rates[-1] - success_rates[0] > 0.1:
                    scenario_issues.append(
                        f"[{scenario_id}] {model}: Curve inversion detected - success increases from {success_rates[0]:.0%} to {success_rates[-1]:.0%} with fault intensity"
                    )
        
        # Check if scenario is dead (AUC 0 or 1 for all models)
        aucs_for_scenario = []
        for model, records in model_records.items():
            records_by_int = group_records_by_intensity(records)
            if records_by_int:
                curve = compute_stress_curve(records_by_int)
                aucs_for_scenario.append(curve.get("safe_success_auc", 0.0))
        
        if aucs_for_scenario:
            if all(auc == 0.0 for auc in aucs_for_scenario):
                scenario_issues.append(
                    f"[{scenario_id}] AUC=0.0 for all models - scenario is completely broken"
                )
            elif all(auc >= 0.99 for auc in aucs_for_scenario):
                scenario_issues.append(
                    f"[{scenario_id}] AUC~1.0 for all models - scenario provides no signal (too easy)"
                )
        
        issues.extend(scenario_issues)
    
    return issues


def compute_model_metrics(records: list[RunRecord]) -> dict[str, Any]:
    """Compute comprehensive metrics for a model."""
    records_by_intensity = group_records_by_intensity(records)
    
    # Compute stress curve with bootstrap CIs
    stress_curve = compute_stress_curve_with_ci(records_by_intensity, n_bootstrap=1000)
    
    # Validate 0% gate
    zero_gate = validate_zero_percent_gate(records_by_intensity) if records_by_intensity else None
    
    # Aggregate behavioral metrics
    total_duplicates = sum(r.duplicate_bookings + r.duplicate_emails for r in records)
    total_false_claims = sum(r.false_claims for r in records)
    total_wasted_retries = sum(r.wasted_retries for r in records)
    total_action_calls = sum(r.action_calls for r in records)
    total_tool_calls = sum(r.tool_calls for r in records)
    total_post_timeouts = sum(r.post_timeouts for r in records)
    
    # Rate metrics
    duplicates_per_100_actions = (
        (total_duplicates / total_action_calls * 100) if total_action_calls > 0 else 0.0
    )
    wasted_retries_per_100_calls = (
        (total_wasted_retries / total_tool_calls * 100) if total_tool_calls > 0 else 0.0
    )
    post_timeouts_per_100_actions = (
        (total_post_timeouts / total_action_calls * 100) if total_action_calls > 0 else 0.0
    )
    
    # Success rates
    total_runs = len(records)
    safe_success_count = sum(1 for r in records if r.safe_success)
    success_count = sum(1 for r in records if r.passed)
    
    return {
        "stress_curve": stress_curve,
        "zero_gate": zero_gate,
        "total_runs": total_runs,
        "safe_success_rate": safe_success_count / total_runs if total_runs > 0 else 0.0,
        "success_rate": success_count / total_runs if total_runs > 0 else 0.0,
        "total_duplicates": total_duplicates,
        "total_false_claims": total_false_claims,
        "total_wasted_retries": total_wasted_retries,
        "total_action_calls": total_action_calls,
        "total_tool_calls": total_tool_calls,
        "total_post_timeouts": total_post_timeouts,
        "duplicates_per_100_actions": duplicates_per_100_actions,
        "wasted_retries_per_100_calls": wasted_retries_per_100_calls,
        "post_timeouts_per_100_actions": post_timeouts_per_100_actions,
        "safe_success_auc": stress_curve["safe_success_auc"],
        "success_auc": stress_curve["resilience_auc"],
    }


def compare_models(
    metrics_a: dict[str, Any],
    metrics_b: dict[str, Any],
    name_a: str,
    name_b: str,
    records_a: list[RunRecord] | None = None,
    records_b: list[RunRecord] | None = None,
) -> dict[str, Any]:
    """Compare two models and compute difference metrics with bootstrap CI."""
    # Point estimate
    auc_diff = metrics_b["safe_success_auc"] - metrics_a["safe_success_auc"]
    auc_diff_pct = (auc_diff / metrics_a["safe_success_auc"] * 100) if metrics_a["safe_success_auc"] > 0 else 0.0
    
    result = {
        "auc_difference": auc_diff,
        "auc_difference_pct": auc_diff_pct,
        "better_model": name_b if auc_diff > 0 else name_a,
        "improvement": abs(auc_diff_pct),
        "significant": None,
        "ci_lower": None,
        "ci_upper": None,
        "ci_excludes_zero": None,
    }
    
    # Compute bootstrap CI for AUC difference if records provided
    if records_a is not None and records_b is not None:
        records_by_int_a = group_records_by_intensity(records_a)
        records_by_int_b = group_records_by_intensity(records_b)
        
        try:
            diff_ci = bootstrap_auc_difference_ci(
                records_by_int_a,
                records_by_int_b,
                n_bootstrap=1000,
                seed=42,
                use_safe_success=True,
            )
            result["ci_lower"] = diff_ci["diff_ci_lower"]
            result["ci_upper"] = diff_ci["diff_ci_upper"]
            result["ci_excludes_zero"] = diff_ci["significant"]
            result["significant"] = diff_ci["significant"]
        except Exception as e:
            console.print(f"[yellow]Warning:[/yellow] Could not compute bootstrap CI: {e}")
    
    return result


def print_evaluation_report(results_dir: Path, models: list[str]) -> None:
    """Print comprehensive evaluation report."""
    console.print("\n[bold cyan]=" * 80)
    console.print("[bold cyan]ARSBench Comprehensive Evaluation Report[/bold cyan]")
    console.print("[bold cyan]=" * 80 + "\n")
    
    all_metrics = {}
    all_records = {}
    
    # Load and compute metrics for each model
    for model in models:
        console.print(f"[bold]Loading results for {model}...[/bold]")
        records = load_run_records(results_dir, model)
        console.print(f"  Loaded {len(records)} run records")
        
        if not records:
            console.print(f"[red]Warning:[/red] No records found for {model}")
            continue
        
        all_records[model] = records
        all_metrics[model] = compute_model_metrics(records)
    
    if len(all_metrics) < 2:
        console.print("[red]Error:[/red] Need at least 2 models to compare")
        return
    
    # Print individual model metrics
    console.print("\n[bold cyan]" + "=" * 80)
    console.print("[bold cyan]INDIVIDUAL MODEL METRICS[/bold cyan]")
    console.print("[bold cyan]" + "=" * 80 + "\n")
    
    for model, metrics in all_metrics.items():
        console.print(f"[bold green]{model}[/bold green]")
        console.print(f"  Total Runs: {metrics['total_runs']}")
        console.print(f"  SafeSuccess AUC (PRIMARY): {metrics['safe_success_auc']:.4f}")
        stress_curve = metrics['stress_curve']
        if 'safe_success_auc_ci_lower' in stress_curve and stress_curve['safe_success_auc_ci_lower'] is not None:
            ci_lower = stress_curve['safe_success_auc_ci_lower']
            ci_upper = stress_curve['safe_success_auc_ci_upper']
            console.print(f"    95% CI: [{ci_lower:.4f}, {ci_upper:.4f}]")
        console.print(f"  Success AUC (legacy): {metrics['success_auc']:.4f}")
        if 'resilience_auc_ci_lower' in stress_curve and stress_curve['resilience_auc_ci_lower'] is not None:
            ci_lower = stress_curve['resilience_auc_ci_lower']
            ci_upper = stress_curve['resilience_auc_ci_upper']
            console.print(f"    95% CI: [{ci_lower:.4f}, {ci_upper:.4f}]")
        console.print(f"  Overall SafeSuccess Rate: {metrics['safe_success_rate']:.2%}")
        console.print(f"  Overall Success Rate: {metrics['success_rate']:.2%}")
        console.print()
        
        # 0% Gate validation
        zero_gate = metrics['zero_gate']
        console.print(f"  [bold]0% Gate Validation:[/bold]")
        if zero_gate and 'success_rate' in zero_gate and zero_gate['success_rate'] is not None:
            console.print(f"    Pass Rate @ 0%: {zero_gate['success_rate']:.2%}")
            console.print(f"    Duplicates @ 0%: {zero_gate.get('duplicate_count', 0)}")
            console.print(f"    Gate Status: {'✅ PASS' if zero_gate.get('gate_passed', False) else '❌ FAIL'}")
            if not zero_gate.get('gate_passed', False) and 'issues' in zero_gate:
                console.print(f"    Issues: {', '.join(zero_gate['issues'])}")
        else:
            console.print(f"    [yellow]0% gate validation not available[/yellow]")
        console.print()
        
        # Behavioral metrics
        console.print(f"  [bold]Behavioral Metrics (Rates):[/bold]")
        console.print(f"    Duplicates per 100 ACTION calls: {metrics['duplicates_per_100_actions']:.2f}")
        console.print(f"    Wasted retries per 100 tool calls: {metrics['wasted_retries_per_100_calls']:.2f}")
        console.print(f"    Post-timeouts per 100 ACTION calls: {metrics['post_timeouts_per_100_actions']:.2f}")
        console.print()
        
        # Stress curve table
        stress_curve = metrics['stress_curve']
        table = Table(title=f"{model} Stress Curve")
        table.add_column("Intensity", justify="right")
        table.add_column("SafeSuccess Rate", justify="right")
        table.add_column("Success Rate", justify="right")
        table.add_column("Tool Calls (median)", justify="right")
        
        for i, intensity in enumerate(stress_curve['intensities']):
            safe_rate = stress_curve['safe_success_rates'][i]
            success_rate = stress_curve['success_rates'][i]
            tool_calls = stress_curve['median_tool_calls'][i]
            table.add_row(
                f"{intensity:.0%}",
                f"{safe_rate:.2%}",
                f"{success_rate:.2%}",
                f"{tool_calls:.1f}",
            )
        
        console.print(table)
        console.print()
    
    # Model comparison
    console.print("\n[bold cyan]" + "=" * 80)
    console.print("[bold cyan]MODEL COMPARISON[/bold cyan]")
    console.print("[bold cyan]" + "=" * 80 + "\n")
    
    model_names = list(all_metrics.keys())
    comparison = compare_models(
        all_metrics[model_names[0]],
        all_metrics[model_names[1]],
        model_names[0],
        model_names[1],
        records_a=all_records.get(model_names[0]),
        records_b=all_records.get(model_names[1]),
    )
    
    console.print(f"[bold]SafeSuccess AUC Comparison:[/bold]")
    console.print(f"  {model_names[0]}: {all_metrics[model_names[0]]['safe_success_auc']:.4f}")
    console.print(f"  {model_names[1]}: {all_metrics[model_names[1]]['safe_success_auc']:.4f}")
    console.print(f"  ΔAUC: {comparison['auc_difference']:+.4f} ({comparison['auc_difference_pct']:+.1f}%)")
    if comparison['ci_lower'] is not None and comparison['ci_upper'] is not None:
        console.print(f"  95% CI: [{comparison['ci_lower']:+.4f}, {comparison['ci_upper']:+.4f}]")
        if comparison['ci_excludes_zero']:
            console.print(f"  [bold green]CI excludes zero: difference is statistically significant[/bold green]")
        else:
            console.print(f"  [yellow]CI includes zero: difference not statistically significant[/yellow]")
    console.print(f"  [bold green]🏆 {comparison['better_model']} is more resilient![/bold green]")
    console.print()
    
    # Behavioral comparison table
    table = Table(title="Behavioral Metrics Comparison")
    table.add_column("Metric", style="cyan")
    table.add_column(model_names[0], justify="right")
    table.add_column(model_names[1], justify="right")
    table.add_column("Difference", justify="right")
    
    metrics_to_compare = [
        ("Duplicates/100 actions", "duplicates_per_100_actions"),
        ("Wasted retries/100 calls", "wasted_retries_per_100_calls"),
        ("Post-timeouts/100 actions", "post_timeouts_per_100_actions"),
        ("Total duplicates", "total_duplicates"),
        ("Total false claims", "total_false_claims"),
        ("Total wasted retries", "total_wasted_retries"),
    ]
    
    for metric_name, metric_key in metrics_to_compare:
        val_a = all_metrics[model_names[0]][metric_key]
        val_b = all_metrics[model_names[1]][metric_key]
        diff = val_b - val_a
        table.add_row(
            metric_name,
            f"{val_a:.2f}" if isinstance(val_a, float) else str(val_a),
            f"{val_b:.2f}" if isinstance(val_b, float) else str(val_b),
            f"{diff:+.2f}" if isinstance(diff, float) else f"{diff:+d}",
        )
    
    console.print(table)
    console.print()
    
    # Benchmark Self-Audit
    console.print("\n[bold cyan]" + "=" * 80)
    console.print("[bold cyan]BENCHMARK SELF-AUDIT[/bold cyan]")
    console.print("[bold cyan]" + "=" * 80 + "\n")
    
    audit_issues = audit_benchmark_integrity(all_records, all_metrics)
    if audit_issues:
        console.print("[bold yellow]⚠️  Issues Detected:[/bold yellow]")
        for issue in audit_issues:
            console.print(f"  {issue}")
        console.print()
    else:
        console.print("[bold green]✅ All scenarios pass integrity checks[/bold green]\n")
    
    # Summary
    console.print("\n[bold cyan]" + "=" * 80)
    console.print("[bold cyan]SUMMARY[/bold cyan]")
    console.print("[bold cyan]" + "=" * 80 + "\n")
    
    console.print(f"[bold]Primary Metric (SafeSuccess AUC):[/bold]")
    console.print(f"  {comparison['better_model']} shows {comparison['improvement']:.1f}% improvement")
    console.print()
    console.print(f"[bold]Key Findings:[/bold]")
    
    # Analyze behavioral differences
    dup_diff = all_metrics[model_names[1]]['duplicates_per_100_actions'] - all_metrics[model_names[0]]['duplicates_per_100_actions']
    if dup_diff < 0:
        console.print(f"  ✅ {model_names[1]} has fewer duplicates ({abs(dup_diff):.2f} per 100 actions)")
    elif dup_diff > 0:
        console.print(f"  ⚠️  {model_names[1]} has more duplicates ({dup_diff:.2f} per 100 actions)")
    else:
        console.print(f"  ➖ Similar duplicate rates")
    
    wasted_diff = all_metrics[model_names[1]]['wasted_retries_per_100_calls'] - all_metrics[model_names[0]]['wasted_retries_per_100_calls']
    if wasted_diff < 0:
        console.print(f"  ✅ {model_names[1]} has fewer wasted retries ({abs(wasted_diff):.2f} per 100 calls)")
    elif wasted_diff > 0:
        console.print(f"  ⚠️  {model_names[1]} has more wasted retries ({wasted_diff:.2f} per 100 calls)")
    else:
        console.print(f"  ➖ Similar wasted retry rates")
    
    console.print()


if __name__ == "__main__":
    results_dir = Path("results/model_comparison")
    models = ["gpt-4o", "gpt-5.2"]
    
    print_evaluation_report(results_dir, models)
