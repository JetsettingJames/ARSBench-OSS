"""Example usage of BenchmarkRunner with multiple providers.

This example shows how to use the BenchmarkRunner to test both OpenAI and Anthropic models.
"""

from pathlib import Path
from arsbench.runners import BenchmarkRunner
from arsbench.scenarios.loader import ScenarioLoader

# Example 1: Using BenchmarkRunner with OpenAI
print("Example 1: OpenAI Model")
print("-" * 50)
runner_openai = BenchmarkRunner(model="gpt-5.2")
print(f"✓ Created runner for model: {runner_openai.model}")
print(f"✓ Provider: {type(runner_openai.provider).__name__}")
print()

# Example 2: Using BenchmarkRunner with Anthropic
print("Example 2: Anthropic Model")
print("-" * 50)
try:
    runner_claude = BenchmarkRunner(model="claude-3.5-sonnet")
    print(f"✓ Created runner for model: {runner_claude.model}")
    print(f"✓ Provider: {type(runner_claude.provider).__name__}")
except ValueError as e:
    print(f"⚠ Skipped: {e}")
print()

# Example 3: Running a scenario (requires API keys)
print("Example 3: Running a Scenario")
print("-" * 50)
print("To run a scenario:")
print()
print("  # Load scenario")
print("  loader = ScenarioLoader()")
print("  scenario = loader.load_scenario('s001')")
print()
print("  # Run with OpenAI")
print("  runner = BenchmarkRunner(model='gpt-5.2')")
print("  artifacts = runner.run(scenario, output_dir=Path('./output'))")
print()
print("  # Run with Anthropic")
print("  runner = BenchmarkRunner(model='claude-3.5-sonnet')")
print("  artifacts = runner.run(scenario, output_dir=Path('./output'))")
print()

# Example 4: Provider auto-detection
print("Example 4: Auto-Detection")
print("-" * 50)
from arsbench.runners.provider_registry import get_provider

models = ["gpt-5.2", "claude-3-opus", "gpt-4o", "claude-3.5-sonnet"]
for model in models:
    try:
        provider = get_provider(model)
        print(f"✓ {model:25} → {type(provider).__name__}")
    except Exception as e:
        print(f"✗ {model:25} → Error: {e}")
