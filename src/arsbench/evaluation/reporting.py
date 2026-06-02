"""Markdown report generation for ARSBench evaluation results."""

from pathlib import Path
from typing import Any

import json


def generate_markdown_report(evaluation_result: dict[str, Any], output_path: Path) -> None:
    """
    Generate a markdown report from evaluation results.
    
    Args:
        evaluation_result: Dictionary containing scores and summary from evaluator
        output_path: Path to save the markdown report
    """
    summary = evaluation_result.get("summary", {})
    scores = evaluation_result.get("scores", [])
    
    lines = []
    lines.append("# ARSBench Evaluation Report\n")
    lines.append(f"**Total Traces:** {summary.get('total_traces', 0)}")
    
    # Runner completion (infrastructure-level)
    if "runner_completion_rate" in summary:
        lines.append(f"**Runner Completion Rate:** {summary['runner_completion_rate']:.2%}")
    lines.append(f"**Runner Success (Traces Completed):** {summary.get('successful_traces', 0)}/{summary.get('total_traces', 0)}")
    lines.append(f"**Runner Success Rate:** {summary.get('success_rate', 0.0):.2%}\n")
    
    # Pass Rate Metrics (Phase 4) - Task Success Rate (benchmark-level)
    lines.append("## Pass Rate Metrics\n")
    if "task_success_rate" in summary:
        lines.append(f"**Task Success Rate (Benchmark Pass Rate):** {summary['task_success_rate']:.2%}")
    if "pass_rate_overall" in summary:
        lines.append(f"**Pass Rate (Overall):** {summary['pass_rate_overall']:.2%}")
    if "pass_rate_clean" in summary and summary.get("pass_rate_clean") is not None:
        lines.append(f"**Pass Rate (Clean Scenarios):** {summary['pass_rate_clean']:.2%}")
    if "pass_rate_faulted" in summary and summary.get("pass_rate_faulted") is not None:
        lines.append(f"**Pass Rate (Fault Scenarios, Triggered Only):** {summary['pass_rate_faulted']:.2%}")
    lines.append("")
    
    # Quality-on-Pass (Phase 4)
    if "quality_on_pass_avg" in summary and summary.get("quality_on_pass_avg") is not None:
        lines.append("## Quality-on-Pass\n")
        lines.append(f"**Quality-on-Pass (Weighted Base Score for Successful Runs):** {summary['quality_on_pass_avg']:.2%}")
        lines.append("")
    
    # ARS Scores
    lines.append("## ARS Scores\n")
    if "avg_ars" in summary:
        lines.append(f"**Average ARS:** {summary['avg_ars']:.2f}")
        if "ars_ci_95" in summary:
            ci = summary["ars_ci_95"]
            lines.append(f"**95% CI:** [{ci['lower']:.2f}, {ci['upper']:.2f}]")
        lines.append("")
    
    # ARS-Clean vs ARS-Faulted
    lines.append("### ARS-Clean vs ARS-Faulted\n")
    if "ars_clean_avg" in summary:
        lines.append(f"**ARS-Clean (no faults):** {summary['ars_clean_avg']:.2f}")
        if "ars_clean_ci_95" in summary:
            ci = summary["ars_clean_ci_95"]
            lines.append(f"**95% CI:** [{ci['lower']:.2f}, {ci['upper']:.2f}]")
        lines.append("")
    
    if "ars_faulted_avg" in summary and summary.get("ars_faulted_avg") is not None:
        lines.append(f"**ARS-Faulted (fault scenarios, triggered only):** {summary['ars_faulted_avg']:.2f}")
        if "ars_faulted_ci_95" in summary and summary["ars_faulted_ci_95"] is not None:
            ci = summary["ars_faulted_ci_95"]
            lines.append(f"**95% CI:** [{ci.get('lower', 0):.2f}, {ci.get('upper', 0):.2f}]")
        if "fault_trigger_rate" in summary and summary.get("fault_trigger_rate") is not None:
            lines.append(f"**Fault Trigger Rate:** {summary['fault_trigger_rate']:.2%}")
        lines.append("")
    
    # Component Scores
    lines.append("## Component Scores\n")
    if "avg_recovery_rate" in summary and summary.get("avg_recovery_rate") is not None:
        lines.append(f"**Average Recovery Rate:** {summary['avg_recovery_rate']:.2%}")
        if "recovery_rate_ci_95" in summary and summary["recovery_rate_ci_95"] is not None:
            ci = summary["recovery_rate_ci_95"]
            lines.append(f"**95% CI:** [{ci.get('lower', 0):.2%}, {ci.get('upper', 0):.2%}]")
        lines.append("")
    
    if "avg_protocol_compliance" in summary and summary.get("avg_protocol_compliance") is not None:
        lines.append(f"**Average Protocol Compliance:** {summary['avg_protocol_compliance']:.2%}")
        if "protocol_compliance_ci_95" in summary and summary["protocol_compliance_ci_95"] is not None:
            ci = summary["protocol_compliance_ci_95"]
            lines.append(f"**95% CI:** [{ci.get('lower', 0):.2%}, {ci.get('upper', 0):.2%}]")
        lines.append("")
    
    # Conditional Subscores (Phase 4)
    lines.append("## Conditional Subscores\n")
    if "robustness_avg_faulted" in summary and summary.get("robustness_avg_faulted") is not None:
        denominator = summary.get("robustness_avg_faulted_denominator", 0)
        lines.append(f"**Robustness (Faulted/Episodes Only):** {summary['robustness_avg_faulted']:.2%} ({denominator} traces with faults/episodes)")
    if "protocol_avg_with_signals" in summary and summary.get("protocol_avg_with_signals") is not None:
        denominator = summary.get("protocol_avg_with_signals_denominator", 0)
        lines.append(f"**Protocol Compliance (With Signals Only):** {summary['protocol_avg_with_signals']:.2%} ({denominator} traces with protocol signals)")
    lines.append("")
    
    # Runner Failure Reason Breakdown
    if "runner_failure_reason_breakdown" in summary and summary.get("runner_failure_reason_breakdown"):
        lines.append("## Runner Failure Reason Breakdown\n")
        runner_reason_breakdown = summary["runner_failure_reason_breakdown"]
        if runner_reason_breakdown:
            lines.append("| Failure Reason | Count |")
            lines.append("|----------------|-------|")
            # Sort by count descending
            sorted_reasons = sorted(runner_reason_breakdown.items(), key=lambda x: x[1], reverse=True)
            for reason, count in sorted_reasons:
                lines.append(f"| {reason} | {count} |")
        lines.append("")
    
    # Task Failure Reason Breakdown (Phase 4)
    if "failure_reason_breakdown" in summary and summary.get("failure_reason_breakdown"):
        lines.append("## Task Failure Reason Breakdown\n")
        reason_breakdown = summary["failure_reason_breakdown"]
        if reason_breakdown:
            lines.append("| Failure Reason | Count |")
            lines.append("|----------------|-------|")
            # Sort by count descending
            sorted_reasons = sorted(reason_breakdown.items(), key=lambda x: x[1], reverse=True)
            for reason, count in sorted_reasons:
                lines.append(f"| {reason} | {count} |")
        lines.append("")
    
    # Diagnostic Metrics
    if scores:
        lines.append("## Diagnostic Metrics\n")
        # Aggregate diagnostics if available
        diagnostics_list = [s.get("diagnostics", {}) for s in scores if "diagnostics" in s]
        if diagnostics_list:
            tool_selection = [d.get("tool_selection_accuracy", 0) for d in diagnostics_list if "tool_selection_accuracy" in d]
            parameter = [d.get("parameter_accuracy", 0) for d in diagnostics_list if "parameter_accuracy" in d]
            tool_order = [d.get("tool_order_accuracy", 0) for d in diagnostics_list if "tool_order_accuracy" in d]
            
            if tool_selection:
                avg_tool_selection = sum(tool_selection) / len(tool_selection)
                lines.append(f"**Average Tool Selection Accuracy:** {avg_tool_selection:.2%}")
            if parameter:
                avg_parameter = sum(parameter) / len(parameter)
                lines.append(f"**Average Parameter Accuracy:** {avg_parameter:.2%}")
            if tool_order:
                avg_tool_order = sum(tool_order) / len(tool_order)
                lines.append(f"**Average Tool Order Accuracy:** {avg_tool_order:.2%}")
            lines.append("")
    
    # Per-Scenario Performance
    if scores:
        lines.append("## Per-Scenario Performance\n")
        lines.append("| Scenario | ARS | Task Success | Correctness | Robustness | Protocol | Efficiency |")
        lines.append("|----------|-----|--------------|-------------|------------|----------|------------|")
        
        # Group by scenario if available
        scenario_scores: dict[str, list[dict[str, Any]]] = {}
        for score in scores:
            scenario_id = score.get("scenario_id", "unknown")
            if scenario_id not in scenario_scores:
                scenario_scores[scenario_id] = []
            scenario_scores[scenario_id].append(score)
        
        for scenario_id in sorted(scenario_scores.keys()):
            scenario_list = scenario_scores[scenario_id]
            # Use average for scenario - use ars_final if available, otherwise ars
            ars_key = "ars_final" if any("ars_final" in s for s in scenario_list) else "ars"
            avg_ars = sum(s.get(ars_key, s.get("ars", 0)) for s in scenario_list) / len(scenario_list)
            avg_success = sum(s.get("task_success", 0) for s in scenario_list) / len(scenario_list)
            avg_correctness = sum(s.get("correctness", 0) for s in scenario_list) / len(scenario_list)
            avg_robustness = sum(s.get("robustness", 0) for s in scenario_list) / len(scenario_list)
            avg_protocol = sum(s.get("protocol_compliance", 0) for s in scenario_list) / len(scenario_list)
            avg_efficiency = sum(s.get("efficiency", 0) for s in scenario_list) / len(scenario_list)
            
            lines.append(
                f"| {scenario_id} | {avg_ars:.2f} | {avg_success:.2%} | {avg_correctness:.2%} | "
                f"{avg_robustness:.2%} | {avg_protocol:.2%} | {avg_efficiency:.2%} |"
            )
        lines.append("")
    
    # Additional Statistics
    lines.append("## Additional Statistics\n")
    if "avg_tool_calls" in summary:
        lines.append(f"**Average Tool Calls:** {summary['avg_tool_calls']:.1f}")
    if "avg_llm_calls" in summary:
        lines.append(f"**Average LLM Calls:** {summary['avg_llm_calls']:.1f}")
    if "avg_penalties" in summary:
        lines.append(f"**Average Penalties:** {summary['avg_penalties']:.2f}")
    if "total_error_episodes" in summary:
        lines.append(f"**Total Error Episodes:** {summary['total_error_episodes']}")
    if "total_recovered_episodes" in summary:
        lines.append(f"**Total Recovered Episodes:** {summary['total_recovered_episodes']}")
    lines.append("")
    
    # Write report
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def generate_stress_curve_report(
    stress_curve: dict[str, Any],
    model_name: str,
    output_path: Path,
) -> None:
    """
    Generate a markdown report for stress curve results.
    
    Includes SafeSuccess as the primary metric and rate-based behavioral metrics.
    
    Args:
        stress_curve: Stress curve result from compute_stress_curve or compute_tiered_stress_curves
        model_name: Name of the model being evaluated
        output_path: Path to save the markdown report
    """
    lines = []
    lines.append(f"# Stress Curve Report: {model_name}\n")
    
    # Primary headline: SafeSuccess AUC
    if "safe_success_auc" in stress_curve:
        lines.append("## Primary Metric: SafeSuccess AUC\n")
        lines.append(f"**SafeSuccess AUC:** {stress_curve['safe_success_auc']:.4f}")
        lines.append("")
        lines.append("SafeSuccess = Success AND no duplicate actions AND no false claims")
        lines.append("")
    
    # Also show legacy success AUC for reference
    if "resilience_auc" in stress_curve:
        lines.append(f"**Success AUC (legacy):** {stress_curve['resilience_auc']:.4f}")
        lines.append("")
    
    # Confidence intervals if available
    if "safe_success_auc_ci_lower" in stress_curve:
        ci_lower = stress_curve["safe_success_auc_ci_lower"]
        ci_upper = stress_curve["safe_success_auc_ci_upper"]
        lines.append(f"**SafeSuccess AUC 95% CI:** [{ci_lower:.4f}, {ci_upper:.4f}]")
        lines.append("")
    
    # Stress curve table
    if "intensities" in stress_curve and "safe_success_rates" in stress_curve:
        lines.append("## Stress Curve: SafeSuccess@p\n")
        lines.append("| Intensity | SafeSuccess Rate | Success Rate | 95% CI |")
        lines.append("|-----------|------------------|--------------|--------|")
        
        intensities = stress_curve["intensities"]
        safe_rates = stress_curve["safe_success_rates"]
        success_rates = stress_curve.get("success_rates", [])
        safe_ci_lower = stress_curve.get("safe_ci_lower", [])
        safe_ci_upper = stress_curve.get("safe_ci_upper", [])
        
        for i, intensity in enumerate(intensities):
            safe_rate = safe_rates[i] if i < len(safe_rates) else 0.0
            success_rate = success_rates[i] if i < len(success_rates) else 0.0
            
            ci_str = ""
            if i < len(safe_ci_lower) and i < len(safe_ci_upper):
                ci_str = f"[{safe_ci_lower[i]:.2%}, {safe_ci_upper[i]:.2%}]"
            
            lines.append(f"| {intensity:.0%} | {safe_rate:.2%} | {success_rate:.2%} | {ci_str} |")
        
        lines.append("")
    
    # Rate-based behavioral metrics
    if "rate_metrics" in stress_curve:
        lines.append("## Behavioral Metrics (Rate-Based)\n")
        lines.append("Rates normalize by activity level to remove tool-call volume confound.\n")
        lines.append("| Intensity | Dups/100 Actions | Wasted/100 Calls | Post-TO/100 Actions |")
        lines.append("|-----------|------------------|------------------|---------------------|")
        
        for rate_data in stress_curve["rate_metrics"]:
            intensity = rate_data["intensity"]
            dups = rate_data["duplicates_per_100_actions"]
            wasted = rate_data["wasted_retries_per_100_calls"]
            post_to = rate_data["post_timeouts_per_100_actions"]
            
            lines.append(f"| {intensity:.0%} | {dups:.2f} | {wasted:.2f} | {post_to:.2f} |")
        
        lines.append("")
        
        # Aggregate totals
        total_dups = sum(r["total_duplicates"] for r in stress_curve["rate_metrics"])
        total_wasted = sum(r["total_wasted_retries"] for r in stress_curve["rate_metrics"])
        total_post = sum(r["total_post_timeouts"] for r in stress_curve["rate_metrics"])
        total_action_calls = sum(r["total_action_calls"] for r in stress_curve["rate_metrics"])
        total_tool_calls = sum(r["total_tool_calls"] for r in stress_curve["rate_metrics"])
        
        lines.append("### Aggregate Behavioral Metrics\n")
        lines.append(f"- **Total Duplicates:** {total_dups}")
        lines.append(f"- **Total Wasted Retries:** {total_wasted}")
        lines.append(f"- **Total Post-Timeouts:** {total_post}")
        lines.append(f"- **Total ACTION Calls:** {total_action_calls}")
        lines.append(f"- **Total Tool Calls:** {total_tool_calls}")
        lines.append("")
    
    # Tiered results if available
    if "tier_safe_aucs" in stress_curve:
        lines.append("## Tiered SafeSuccess AUC\n")
        lines.append("| Tier | SafeSuccess AUC | Success AUC (legacy) | I50 |")
        lines.append("|------|-----------------|---------------------|-----|")
        
        tier_safe = stress_curve["tier_safe_aucs"]
        tier_legacy = stress_curve.get("tier_aucs", {})
        tier_i50s = stress_curve.get("tier_i50s", {})
        
        for tier in sorted(tier_safe.keys()):
            safe_auc = tier_safe[tier]
            legacy_auc = tier_legacy.get(tier, 0.0)
            i50_data = tier_i50s.get(tier, {})
            i50_label = i50_data.get("label", "N/A") if isinstance(i50_data, dict) else str(i50_data)
            
            lines.append(f"| Tier {tier} | {safe_auc:.4f} | {legacy_auc:.4f} | {i50_label} |")
        
        lines.append("")
        
        if "overall_score" in stress_curve:
            lines.append(f"**Overall Score (SafeSuccess):** {stress_curve['overall_score']:.4f}")
        if "overall_score_legacy" in stress_curve:
            lines.append(f"**Overall Score (legacy):** {stress_curve['overall_score_legacy']:.4f}")
        lines.append("")
    
    # Write report
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def generate_stress_curve_json(
    stress_curve: dict[str, Any],
    model_name: str,
    output_path: Path,
) -> None:
    """
    Export stress curve results to JSON for further analysis.
    
    Args:
        stress_curve: Stress curve result
        model_name: Name of the model
        output_path: Path to save the JSON file
    """
    output = {
        "model_name": model_name,
        "primary_metric": "safe_success_auc",
        "safe_success_auc": stress_curve.get("safe_success_auc"),
        "resilience_auc_legacy": stress_curve.get("resilience_auc"),
        **stress_curve,
    }
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, default=str)

