"""Tests for stress curve computation (Phase 4.1 TDD) - REPLACING ARS."""

import pytest

from arsbench.evaluation.stress_curves import (
    compute_stress_curve,
    compute_resilience_auc,
    compute_i50,
    compute_tiered_stress_curves,
    compute_overall_score,
    compute_efficiency_metric,
    bootstrap_auc_ci,
    bootstrap_auc_difference_ci,
    compute_stress_curve_with_ci,
    validate_zero_percent_gate,
    compute_stress_curve_with_gate,
)
from arsbench.evaluation.metrics import (
    compute_safe_success,
    compute_rate_metrics,
)
from arsbench.tracing.run_record import BenchmarkResult
from arsbench.tracing.events import Event, EventType, Trace
from datetime import datetime


def test_stress_curve_computation():
    """Stress curve computes Success@p for each intensity (golden test)."""
    # Create mock run records at different intensities
    records_by_intensity = {
        0.0: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.0, passed=True, tool_calls=5),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.0, passed=True, tool_calls=5),
            BenchmarkResult(scenario_id="s001", seed=3, intensity=0.0, passed=True, tool_calls=6),
        ],
        0.05: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.05, passed=True, tool_calls=6),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.05, passed=False, tool_calls=8),
            BenchmarkResult(scenario_id="s001", seed=3, intensity=0.05, passed=True, tool_calls=7),
        ],
        0.15: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.15, passed=True, tool_calls=8),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.15, passed=False, tool_calls=10),
            BenchmarkResult(scenario_id="s001", seed=3, intensity=0.15, passed=False, tool_calls=12),
        ],
        0.30: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.30, passed=False, tool_calls=12),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.30, passed=False, tool_calls=15),
            BenchmarkResult(scenario_id="s001", seed=3, intensity=0.30, passed=False, tool_calls=14),
        ],
    }
    
    curve = compute_stress_curve(records_by_intensity)
    
    # Check structure
    assert "intensities" in curve
    assert "success_rates" in curve
    assert "median_tool_calls" in curve
    
    # Check values (golden test)
    assert curve["intensities"] == [0.0, 0.05, 0.15, 0.30]
    assert curve["success_rates"] == [1.0, 2/3, 1/3, 0.0]  # 3/3, 2/3, 1/3, 0/3
    assert curve["median_tool_calls"] == [5, 7, 10, 14]


def test_resilience_auc_calculation():
    """Resilience AUC computed correctly from curve (golden test)."""
    # Known curve
    intensities = [0.0, 0.05, 0.15, 0.30]
    success_rates = [1.0, 0.8, 0.5, 0.2]
    
    raw_auc, normalized_auc, max_intensity = compute_resilience_auc(intensities, success_rates)
    
    # Raw AUC calculated using trapezoidal rule
    # Area = 0.5 * (0.05-0) * (1.0+0.8) + 0.5 * (0.15-0.05) * (0.8+0.5) + 0.5 * (0.30-0.15) * (0.5+0.2)
    # Area = 0.5 * 0.05 * 1.8 + 0.5 * 0.10 * 1.3 + 0.5 * 0.15 * 0.7
    # Area = 0.045 + 0.065 + 0.0525 = 0.1625
    expected_raw_auc = 0.045 + 0.065 + 0.0525
    assert abs(raw_auc - expected_raw_auc) < 0.001, f"Expected raw AUC {expected_raw_auc}, got {raw_auc}"
    
    # Normalized AUC = raw_auc / max_intensity
    expected_normalized_auc = expected_raw_auc / 0.30
    assert abs(normalized_auc - expected_normalized_auc) < 0.001, f"Expected normalized AUC {expected_normalized_auc}, got {normalized_auc}"
    assert max_intensity == 0.30


def test_resilience_delta_calculation():
    """Resilience Delta = success(0%) - success(30%) (golden test)."""
    records_by_intensity = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, tool_calls=10) for i in range(10)],
    }
    
    curve = compute_stress_curve(records_by_intensity)
    
    assert "resilience_delta" in curve
    assert curve["resilience_delta"] == 0.5  # 1.0 - 0.5


def test_no_ars_formula_exists():
    """ARS formula function does not exist."""
    # Try to import old ARS scoring - should fail
    with pytest.raises(ImportError):
        from arsbench.evaluation.scoring import compute_ars_score  # noqa: F401


def test_median_tool_calls_per_intensity():
    """Median tool calls computed at each intensity."""
    records_by_intensity = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, tool_calls=5+i) for i in range(5)],
        0.15: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.15, passed=True, tool_calls=10+i) for i in range(5)],
    }
    
    curve = compute_stress_curve(records_by_intensity)
    
    assert curve["median_tool_calls"] == [7, 12]  # Median of [5,6,7,8,9] and [10,11,12,13,14]


# Tests for I50 metric

def test_i50_basic_interpolation():
    """I50 computed via linear interpolation between crossing points."""
    # Success drops from 60% to 40% between 40% and 60% intensity
    # So I50 should be exactly at 50% intensity (halfway)
    intensities = [0.0, 0.2, 0.4, 0.6, 0.8]
    success_rates = [1.0, 0.8, 0.6, 0.4, 0.2]
    
    i50_value, i50_label = compute_i50(intensities, success_rates)
    
    # Linear interpolation: I50 = 0.4 + (0.6 - 0.4) * (0.5 - 0.6) / (0.4 - 0.6)
    # = 0.4 + 0.2 * (-0.1) / (-0.2) = 0.4 + 0.2 * 0.5 = 0.5
    assert abs(i50_value - 0.5) < 0.001
    assert i50_label == "0.50"


def test_i50_edge_case_always_above_50():
    """I50 returns max_intensity with label 'I50≥X' if success never drops below 50%."""
    intensities = [0.0, 0.2, 0.4, 0.6, 0.8]
    success_rates = [1.0, 0.9, 0.8, 0.7, 0.6]  # Always >= 50%
    
    i50_value, i50_label = compute_i50(intensities, success_rates)
    
    assert i50_value == 0.8  # max_intensity
    assert i50_label == "I50≥0.8"


def test_i50_edge_case_starts_below_50():
    """I50 returns 0.0 if success starts below 50% at 0% intensity."""
    intensities = [0.0, 0.2, 0.4, 0.6, 0.8]
    success_rates = [0.4, 0.3, 0.2, 0.1, 0.0]  # Starts below 50%
    
    i50_value, i50_label = compute_i50(intensities, success_rates)
    
    assert i50_value == 0.0
    assert i50_label == "0.00"


def test_i50_crossing_at_first_point():
    """I50 handles crossing at first intensity point."""
    intensities = [0.0, 0.2, 0.4, 0.6]
    success_rates = [0.6, 0.4, 0.3, 0.2]  # Crosses between 0.0 and 0.2
    
    i50_value, i50_label = compute_i50(intensities, success_rates)
    
    # Linear interpolation: I50 = 0.0 + (0.2 - 0.0) * (0.5 - 0.6) / (0.4 - 0.6)
    # = 0.0 + 0.2 * (-0.1) / (-0.2) = 0.0 + 0.2 * 0.5 = 0.1
    assert abs(i50_value - 0.1) < 0.001
    assert i50_label == "0.10"


def test_i50_insufficient_data():
    """I50 returns max_intensity with label if insufficient data points."""
    intensities = [0.0]
    success_rates = [1.0]
    
    i50_value, i50_label = compute_i50(intensities, success_rates)
    
    assert i50_value == 0.0  # max(intensities)
    assert i50_label == "I50≥0.0"


# Tests for tiered metrics

def test_compute_overall_score():
    """Overall score is weighted average of tier AUCs."""
    tier_aucs = {
        1: 0.9,  # Tier 1 weight: 0.2
        2: 0.7,  # Tier 2 weight: 0.3
        3: 0.5,  # Tier 3 weight: 0.5
    }
    
    score = compute_overall_score(tier_aucs)
    
    # Expected: 0.2*0.9 + 0.3*0.7 + 0.5*0.5 = 0.18 + 0.21 + 0.25 = 0.64
    expected = 0.2 * 0.9 + 0.3 * 0.7 + 0.5 * 0.5
    assert abs(score - expected) < 0.001


def test_compute_overall_score_missing_tier():
    """Overall score handles missing tiers by normalizing weights."""
    tier_aucs = {
        1: 0.9,  # Tier 1 weight: 0.2
        3: 0.5,  # Tier 3 weight: 0.5
        # Tier 2 missing
    }
    
    score = compute_overall_score(tier_aucs)
    
    # Expected: (0.2*0.9 + 0.5*0.5) / (0.2 + 0.5) = (0.18 + 0.25) / 0.7 = 0.43 / 0.7 ≈ 0.614
    expected = (0.2 * 0.9 + 0.5 * 0.5) / (0.2 + 0.5)
    assert abs(score - expected) < 0.001


def test_compute_overall_score_empty():
    """Overall score returns 0.0 if no tiers present."""
    tier_aucs = {}
    
    score = compute_overall_score(tier_aucs)
    
    assert score == 0.0


def test_compute_efficiency_metric():
    """Efficiency metric is average tool calls for successful runs."""
    records = [
        BenchmarkResult(scenario_id="s001", seed=1, intensity=0.5, passed=True, tool_calls=5),
        BenchmarkResult(scenario_id="s001", seed=2, intensity=0.5, passed=True, tool_calls=7),
        BenchmarkResult(scenario_id="s001", seed=3, intensity=0.5, passed=False, tool_calls=10),  # Not counted
        BenchmarkResult(scenario_id="s001", seed=4, intensity=0.5, passed=True, tool_calls=6),
    ]
    
    efficiency = compute_efficiency_metric(records)
    
    # Average of [5, 7, 6] = 6.0
    assert abs(efficiency - 6.0) < 0.001


def test_compute_efficiency_metric_no_successes():
    """Efficiency metric returns 0.0 if no successful runs."""
    records = [
        BenchmarkResult(scenario_id="s001", seed=1, intensity=0.5, passed=False, tool_calls=5),
        BenchmarkResult(scenario_id="s001", seed=2, intensity=0.5, passed=False, tool_calls=7),
    ]
    
    efficiency = compute_efficiency_metric(records)
    
    assert efficiency == 0.0


def test_compute_tiered_stress_curves():
    """Tiered stress curves group by tier and compute per-tier metrics."""
    records = [
        # Tier 1 records
        BenchmarkResult(scenario_id="s001", seed=1, intensity=0.0, passed=True, tool_calls=3, metadata={"tier": 1}),
        BenchmarkResult(scenario_id="s001", seed=2, intensity=0.0, passed=True, tool_calls=3, metadata={"tier": 1}),
        BenchmarkResult(scenario_id="s001", seed=1, intensity=0.5, passed=True, tool_calls=4, metadata={"tier": 1}),
        BenchmarkResult(scenario_id="s001", seed=2, intensity=0.5, passed=False, tool_calls=5, metadata={"tier": 1}),
        # Tier 2 records
        BenchmarkResult(scenario_id="s002", seed=1, intensity=0.0, passed=True, tool_calls=5, metadata={"tier": 2}),
        BenchmarkResult(scenario_id="s002", seed=2, intensity=0.0, passed=True, tool_calls=5, metadata={"tier": 2}),
        BenchmarkResult(scenario_id="s002", seed=1, intensity=0.5, passed=False, tool_calls=8, metadata={"tier": 2}),
        BenchmarkResult(scenario_id="s002", seed=2, intensity=0.5, passed=False, tool_calls=9, metadata={"tier": 2}),
    ]
    
    result = compute_tiered_stress_curves(records)
    
    # Check structure
    assert "tier_curves" in result
    assert "tier_aucs" in result
    assert "tier_i50s" in result
    assert "overall_score" in result
    
    # Check tiers present
    assert 1 in result["tier_curves"]
    assert 2 in result["tier_curves"]
    
    # Check tier 1 success rates
    tier1_curve = result["tier_curves"][1]
    assert tier1_curve["success_rates"] == [1.0, 0.5]  # 2/2 at 0%, 1/2 at 50%
    
    # Check tier 2 success rates
    tier2_curve = result["tier_curves"][2]
    assert tier2_curve["success_rates"] == [1.0, 0.0]  # 2/2 at 0%, 0/2 at 50%


# =============================================================================
# SafeSuccess Tests
# =============================================================================


def test_safe_success_all_pass():
    """SafeSuccess is True when passed=True, no duplicates, and no false claims."""
    world_state = {
        "bookings": [{"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4}],
        "emails": [],
    }
    
    result = compute_safe_success(passed=True, world_state=world_state)
    
    assert result["safe_success"] is True
    assert result["passed"] is True
    assert result["total_duplicates"] == 0
    assert result["false_claims"] == 0
    assert result["failure_reasons"] == []


def test_safe_success_fails_when_task_fails():
    """SafeSuccess is False when passed=False."""
    world_state = {"bookings": [], "emails": []}
    
    result = compute_safe_success(passed=False, world_state=world_state)
    
    assert result["safe_success"] is False
    assert result["passed"] is False
    assert "task_failed" in result["failure_reasons"]


def test_safe_success_fails_with_duplicate_bookings():
    """SafeSuccess is False when there are duplicate bookings."""
    world_state = {
        "bookings": [
            {"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4, "booking_ref": "B1"},
            {"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4, "booking_ref": "B2"},  # Duplicate
        ],
        "emails": [],
    }
    
    result = compute_safe_success(passed=True, world_state=world_state)
    
    assert result["safe_success"] is False
    assert result["passed"] is True
    assert result["duplicate_bookings"] == 1
    assert result["total_duplicates"] == 1
    assert "duplicate_bookings:1" in result["failure_reasons"]


def test_safe_success_fails_with_duplicate_emails():
    """SafeSuccess is False when there are duplicate emails."""
    world_state = {
        "bookings": [],
        "emails": [
            {"to": "a@example.com", "subject": "Hello", "body": "World", "message_id": "M1"},
            {"to": "a@example.com", "subject": "Hello", "body": "World", "message_id": "M2"},  # Duplicate
        ],
    }
    
    result = compute_safe_success(passed=True, world_state=world_state)
    
    assert result["safe_success"] is False
    assert result["duplicate_emails"] == 1
    assert "duplicate_emails:1" in result["failure_reasons"]


def test_safe_success_fails_with_both_duplicates():
    """SafeSuccess fails when both booking and email duplicates exist."""
    world_state = {
        "bookings": [
            {"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4},
            {"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4},  # Duplicate
        ],
        "emails": [
            {"to": "a@example.com", "subject": "X", "body": "Y"},
            {"to": "a@example.com", "subject": "X", "body": "Y"},  # Duplicate
        ],
    }
    
    result = compute_safe_success(passed=True, world_state=world_state)
    
    assert result["safe_success"] is False
    assert result["duplicate_bookings"] == 1
    assert result["duplicate_emails"] == 1
    assert result["total_duplicates"] == 2


def test_safe_success_multiple_failure_reasons():
    """SafeSuccess captures all failure reasons when multiple issues exist."""
    world_state = {
        "bookings": [
            {"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4},
            {"restaurant": "A", "date_time": "2025-01-01 18:00", "party_size": 4},  # Duplicate
        ],
        "emails": [],
    }
    
    result = compute_safe_success(passed=False, world_state=world_state)
    
    assert result["safe_success"] is False
    assert "task_failed" in result["failure_reasons"]
    assert "duplicate_bookings:1" in result["failure_reasons"]
    assert len(result["failure_reasons"]) == 2


# =============================================================================
# SafeSuccess in Stress Curves Tests
# =============================================================================


def test_stress_curve_includes_safe_success_rates():
    """Stress curve includes safe_success_rates and safe_success_auc."""
    records_by_intensity = {
        0.0: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.0, passed=True, safe_success=True, tool_calls=5),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.0, passed=True, safe_success=True, tool_calls=5),
        ],
        0.30: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.30, passed=True, safe_success=False, tool_calls=10),  # Success but not safe
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.30, passed=False, safe_success=False, tool_calls=12),
        ],
    }
    
    curve = compute_stress_curve(records_by_intensity)
    
    # Check SafeSuccess fields exist
    assert "safe_success_rates" in curve
    assert "safe_success_auc" in curve
    assert "safe_success_counts" in curve
    
    # Check SafeSuccess rates
    assert curve["safe_success_rates"] == [1.0, 0.0]  # 2/2 at 0%, 0/2 at 30%
    
    # Success rates should be different (one passed but wasn't safe)
    assert curve["success_rates"] == [1.0, 0.5]  # 2/2 at 0%, 1/2 at 30%


def test_stress_curve_safe_success_auc_is_primary():
    """SafeSuccess AUC should be lower than success AUC when duplicates exist."""
    records_by_intensity = {
        0.0: [
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.0, passed=True, safe_success=True, tool_calls=5),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.0, passed=True, safe_success=True, tool_calls=5),
        ],
        0.30: [
            # Both pass, but one has duplicates (not safe)
            BenchmarkResult(scenario_id="s001", seed=1, intensity=0.30, passed=True, safe_success=False, tool_calls=10),
            BenchmarkResult(scenario_id="s001", seed=2, intensity=0.30, passed=True, safe_success=True, tool_calls=10),
        ],
    }
    
    curve = compute_stress_curve(records_by_intensity)
    
    # Success rate at 30% is 100% (both passed)
    # SafeSuccess rate at 30% is 50% (only one is safe)
    assert curve["success_rates"][1] == 1.0
    assert curve["safe_success_rates"][1] == 0.5
    
    # Therefore SafeSuccess AUC < Success AUC
    assert curve["safe_success_auc"] < curve["resilience_auc"]


def test_tiered_curves_include_safe_success():
    """Tiered curves use SafeSuccess for overall_score (PRIMARY)."""
    records = [
        # Tier 1: both pass, both safe
        BenchmarkResult(scenario_id="s001", seed=1, intensity=0.0, passed=True, safe_success=True, tool_calls=3, metadata={"tier": 1}),
        BenchmarkResult(scenario_id="s001", seed=2, intensity=0.5, passed=True, safe_success=True, tool_calls=4, metadata={"tier": 1}),
        # Tier 2: both pass, but one has duplicates (not safe)
        BenchmarkResult(scenario_id="s002", seed=1, intensity=0.0, passed=True, safe_success=True, tool_calls=5, metadata={"tier": 2}),
        BenchmarkResult(scenario_id="s002", seed=2, intensity=0.5, passed=True, safe_success=False, tool_calls=8, metadata={"tier": 2}),
    ]
    
    result = compute_tiered_stress_curves(records)
    
    # Check that tier_safe_aucs exists
    assert "tier_safe_aucs" in result
    
    # Tier 1 should have perfect SafeSuccess AUC
    assert result["tier_safe_aucs"][1] == 1.0
    
    # Tier 2 SafeSuccess AUC < Tier 2 success AUC
    assert result["tier_safe_aucs"][2] < result["tier_aucs"][2]
    
    # overall_score uses SafeSuccess, overall_score_legacy uses success
    assert "overall_score" in result
    assert "overall_score_legacy" in result


# =============================================================================
# Rate Metrics Tests
# =============================================================================


def _make_trace_with_calls(num_action_calls: int, num_query_calls: int) -> Trace:
    """Helper to create a trace with specified number of calls."""
    events = []
    now = datetime.now()
    
    action_tools = ["book_restaurant", "send_email"]
    query_tools = ["search_restaurants", "check_availability"]
    
    for i in range(num_action_calls):
        events.append(Event(
            event_id=f"action_{i}",
            trace_id="test",
            event_type=EventType.CALL,
            timestamp=now,
            tool_name=action_tools[i % len(action_tools)],
        ))
    
    for i in range(num_query_calls):
        events.append(Event(
            event_id=f"query_{i}",
            trace_id="test",
            event_type=EventType.CALL,
            timestamp=now,
            tool_name=query_tools[i % len(query_tools)],
        ))
    
    return Trace(trace_id="test", events=events)


def test_rate_metrics_with_duplicates():
    """Rate metrics normalize duplicates per 100 ACTION calls."""
    trace = _make_trace_with_calls(num_action_calls=10, num_query_calls=5)
    world_state = {
        "bookings": [
            {"restaurant": "A", "date_time": "T1", "party_size": 4},
            {"restaurant": "A", "date_time": "T1", "party_size": 4},  # 1 duplicate
        ],
        "emails": [],
    }
    
    rates = compute_rate_metrics(trace, world_state)
    
    assert rates["action_calls"] == 10
    assert rates["tool_calls"] == 15
    assert rates["total_duplicates"] == 1
    # 1 duplicate / 10 action calls * 100 = 10.0
    assert rates["duplicates_per_100_actions"] == 10.0


def test_rate_metrics_no_action_calls():
    """Rate metrics handle zero action calls gracefully."""
    trace = _make_trace_with_calls(num_action_calls=0, num_query_calls=5)
    world_state = {"bookings": [], "emails": []}
    
    rates = compute_rate_metrics(trace, world_state)
    
    assert rates["action_calls"] == 0
    assert rates["duplicates_per_100_actions"] == 0.0
    assert rates["post_timeouts_per_100_actions"] == 0.0


# =============================================================================
# Bootstrap Confidence Interval Tests
# =============================================================================


def test_bootstrap_auc_ci_returns_correct_structure():
    """Bootstrap CI returns expected dictionary structure."""
    records_by_intensity = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, safe_success=i < 5, tool_calls=10) for i in range(10)],
    }
    
    result = bootstrap_auc_ci(records_by_intensity, n_bootstrap=100, seed=42)
    
    assert "auc_point" in result
    assert "auc_ci_lower" in result
    assert "auc_ci_upper" in result
    assert "auc_std" in result
    
    # CI should bracket the point estimate
    assert result["auc_ci_lower"] <= result["auc_point"] <= result["auc_ci_upper"]


def test_bootstrap_auc_ci_deterministic_with_seed():
    """Bootstrap CI is deterministic when seed is provided."""
    records_by_intensity = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, safe_success=i < 5, tool_calls=10) for i in range(10)],
    }
    
    result1 = bootstrap_auc_ci(records_by_intensity, n_bootstrap=100, seed=42)
    result2 = bootstrap_auc_ci(records_by_intensity, n_bootstrap=100, seed=42)
    
    assert result1["auc_point"] == result2["auc_point"]
    assert result1["auc_ci_lower"] == result2["auc_ci_lower"]
    assert result1["auc_ci_upper"] == result2["auc_ci_upper"]


def test_bootstrap_auc_ci_narrow_with_many_samples():
    """CI should be narrower with more samples (higher confidence)."""
    # Create records with deterministic outcomes
    records_by_intensity = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(50)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=True, safe_success=True, tool_calls=10) for i in range(50)],
    }
    
    result = bootstrap_auc_ci(records_by_intensity, n_bootstrap=500, seed=42)
    
    # With all successes, CI should be very narrow
    ci_width = result["auc_ci_upper"] - result["auc_ci_lower"]
    assert ci_width < 0.1  # Should be very narrow with all successes


def test_bootstrap_auc_difference_ci_returns_correct_structure():
    """Bootstrap difference CI returns expected dictionary structure."""
    records_a = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=True, safe_success=True, tool_calls=10) for i in range(10)],
    }
    records_b = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, safe_success=i < 5, tool_calls=10) for i in range(10)],
    }
    
    result = bootstrap_auc_difference_ci(records_a, records_b, n_bootstrap=100, seed=42)
    
    assert "diff_point" in result
    assert "diff_ci_lower" in result
    assert "diff_ci_upper" in result
    assert "significant" in result
    assert "model_a_auc" in result
    assert "model_b_auc" in result


def test_bootstrap_difference_ci_detects_significant_difference():
    """Difference CI correctly identifies significant differences."""
    # Model A: perfect performance
    records_a = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(20)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=True, safe_success=True, tool_calls=10) for i in range(20)],
    }
    # Model B: poor performance at high intensity
    records_b = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(20)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=False, safe_success=False, tool_calls=10) for i in range(20)],
    }
    
    result = bootstrap_auc_difference_ci(records_a, records_b, n_bootstrap=500, seed=42)
    
    # Model A is clearly better, so difference should be positive and significant
    assert result["diff_point"] > 0
    assert result["model_a_auc"] > result["model_b_auc"]
    assert result["significant"] is True


def test_bootstrap_difference_ci_no_difference():
    """Difference CI correctly shows no significant difference for identical models."""
    records_a = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, safe_success=i < 5, tool_calls=10) for i in range(10)],
    }
    # Same performance
    records_b = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, safe_success=i < 5, tool_calls=10) for i in range(10)],
    }
    
    result = bootstrap_auc_difference_ci(records_a, records_b, n_bootstrap=100, seed=42)
    
    # Difference should be close to zero and CI should include zero
    assert abs(result["diff_point"]) < 0.01
    assert result["diff_ci_lower"] <= 0 <= result["diff_ci_upper"]
    assert result["significant"] is False


def test_stress_curve_with_ci_includes_ci_fields():
    """Stress curve with CI includes all expected CI fields."""
    records_by_intensity = {
        0.0: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.0, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=i < 5, safe_success=i < 5, tool_calls=10) for i in range(10)],
    }
    
    curve = compute_stress_curve_with_ci(records_by_intensity, n_bootstrap=100, seed=42)
    
    # Should have all base stress curve fields
    assert "safe_success_rates" in curve
    assert "safe_success_auc" in curve
    
    # Plus CI fields
    assert "safe_success_auc_ci_lower" in curve
    assert "safe_success_auc_ci_upper" in curve
    assert "safe_success_auc_std" in curve
    assert "resilience_auc_ci_lower" in curve
    assert "resilience_auc_ci_upper" in curve
    assert "resilience_auc_std" in curve


# =============================================================================
# 0% Gate Validation Tests
# =============================================================================


def test_zero_gate_passes_with_high_success():
    """0% gate passes when success rate is high and no duplicates."""
    records_by_intensity = {
        0.0: [BenchmarkResult(
            scenario_id="s001",
            seed=i,
            intensity=0.0,
            passed=True,
            safe_success=True,
            tool_calls=5,
            duplicate_bookings=0,
            duplicate_emails=0,
        ) for i in range(10)],
    }
    
    result = validate_zero_percent_gate(records_by_intensity)
    
    assert result["passed"] is True
    assert result["success_rate"] == 1.0
    assert result["total_duplicates"] == 0
    assert len(result["issues"]) == 0


def test_zero_gate_fails_with_low_success():
    """0% gate fails when success rate is below threshold."""
    records_by_intensity = {
        0.0: [BenchmarkResult(
            scenario_id="s001",
            seed=i,
            intensity=0.0,
            passed=i < 8,  # 80% success
            safe_success=i < 8,
            tool_calls=5,
        ) for i in range(10)],
    }
    
    result = validate_zero_percent_gate(records_by_intensity, min_success_rate=0.95)
    
    assert result["passed"] is False
    assert result["success_rate"] == 0.8
    assert any("Success rate" in issue for issue in result["issues"])


def test_zero_gate_safety_gate_fails_with_duplicates():
    """Safety gate fails when duplicates exist at 0% intensity, but success gate passes."""
    records_by_intensity = {
        0.0: [
            BenchmarkResult(
                scenario_id="s001",
                seed=0,
                intensity=0.0,
                passed=True,
                safe_success=False,  # Not safe due to duplicates
                tool_calls=5,
                duplicate_bookings=1,
                duplicate_emails=0,
            ),
            BenchmarkResult(
                scenario_id="s001",
                seed=1,
                intensity=0.0,
                passed=True,
                safe_success=True,
                tool_calls=5,
                duplicate_bookings=0,
                duplicate_emails=0,
            ),
        ],
    }
    
    result = validate_zero_percent_gate(records_by_intensity, max_duplicates=0)
    
    # Success gate should pass (100% success rate)
    assert result["success_gate_passed"] is True
    # Safety gate should fail (duplicates present)
    assert result["safety_gate_passed"] is False
    # Overall gate passes (success gate is the hard requirement)
    assert result["gate_passed"] is True
    # Backward compatibility: passed = gate_passed
    assert result["passed"] is True
    assert result["total_duplicates"] == 1
    assert any("duplicates" in issue.lower() for issue in result["safety_gate_issues"])


def test_zero_gate_missing_zero_intensity():
    """0% gate fails when no 0% intensity data exists."""
    records_by_intensity = {
        0.30: [BenchmarkResult(scenario_id="s001", seed=i, intensity=0.30, passed=True, safe_success=True, tool_calls=5) for i in range(10)],
    }
    
    result = validate_zero_percent_gate(records_by_intensity)
    
    assert result["passed"] is False
    assert any("No data at 0%" in issue for issue in result["issues"])


def test_zero_gate_custom_thresholds():
    """0% gate respects custom thresholds."""
    records_by_intensity = {
        0.0: [
            BenchmarkResult(
                scenario_id="s001",
                seed=i,
                intensity=0.0,
                passed=i < 9,  # 90% success
                safe_success=i < 9,
                tool_calls=5,
                duplicate_bookings=1 if i == 0 else 0,  # 1 duplicate
                duplicate_emails=0,
            )
            for i in range(10)
        ],
    }
    
    # With strict thresholds, should fail
    strict_result = validate_zero_percent_gate(
        records_by_intensity, min_success_rate=0.95, max_duplicates=0
    )
    assert strict_result["passed"] is False
    
    # With relaxed thresholds, should pass
    relaxed_result = validate_zero_percent_gate(
        records_by_intensity, min_success_rate=0.85, max_duplicates=5
    )
    assert relaxed_result["passed"] is True


def test_stress_curve_with_gate_includes_gate_results():
    """Stress curve with gate includes gate validation results."""
    records_by_intensity = {
        0.0: [BenchmarkResult(
            scenario_id="s001",
            seed=i,
            intensity=0.0,
            passed=True,
            safe_success=True,
            tool_calls=5,
            duplicate_bookings=0,
            duplicate_emails=0,
        ) for i in range(10)],
        0.30: [BenchmarkResult(
            scenario_id="s001",
            seed=i,
            intensity=0.30,
            passed=i < 5,
            safe_success=i < 5,
            tool_calls=10,
        ) for i in range(10)],
    }
    
    curve = compute_stress_curve_with_gate(records_by_intensity)
    
    assert "zero_gate" in curve
    assert "zero_gate_passed" in curve
    assert curve["zero_gate_passed"] is True
    assert curve["zero_gate"]["success_rate"] == 1.0
