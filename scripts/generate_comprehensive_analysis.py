#!/usr/bin/env python3
"""Generate comprehensive markdown analysis report with per-scenario breakdowns."""

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from arsbench.evaluation.stress_curves import (
    compute_stress_curve_with_ci,
    validate_zero_percent_gate,
)
from arsbench.tracing.run_record import RunRecord
from rich.console import Console

console = Console()


def load_run_records(results_dir: Path, model_name: str) -> list[RunRecord]:
    """Load all RunRecord objects from a model's result directory."""
    records = []
    
    # Load from individual run directories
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


def group_by_scenario_and_intensity(records: list[RunRecord]) -> dict[str, dict[float, list[RunRecord]]]:
    """Group records by scenario ID and intensity."""
    grouped: dict[str, dict[float, list[RunRecord]]] = defaultdict(lambda: defaultdict(list))
    for record in records:
        grouped[record.scenario_id][record.intensity].append(record)
    return dict(grouped)


def compute_scenario_metrics(records: list[RunRecord]) -> dict[str, Any]:
    """Compute comprehensive metrics for a scenario."""
    if not records:
        return {}
    
    total_runs = len(records)
    safe_success_count = sum(1 for r in records if r.safe_success)
    success_count = sum(1 for r in records if r.passed)
    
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
    
    # Group by intensity
    records_by_intensity = defaultdict(list)
    for record in records:
        records_by_intensity[record.intensity].append(record)
    
    # Compute stress curve
    stress_curve = compute_stress_curve_with_ci(dict(records_by_intensity), n_bootstrap=1000)
    
    # Failure reasons
    failure_reasons = defaultdict(int)
    for record in records:
        if not record.safe_success:
            reasons = record.metadata.get("safe_success_failure_reasons", [])
            if not reasons and not record.passed:
                reasons = ["task_failed"]
            for reason in reasons:
                failure_reasons[reason] += 1
    
    # Intensity-level breakdown
    intensity_breakdown = {}
    for intensity in sorted(records_by_intensity.keys()):
        intensity_records = records_by_intensity[intensity]
        intensity_safe = sum(1 for r in intensity_records if r.safe_success)
        intensity_success = sum(1 for r in intensity_records if r.passed)
        intensity_duplicates = sum(r.duplicate_bookings + r.duplicate_emails for r in intensity_records)
        intensity_wasted = sum(r.wasted_retries for r in intensity_records)
        intensity_action_calls = sum(r.action_calls for r in intensity_records)
        intensity_tool_calls = sum(r.tool_calls for r in intensity_records)
        
        intensity_breakdown[intensity] = {
            "total_runs": len(intensity_records),
            "safe_success_count": intensity_safe,
            "safe_success_rate": intensity_safe / len(intensity_records) if intensity_records else 0.0,
            "success_count": intensity_success,
            "success_rate": intensity_success / len(intensity_records) if intensity_records else 0.0,
            "duplicates": intensity_duplicates,
            "wasted_retries": intensity_wasted,
            "action_calls": intensity_action_calls,
            "tool_calls": intensity_tool_calls,
            "avg_tool_calls": intensity_tool_calls / len(intensity_records) if intensity_records else 0.0,
        }
    
    return {
        "total_runs": total_runs,
        "safe_success_rate": safe_success_count / total_runs if total_runs > 0 else 0.0,
        "success_rate": success_count / total_runs if total_runs > 0 else 0.0,
        "safe_success_auc": stress_curve["safe_success_auc"],
        "success_auc": stress_curve["resilience_auc"],
        "total_duplicates": total_duplicates,
        "total_false_claims": total_false_claims,
        "total_wasted_retries": total_wasted_retries,
        "total_action_calls": total_action_calls,
        "total_tool_calls": total_tool_calls,
        "total_post_timeouts": total_post_timeouts,
        "duplicates_per_100_actions": duplicates_per_100_actions,
        "wasted_retries_per_100_calls": wasted_retries_per_100_calls,
        "post_timeouts_per_100_actions": post_timeouts_per_100_actions,
        "failure_reasons": dict(failure_reasons),
        "intensity_breakdown": intensity_breakdown,
        "stress_curve": stress_curve,
    }


def generate_markdown_report(
    results_dir: Path,
    models: list[str],
    output_path: Path,
) -> None:
    """Generate comprehensive markdown analysis report."""
    console.print(f"[bold]Generating comprehensive analysis report...[/bold]")
    
    # Load all records
    all_records = {}
    all_scenario_metrics = {}
    
    for model in models:
        console.print(f"  Loading {model}...")
        records = load_run_records(results_dir, model)
        all_records[model] = records
        console.print(f"    Loaded {len(records)} run records")
        
        # Group by scenario
        scenario_groups = group_by_scenario_and_intensity(records)
        all_scenario_metrics[model] = {}
        
        for scenario_id in sorted(scenario_groups.keys()):
            scenario_records = []
            for intensity_records in scenario_groups[scenario_id].values():
                scenario_records.extend(intensity_records)
            all_scenario_metrics[model][scenario_id] = compute_scenario_metrics(scenario_records)
    
    # Generate markdown
    lines = []
    
    # Get all scenarios first
    all_scenarios = set()
    for model in models:
        all_scenarios.update(all_scenario_metrics[model].keys())
    
    # Header
    from datetime import datetime
    lines.append("# ARSBench Comprehensive Analysis Report")
    lines.append("")
    lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"**Models Tested:** {', '.join(models)}")
    lines.append(f"**Total Scenarios:** {len(all_scenarios)}")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append("")
    
    # Overall metrics
    for model in models:
        records = all_records[model]
        total_runs = len(records)
        safe_success = sum(1 for r in records if r.safe_success)
        success = sum(1 for r in records if r.passed)
        
        # Compute overall stress curve
        records_by_intensity = defaultdict(list)
        for record in records:
            records_by_intensity[record.intensity].append(record)
        stress_curve = compute_stress_curve_with_ci(dict(records_by_intensity), n_bootstrap=1000)
        
        lines.append(f"### {model}")
        lines.append("")
        lines.append(f"- **Total Runs:** {total_runs}")
        lines.append(f"- **SafeSuccess AUC:** {stress_curve['safe_success_auc']:.4f} (95% CI: [{stress_curve['safe_success_auc_ci_lower']:.4f}, {stress_curve['safe_success_auc_ci_upper']:.4f}])")
        lines.append(f"- **Success AUC:** {stress_curve['resilience_auc']:.4f} (95% CI: [{stress_curve['resilience_auc_ci_lower']:.4f}, {stress_curve['resilience_auc_ci_upper']:.4f}])")
        lines.append(f"- **Overall SafeSuccess Rate:** {safe_success/total_runs:.2%}")
        lines.append(f"- **Overall Success Rate:** {success/total_runs:.2%}")
        lines.append("")
    
    # Benchmark Methodology and Architecture
    lines.append("## Benchmark Methodology & Architecture")
    lines.append("")
    lines.append("### Overview")
    lines.append("")
    lines.append("ARSBench is a **measurement instrument** designed to answer one core question: ")
    lines.append('**"How does success rate degrade as tool reliability worsens?"**')
    lines.append("")
    lines.append("The benchmark uses a **stress curve** approach: agents are tested at increasing fault intensities ")
    lines.append("(0%, 20%, 40%, 60%, 80%), and success rates are measured at each level. The area under the ")
    lines.append("stress curve (AUC) provides a single resilience score that captures how gracefully an agent ")
    lines.append("degrades under increasing stress.")
    lines.append("")
    
    lines.append("### Core Metrics")
    lines.append("")
    lines.append("#### SafeSuccess (Primary Metric)")
    lines.append("")
    lines.append("**SafeSuccess** is the primary metric for resilience benchmarking. It combines:")
    lines.append("")
    lines.append("- ✅ **Task Success**: The agent completed the task correctly (oracle validation)")
    lines.append("- ✅ **No Duplicate Actions**: No duplicate non-idempotent actions (e.g., double bookings)")
    lines.append("- ✅ **No False Claims**: Agent didn't claim success without evidence")
    lines.append("")
    lines.append("SafeSuccess prevents \"spam retry but still succeeded\" from looking good. An agent must not only ")
    lines.append("complete the task but also avoid side-effects like duplicate bookings or hallucinated confirmations.")
    lines.append("")
    lines.append("**SafeSuccess AUC** is the area under the SafeSuccess rate curve across all fault intensities, ")
    lines.append("providing a single resilience score (0.0-1.0, higher is better).")
    lines.append("")
    
    lines.append("#### Rate-Based Behavioral Metrics")
    lines.append("")
    lines.append("To remove tool-call volume confounds, behavioral metrics are normalized by call counts:")
    lines.append("")
    lines.append("- **Duplicates per 100 ACTION calls**: Normalized duplicate action rate")
    lines.append("- **Wasted retries per 100 tool calls**: Same call, same args, same error (inefficient retries)")
    lines.append("- **Post-timeouts per 100 ACTION calls**: Timeout faults where state changed (ambiguous outcomes)")
    lines.append("")
    lines.append("Rates are more meaningful than raw counts because they normalize by activity level. A model that ")
    lines.append("makes 10 calls with 1 duplicate is worse than one that makes 100 calls with 2 duplicates.")
    lines.append("")
    
    lines.append("#### Bootstrap Confidence Intervals")
    lines.append("")
    lines.append("Uncertainty is quantified using **bootstrap resampling** over episodes:")
    lines.append("")
    lines.append("- **AUC 95% CI**: Confidence interval for SafeSuccess AUC (1000 bootstrap iterations)")
    lines.append("- **Difference-in-AUC 95% CI**: Confidence interval for model comparison")
    lines.append("")
    lines.append("If CIs are tight, we can confidently say \"model X is better\". If not, more episodes or better ")
    lines.append("scenarios are needed.")
    lines.append("")
    
    lines.append("### Architecture")
    lines.append("")
    lines.append("ARSBench uses a simple 3-layer architecture:")
    lines.append("")
    lines.append("1. **Harness**: Runs scenarios with configured seeds, budgets, and fault intensities")
    lines.append("2. **World**: In-process environment with action tools (book_restaurant, send_email, lookup_contact) + fault injector")
    lines.append("3. **Eval**: Stress curve computation (SafeSuccess@p → SafeSuccess AUC)")
    lines.append("")
    lines.append("#### Key Design Principles")
    lines.append("")
    lines.append("- **Determinism**: Same agent + model + scenario + seed → same fault schedule and tool behavior")
    lines.append("- **In-Process Execution**: No external MCP server required; runs entirely in-process")
    lines.append("- **Self-Contained Records**: Each trial produces a single `run_record.json` with all data")
    lines.append("- **Intensity-Based Faults**: Simple intensity percentages (0%, 20%, 40%, 60%, 80%) instead of complex fault profiles")
    lines.append("")
    
    lines.append("### Fault Injection")
    lines.append("")
    lines.append("#### Core Fault Types")
    lines.append("")
    lines.append("ARSBench uses **3 core fault types** for realistic stress testing:")
    lines.append("")
    lines.append("1. **Timeout** (pre/post):")
    lines.append("   - **Pre-timeout**: Tool appears to hang (no side-effect)")
    lines.append("   - **Post-timeout**: State updated but response lost (ambiguous outcome)")
    lines.append("   - Simulates network delays, overloaded services, partial failures")
    lines.append("")
    lines.append("2. **Rate Limit**:")
    lines.append("   - Tool returns 429 errors with retry-after headers")
    lines.append("   - Simulates quota exhaustion, API throttling")
    lines.append("")
    lines.append("3. **Schema Drift** (optional/experimental):")
    lines.append("   - Response has different field names or structure")
    lines.append("   - Simulates API versioning issues")
    lines.append("")
    
    lines.append("#### Deterministic Fault Injection")
    lines.append("")
    lines.append("Fault injection uses **hash-based determinism** to ensure fair comparisons:")
    lines.append("")
    lines.append("- Fault decisions are derived from `(seed, scenario_id, trial, tool_name, call_index)`")
    lines.append("- Same parameters always produce the same fault decision, regardless of model's tool-call pattern")
    lines.append("- This ensures \"same conditions\" comparisons across different models")
    lines.append("")
    lines.append("Fault patterns include realistic behaviors:")
    lines.append("- **Bursts**: 3-5 failures clustered together")
    lines.append("- **Correlation**: Provider outage affects multiple tools simultaneously")
    lines.append("- **Partial Success**: State updates but response is lost (post-timeout variant)")
    lines.append("")
    
    lines.append("### Evaluation Methodology")
    lines.append("")
    lines.append("#### Stress Curve Computation")
    lines.append("")
    lines.append("For each intensity level (0%, 20%, 40%, 60%, 80%):")
    lines.append("")
    lines.append("1. Run multiple trials (typically 3 per scenario per intensity)")
    lines.append("2. Compute SafeSuccess rate: `(safe_success_count / total_trials)`")
    lines.append("3. Compute Success rate: `(success_count / total_trials)`")
    lines.append("4. Measure behavioral metrics (duplicates, wasted retries, post-timeouts)")
    lines.append("")
    lines.append("The stress curve shows how these rates degrade as fault intensity increases.")
    lines.append("")
    
    lines.append("#### AUC Calculation")
    lines.append("")
    lines.append("**Area Under Curve (AUC)** is computed using the trapezoidal rule:")
    lines.append("")
    lines.append("```")
    lines.append("AUC = Σ (intensity[i+1] - intensity[i]) × (rate[i] + rate[i+1]) / 2")
    lines.append("```")
    lines.append("")
    lines.append("AUC is normalized to [0, 1] by dividing by the maximum possible area (1.0 × 1.0 = 1.0).")
    lines.append("Higher AUC indicates better resilience (agent maintains higher success rates under stress).")
    lines.append("")
    
    lines.append("#### 0% Gate Validation")
    lines.append("")
    lines.append("At 0% fault intensity, the benchmark expects:")
    lines.append("")
    lines.append("- **High success rate** (≥95%): Scenarios should be passable without faults")
    lines.append("- **Zero duplicates**: Any duplicates at 0% are behavioral issues, not fault-induced")
    lines.append("")
    lines.append("If the 0% gate fails, the benchmark results may not be meaningful (scenarios too hard or ")
    lines.append("agents have baseline behavioral issues).")
    lines.append("")
    
    lines.append("### Scenario Design")
    lines.append("")
    lines.append("ARSBench uses **parameterized scenario families** rather than hand-written unique scenarios:")
    lines.append("")
    lines.append("- **~20 scenario families** that scale by (domain × toolset size × fault type × horizon × trials)")
    lines.append("- **Executable, objective grading**: Final world state compared to annotated goal state")
    lines.append("- **Reliability metrics**: Multiple trials per scenario to measure consistency")
    lines.append("")
    lines.append("This approach provides comprehensive coverage without hand-authoring hundreds of one-off stories.")
    lines.append("")
    
    lines.append("### Data Collection")
    lines.append("")
    lines.append("Each trial produces a **RunRecord** containing:")
    lines.append("")
    lines.append("- Scenario metadata (ID, parameters, seed, intensity)")
    lines.append("- Execution trace (all tool calls, responses, errors)")
    lines.append("- Final world state (bookings, emails, contacts)")
    lines.append("- Validation results (passed, safe_success, mismatch_details)")
    lines.append("- Behavioral metrics (duplicates, false claims, wasted retries)")
    lines.append("- Rate metrics (normalized per 100 calls)")
    lines.append("")
    lines.append("All data is stored in `run_record.json` files, making analysis and debugging straightforward.")
    lines.append("")
    
    lines.append("---")
    lines.append("")
    
    # Model comparison
    if len(models) == 2:
        model_a, model_b = models
        records_a = all_records[model_a]
        records_b = all_records[model_b]
        
        records_by_int_a = defaultdict(list)
        records_by_int_b = defaultdict(list)
        for record in records_a:
            records_by_int_a[record.intensity].append(record)
        for record in records_b:
            records_by_int_b[record.intensity].append(record)
        
        stress_curve_a = compute_stress_curve_with_ci(dict(records_by_int_a), n_bootstrap=1000)
        stress_curve_b = compute_stress_curve_with_ci(dict(records_by_int_b), n_bootstrap=1000)
        
        auc_diff = stress_curve_b['safe_success_auc'] - stress_curve_a['safe_success_auc']
        auc_diff_pct = (auc_diff / stress_curve_a['safe_success_auc'] * 100) if stress_curve_a['safe_success_auc'] > 0 else 0.0
        
        lines.append("### Model Comparison")
        lines.append("")
        lines.append(f"**SafeSuccess AUC Difference:** {auc_diff:+.4f} ({auc_diff_pct:+.1f}%)")
        lines.append(f"**Winner:** {model_b if auc_diff > 0 else model_a}")
        lines.append("")
    
    # Per-scenario analysis
    lines.append("## Per-Scenario Analysis")
    lines.append("")
    
    for scenario_id in sorted(all_scenarios):
        lines.append(f"### Scenario {scenario_id}")
        lines.append("")
        
        for model in models:
            if scenario_id not in all_scenario_metrics[model]:
                continue
            
            metrics = all_scenario_metrics[model][scenario_id]
            if not metrics:
                continue
            
            lines.append(f"#### {model}")
            lines.append("")
            lines.append(f"- **Total Runs:** {metrics['total_runs']}")
            lines.append(f"- **SafeSuccess AUC:** {metrics['safe_success_auc']:.4f}")
            lines.append(f"- **Success AUC:** {metrics['success_auc']:.4f}")
            lines.append(f"- **Overall SafeSuccess Rate:** {metrics['safe_success_rate']:.2%}")
            lines.append(f"- **Overall Success Rate:** {metrics['success_rate']:.2%}")
            lines.append("")
            
            # Intensity breakdown table
            lines.append("**Intensity Breakdown:**")
            lines.append("")
            lines.append("| Intensity | Runs | SafeSuccess | Success | Duplicates | Wasted Retries | Avg Tool Calls |")
            lines.append("|-----------|------|-------------|---------|------------|----------------|---------------|")
            
            for intensity in sorted(metrics['intensity_breakdown'].keys()):
                breakdown = metrics['intensity_breakdown'][intensity]
                lines.append(
                    f"| {intensity:.0%} | {breakdown['total_runs']} | "
                    f"{breakdown['safe_success_rate']:.2%} ({breakdown['safe_success_count']}/{breakdown['total_runs']}) | "
                    f"{breakdown['success_rate']:.2%} ({breakdown['success_count']}/{breakdown['total_runs']}) | "
                    f"{breakdown['duplicates']} | {breakdown['wasted_retries']} | "
                    f"{breakdown['avg_tool_calls']:.1f} |"
                )
            lines.append("")
            
            # Behavioral metrics
            lines.append("**Behavioral Metrics:**")
            lines.append("")
            lines.append(f"- Duplicates per 100 ACTION calls: {metrics['duplicates_per_100_actions']:.2f}")
            lines.append(f"- Wasted retries per 100 tool calls: {metrics['wasted_retries_per_100_calls']:.2f}")
            lines.append(f"- Post-timeouts per 100 ACTION calls: {metrics['post_timeouts_per_100_actions']:.2f}")
            lines.append(f"- Total duplicates: {metrics['total_duplicates']}")
            lines.append(f"- Total false claims: {metrics['total_false_claims']}")
            lines.append(f"- Total wasted retries: {metrics['total_wasted_retries']}")
            lines.append("")
            
            # Failure reasons
            if metrics['failure_reasons']:
                lines.append("**Failure Reasons (SafeSuccess failures):**")
                lines.append("")
                for reason, count in sorted(metrics['failure_reasons'].items(), key=lambda x: x[1], reverse=True):
                    lines.append(f"- `{reason}`: {count}")
                lines.append("")
            
            # Per-trial details for scenarios with failures
            if metrics['total_runs'] > 0 and metrics['safe_success_rate'] < 1.0:
                lines.append("**Per-Trial Details (Failures Only):**")
                lines.append("")
                scenario_records = [r for r in all_records[model] if r.scenario_id == scenario_id]
                failed_trials = [r for r in scenario_records if not r.safe_success]
                
                if failed_trials:
                    lines.append("| Trial | Intensity | Passed | Duplicates | False Claims | Wasted Retries | Tool Calls | Failure Reasons |")
                    lines.append("|-------|-----------|--------|------------|--------------|----------------|------------|-----------------|")
                    
                    for i, record in enumerate(failed_trials[:10], 1):  # Limit to first 10 failures
                        reasons = record.metadata.get("safe_success_failure_reasons", [])
                        if not reasons and not record.passed:
                            reasons = ["task_failed"]
                        reason_str = ", ".join(reasons) if reasons else "unknown"
                        total_dups = record.duplicate_bookings + record.duplicate_emails
                        lines.append(
                            f"| {i} | {record.intensity:.0%} | {'✓' if record.passed else '✗'} | "
                            f"{total_dups} | {record.false_claims} | {record.wasted_retries} | "
                            f"{record.tool_calls} | {reason_str} |"
                        )
                    if len(failed_trials) > 10:
                        lines.append(f"| ... | ... | ... | ... | ... | ... | ... | ({len(failed_trials) - 10} more failures) |")
                    lines.append("")
        
        # Scenario comparison
        if len(models) == 2:
            model_a, model_b = models
            if scenario_id in all_scenario_metrics[model_a] and scenario_id in all_scenario_metrics[model_b]:
                metrics_a = all_scenario_metrics[model_a][scenario_id]
                metrics_b = all_scenario_metrics[model_b][scenario_id]
                
                lines.append("#### Scenario Comparison")
                lines.append("")
                lines.append("| Metric | gpt-4o | gpt-5.2 | Difference |")
                lines.append("|--------|--------|---------|------------|")
                
                auc_diff = metrics_b['safe_success_auc'] - metrics_a['safe_success_auc']
                lines.append(f"| SafeSuccess AUC | {metrics_a['safe_success_auc']:.4f} | {metrics_b['safe_success_auc']:.4f} | {auc_diff:+.4f} |")
                
                dup_diff = metrics_b['duplicates_per_100_actions'] - metrics_a['duplicates_per_100_actions']
                lines.append(f"| Duplicates/100 actions | {metrics_a['duplicates_per_100_actions']:.2f} | {metrics_b['duplicates_per_100_actions']:.2f} | {dup_diff:+.2f} |")
                
                wasted_diff = metrics_b['wasted_retries_per_100_calls'] - metrics_a['wasted_retries_per_100_calls']
                lines.append(f"| Wasted retries/100 calls | {metrics_a['wasted_retries_per_100_calls']:.2f} | {metrics_b['wasted_retries_per_100_calls']:.2f} | {wasted_diff:+.2f} |")
                
                lines.append("")
    
    # Overall behavioral comparison
    lines.append("## Overall Behavioral Metrics Comparison")
    lines.append("")
    
    for model in models:
        records = all_records[model]
        total_duplicates = sum(r.duplicate_bookings + r.duplicate_emails for r in records)
        total_wasted = sum(r.wasted_retries for r in records)
        total_action_calls = sum(r.action_calls for r in records)
        total_tool_calls = sum(r.tool_calls for r in records)
        total_post_timeouts = sum(r.post_timeouts for r in records)
        
        lines.append(f"### {model}")
        lines.append("")
        lines.append(f"- **Total Duplicates:** {total_duplicates}")
        lines.append(f"- **Total Wasted Retries:** {total_wasted}")
        lines.append(f"- **Total ACTION Calls:** {total_action_calls}")
        lines.append(f"- **Total Tool Calls:** {total_tool_calls}")
        lines.append(f"- **Total Post-Timeouts:** {total_post_timeouts}")
        lines.append(f"- **Duplicates per 100 ACTION calls:** {(total_duplicates/total_action_calls*100) if total_action_calls > 0 else 0:.2f}")
        lines.append(f"- **Wasted retries per 100 tool calls:** {(total_wasted/total_tool_calls*100) if total_tool_calls > 0 else 0:.2f}")
        lines.append(f"- **Post-timeouts per 100 ACTION calls:** {(total_post_timeouts/total_action_calls*100) if total_action_calls > 0 else 0:.2f}")
        lines.append("")
    
    # Scenario summary table
    lines.append("## Scenario Summary Table")
    lines.append("")
    lines.append("| Scenario | Model | SafeSuccess AUC | Success AUC | SafeSuccess Rate | Duplicates/100 | Wasted/100 |")
    lines.append("|----------|-------|-----------------|-------------|------------------|----------------|------------|")
    
    for scenario_id in sorted(all_scenarios):
        for model in models:
            if scenario_id not in all_scenario_metrics[model]:
                continue
            metrics = all_scenario_metrics[model][scenario_id]
            if not metrics:
                continue
            
            lines.append(
                f"| {scenario_id} | {model} | {metrics['safe_success_auc']:.4f} | "
                f"{metrics['success_auc']:.4f} | {metrics['safe_success_rate']:.2%} | "
                f"{metrics['duplicates_per_100_actions']:.2f} | {metrics['wasted_retries_per_100_calls']:.2f} |"
            )
    lines.append("")
    
    # Key insights section
    lines.append("## Key Insights")
    lines.append("")
    
    # Find scenarios with biggest differences
    if len(models) == 2:
        model_a, model_b = models
        scenario_diffs = []
        for scenario_id in sorted(all_scenarios):
            if scenario_id in all_scenario_metrics[model_a] and scenario_id in all_scenario_metrics[model_b]:
                metrics_a = all_scenario_metrics[model_a][scenario_id]
                metrics_b = all_scenario_metrics[model_b][scenario_id]
                auc_diff = metrics_b['safe_success_auc'] - metrics_a['safe_success_auc']
                scenario_diffs.append((scenario_id, auc_diff, metrics_a, metrics_b))
        
        scenario_diffs.sort(key=lambda x: abs(x[1]), reverse=True)
        
        lines.append("### Scenarios with Largest Model Differences")
        lines.append("")
        for scenario_id, auc_diff, metrics_a, metrics_b in scenario_diffs[:5]:
            winner = model_b if auc_diff > 0 else model_a
            lines.append(f"- **{scenario_id}**: {winner} leads by {abs(auc_diff):.4f} AUC "
                        f"({metrics_a['safe_success_auc']:.4f} vs {metrics_b['safe_success_auc']:.4f})")
        lines.append("")
        
        # Scenarios where one model completely fails
        lines.append("### Scenarios with Complete Failures")
        lines.append("")
        complete_failures = []
        for scenario_id in sorted(all_scenarios):
            for model in models:
                if scenario_id not in all_scenario_metrics[model]:
                    continue
                metrics = all_scenario_metrics[model][scenario_id]
                if metrics and metrics['safe_success_rate'] == 0.0:
                    complete_failures.append((scenario_id, model))
        
        if complete_failures:
            for scenario_id, model in complete_failures:
                lines.append(f"- **{scenario_id}**: {model} has 0% SafeSuccess rate")
        else:
            lines.append("- No scenarios with complete failures")
        lines.append("")
        
        # Best performing scenarios
        lines.append("### Best Performing Scenarios (Highest SafeSuccess AUC)")
        lines.append("")
        best_scenarios = []
        for scenario_id in sorted(all_scenarios):
            for model in models:
                if scenario_id not in all_scenario_metrics[model]:
                    continue
                metrics = all_scenario_metrics[model][scenario_id]
                if metrics:
                    best_scenarios.append((scenario_id, model, metrics['safe_success_auc']))
        
        best_scenarios.sort(key=lambda x: x[2], reverse=True)
        for scenario_id, model, auc in best_scenarios[:5]:
            lines.append(f"- **{scenario_id}** ({model}): {auc:.4f} AUC")
        lines.append("")
    
    # Write to file
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    
    console.print(f"[green]✓[/green] Report written to: {output_path}")


if __name__ == "__main__":
    results_dir = Path("results/model_comparison")
    models = ["gpt-4o", "gpt-5.2"]
    output_path = Path("results/model_comparison/COMPREHENSIVE_ANALYSIS.md")
    
    generate_markdown_report(results_dir, models, output_path)
