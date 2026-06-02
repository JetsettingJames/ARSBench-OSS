"""Simplified evaluation module - stress curves only."""

from arsbench.evaluation.stress_curves import (
    compute_stress_curve,
    compute_stress_curve_with_ci,
    compute_stress_curve_with_gate,
    compute_resilience_auc,
    compute_descriptive_recovery_stats,
    compute_tiered_stress_curves,
    compute_i50,
    compute_overall_score,
    bootstrap_auc_ci,
    bootstrap_auc_difference_ci,
    validate_zero_percent_gate,
)
from arsbench.evaluation.metrics import (
    compute_safe_success,
    compute_rate_metrics,
    compute_behavioral_metrics,
    compute_duplicate_action_rate,
)
from arsbench.evaluation.reporting import (
    generate_stress_curve_report,
    generate_stress_curve_json,
)

__all__ = [
    # Stress curves
    "compute_stress_curve",
    "compute_stress_curve_with_ci",
    "compute_stress_curve_with_gate",
    "compute_resilience_auc",
    "compute_descriptive_recovery_stats",
    "compute_tiered_stress_curves",
    "compute_i50",
    "compute_overall_score",
    # Bootstrap CIs
    "bootstrap_auc_ci",
    "bootstrap_auc_difference_ci",
    # 0% gate validation
    "validate_zero_percent_gate",
    # SafeSuccess and rate metrics
    "compute_safe_success",
    "compute_rate_metrics",
    "compute_behavioral_metrics",
    "compute_duplicate_action_rate",
    # Reporting
    "generate_stress_curve_report",
    "generate_stress_curve_json",
]
