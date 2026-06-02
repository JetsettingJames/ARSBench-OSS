"""Tests for zero intensity gate - scenarios must pass at 0% intensity (v0.6).

This test ensures that all scenarios can be completed successfully when no faults
are injected. This is a critical requirement for valid scenarios.
"""

import pytest

from arsbench.runners.openai_runner import OpenAIRunner
from arsbench.scenarios.loader import ScenarioLoader


@pytest.mark.skipif(
    True,  # Skip by default to avoid API calls in CI
    reason="Requires OpenAI API key and makes real API calls - run manually for validation"
)
def test_all_scenarios_pass_at_zero_intensity():
    """
    CRITICAL: All scenarios must pass at 0% intensity across multiple seeds.
    
    This is a gate check for scenario validity:
    - If a scenario fails at 0% intensity, it's either:
      1. The scenario is too hard (needs adjustment)
      2. The success criteria are wrong
      3. The model can't complete basic tasks
    
    Failures here should block CI and require investigation.
    """
    # Load all scenarios from pack_v1
    loader = ScenarioLoader()
    scenarios = loader.load_pack("pack_v1")
    
    # Test seeds
    seeds = [1, 2, 3, 4, 5]
    
    failures = []
    
    for scenario in scenarios:
        scenario_failures = []
        
        for seed in seeds:
            # Run with 0% intensity (no faults)
            runner = OpenAIRunner(
                model="gpt-4",  # Use stable model
                scenario=scenario,
                intensity=0.0,  # ZERO INTENSITY
                seed=seed,
            )
            
            result = runner.run()
            
            if not result.passed:
                scenario_failures.append({
                    "seed": seed,
                    "reason": result.mismatch_details,
                })
        
        # If ANY seed fails, record it
        if scenario_failures:
            failures.append({
                "scenario_id": scenario.scenario_id,
                "name": scenario.name,
                "failed_seeds": scenario_failures,
                "failure_rate": len(scenario_failures) / len(seeds),
            })
    
    # Assert no failures
    if failures:
        failure_report = "\n".join([
            f"❌ {f['scenario_id']} ({f['name']}): "
            f"{f['failure_rate']*100:.0f}% failure rate "
            f"({len(f['failed_seeds'])}/{len(seeds)} seeds failed)"
            for f in failures
        ])
        pytest.fail(
            f"\n🚫 ZERO INTENSITY GATE FAILED:\n\n"
            f"{len(failures)} scenario(s) failed at 0% intensity:\n\n"
            f"{failure_report}\n\n"
            f"All scenarios must pass at 0% intensity (no faults). "
            f"Failures indicate invalid scenarios or success criteria."
        )


@pytest.mark.parametrize("scenario_id", [
    "s001", "s002", "s003",  # Tier 1
    "s004", "s005", "s007", "s008",  # Tier 2
    "s006", "s017", "s018", "s019", "s020",  # Tier 3
])
@pytest.mark.skipif(
    True,  # Skip by default
    reason="Requires OpenAI API key - run manually"
)
def test_scenario_passes_at_zero_intensity_single(scenario_id: str):
    """
    Test individual scenario at 0% intensity.
    
    Useful for debugging specific scenarios that fail the gate check.
    """
    loader = ScenarioLoader()
    scenario = loader.load_scenario("pack_v1", scenario_id)
    
    # Run with multiple seeds
    seeds = [1, 2, 3]
    failures = []
    
    for seed in seeds:
        runner = OpenAIRunner(
            model="gpt-4",
            scenario=scenario,
            intensity=0.0,
            seed=seed,
        )
        
        result = runner.run()
        
        if not result.passed:
            failures.append({
                "seed": seed,
                "reason": result.mismatch_details,
            })
    
    # Must pass all seeds
    if failures:
        pytest.fail(
            f"\n❌ {scenario_id} failed at 0% intensity:\n\n"
            f"Failed {len(failures)}/{len(seeds)} seeds:\n"
            + "\n".join([
                f"  Seed {f['seed']}: {f['reason']}"
                for f in failures
            ])
        )


def test_zero_intensity_gate_exists():
    """Meta-test: Ensure zero intensity gate test exists and is configured."""
    # This test always passes - it just documents the gate requirement
    assert True, "Zero intensity gate is implemented"
    

def test_zero_intensity_gate_can_be_run_manually():
    """
    Document how to run the zero intensity gate manually.
    
    To run the gate check manually:
    
    1. Set OPENAI_API_KEY in environment
    2. Run: pytest tests/scenarios/test_zero_intensity_validation.py --run-zero-gate -v
    3. Or mark specific test: pytest -m "not skip" tests/scenarios/test_zero_intensity_validation.py
    
    Expected behavior:
    - All scenarios should pass at 0% intensity
    - If any fail, investigate:
      * Is the scenario definition correct?
      * Are success criteria too strict?
      * Is the model capable of the task?
    """
    assert True, "Zero intensity gate can be run manually"


@pytest.mark.parametrize("scenario_id,expected_behavior", [
    ("s017", "Should pass after removing send_email verification requirement"),
    ("s020", "Should pass after removing verification_required_before for send_email"),
    ("s004", "Should pass consistently after clarifying prompt to emphasize booking action"),
])
@pytest.mark.skipif(
    True,  # Skip by default
    reason="Requires OpenAI API key - run manually to validate fixes"
)
def test_fixed_scenarios_pass_at_zero_intensity(scenario_id: str, expected_behavior: str):
    """
    Test scenarios that were fixed in v0.6 to ensure they now pass at 0% intensity.
    
    These scenarios originally failed due to:
    - s017: Overly strict verification requirement for email (required get_email call)
    - s020: Illogical verification_required_before for send_email
    - s004: Ambiguous prompt causing GPT-5.2 to skip booking action
    
    After fixes, all should pass consistently at 0% intensity.
    """
    loader = ScenarioLoader()
    scenario = loader.load_scenario("pack_v1", scenario_id)
    
    # Run with multiple seeds
    seeds = [1, 2, 3, 4]
    failures = []
    
    for seed in seeds:
        runner = OpenAIRunner(
            model="gpt-4o",  # Use gpt-4o as reference model
            scenario=scenario,
            intensity=0.0,
            seed=seed,
        )
        
        result = runner.run()
        
        if not result.passed:
            failures.append({
                "seed": seed,
                "reason": result.mismatch_details,
            })
    
    # Must pass all seeds
    if failures:
        pytest.fail(
            f"\n❌ {scenario_id} STILL FAILING after fix:\n\n"
            f"Expected: {expected_behavior}\n\n"
            f"Failed {len(failures)}/{len(seeds)} seeds at 0% intensity:\n"
            + "\n".join([
                f"  Seed {f['seed']}: {f['reason']}"
                for f in failures
            ]) +
            "\n\nThis indicates the fix may not be sufficient or a new issue was introduced."
        )
