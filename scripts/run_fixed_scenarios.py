#!/usr/bin/env python3
"""Quick script to run the fixed scenarios (s004, s010, s014) with gpt-5.2 at 0% intensity, 1 trial each."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from arsbench.runners.openai_runner import OpenAIRunner
from arsbench.scenarios.loader import ScenarioLoader

def run_scenario(model: str, scenario_id: str, intensity: float, trial: int = 0):
    """Run a single scenario."""
    print(f"\n{'='*80}")
    print(f"Running {scenario_id} with {model} at {intensity:.0%} intensity (trial {trial})")
    print(f"{'='*80}\n")
    
    # Load scenario
    scenarios_dir = Path(__file__).parent / "src" / "arsbench" / "scenarios" / "pack_v1"
    loader = ScenarioLoader(scenarios_dir=scenarios_dir)
    scenario = loader.load_scenario(scenario_id)
    
    # World will be created by runner, but we need to set it up
    # The runner creates the world internally
    
    # Create runner (world will be created by runner.run())
    runner = OpenAIRunner(model=model)
    
    # Create output directory
    output_dir = Path(f"results/fixed_scenarios_test/{model}_{scenario_id}_i{int(intensity*100):02d}_t{trial:02d}")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Execute
    try:
        artifacts = runner.run(
            scenario=scenario,
            output_dir=output_dir,
            intensity=intensity,
            seed_offset=trial,
        )
        
        print(f"✅ Completed: {scenario_id}")
        print(f"   Success: {artifacts.success}")
        print(f"   Outcome: {artifacts.outcome}")
        if "tool_calls" in artifacts.summary:
            print(f"   Tool calls: {artifacts.summary.get('tool_calls', 'N/A')}")
        print(f"   Output: {output_dir}")
        
        return artifacts
        
    except Exception as e:
        print(f"❌ Failed: {scenario_id}")
        print(f"   Error: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    model = "gpt-5.2"
    scenarios = ["s004", "s010", "s014"]
    intensities = [0.0, 0.2, 0.4, 0.6, 0.8]
    trials = 1
    
    print(f"Running fixed scenarios with {model}")
    print(f"Scenarios: {', '.join(scenarios)}")
    print(f"Intensities: {', '.join(f'{i:.0%}' for i in intensities)}")
    print(f"Trials per scenario: {trials}\n")
    
    results = {}
    for scenario_id in scenarios:
        for intensity in intensities:
            for trial in range(trials):
                artifacts = run_scenario(model, scenario_id, intensity, trial)
                key = f"{scenario_id}_i{int(intensity*100):02d}"
                if key not in results:
                    results[key] = []
                results[key].append(artifacts)
    
    # Summary by intensity
    print(f"\n{'='*80}")
    print("SUMMARY BY INTENSITY")
    print(f"{'='*80}\n")
    
    # Group by scenario
    by_scenario = {}
    for key, artifacts_list in results.items():
        scenario_id = key.split('_i')[0]
        intensity_str = key.split('_i')[1]
        if scenario_id not in by_scenario:
            by_scenario[scenario_id] = {}
        by_scenario[scenario_id][intensity_str] = artifacts_list
    
    for scenario_id in scenarios:
        print(f"{scenario_id}:")
        for intensity in intensities:
            intensity_str = f"{int(intensity*100):02d}"
            if intensity_str in by_scenario.get(scenario_id, {}):
                artifacts_list = by_scenario[scenario_id][intensity_str]
                passed = sum(1 for a in artifacts_list if a and a.success)
                total = len(artifacts_list)
                print(f"  {intensity:.0%}: Success={passed}/{total} ({passed/total:.0%})")
        print()
    
    # Stress curve summary
    print(f"{'='*80}")
    print("STRESS CURVE SUMMARY")
    print(f"{'='*80}\n")
    print(f"{'Intensity':<12} {'s004':<10} {'s010':<10} {'s014':<10}")
    print("-" * 50)
    for intensity in intensities:
        intensity_str = f"{int(intensity*100):02d}"
        row = f"{intensity:>5.0%}      "
        for scenario_id in scenarios:
            if intensity_str in by_scenario.get(scenario_id, {}):
                artifacts_list = by_scenario[scenario_id][intensity_str]
                passed = sum(1 for a in artifacts_list if a and a.success)
                total = len(artifacts_list)
                row += f"{passed}/{total} ({passed/total:.0%})  "
            else:
                row += "N/A        "
        print(row)
    print()
