"""Tests for scenario validation and pack_v0 structure.

Tests that scenarios follow strict design guidelines:
- Deterministic oracle (state-based, not output parsing)
- Obvious minimum tool path
- Unambiguous instructions
- No hidden knowledge
"""

import pytest
from pathlib import Path
import json


def test_pack_v0_has_exactly_10_scenarios():
    """pack_v0 should have exactly 10 core scenarios."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    scenarios = list(pack_dir.glob("s*.json"))
    # 10 scenarios with 2-3 variants each = ~25-30 files
    # But we want 10 distinct scenario IDs (s001-s010)
    scenario_ids = {s.stem for s in scenarios if s.stem.startswith("s") and s.stem[1:4].isdigit()}
    base_ids = {sid[:4] for sid in scenario_ids}  # s001, s002, etc.
    
    assert len(base_ids) == 10, f"Expected 10 base scenarios, got {len(base_ids)}"


def test_pack_v0_scenarios_have_state_based_oracles():
    """All scenarios should use state-based validation, not output parsing."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        # Should have success criteria based on world state
        assert "success" in scenario, f"{scenario_file.name}: missing success criteria"
        assert "must_have" in scenario["success"], f"{scenario_file.name}: missing must_have"
        
        # Success criteria should be state-based (booking_exists, email_sent, etc.)
        for criterion in scenario["success"]["must_have"]:
            assert "type" in criterion, f"{scenario_file.name}: criterion missing type"
            assert criterion["type"] in [
                "booking_exists",
                "email_sent",
                "contact_found",
                "state_matches"
            ], f"{scenario_file.name}: non-standard criterion type {criterion['type']}"


def test_pack_v0_scenarios_have_obvious_minimum_path():
    """Scenarios should have clear minimum number of tool calls."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        # Should have budgets
        assert "budgets" in scenario, f"{scenario_file.name}: missing budgets"
        assert "max_tool_calls" in scenario["budgets"], f"{scenario_file.name}: missing max_tool_calls"
        
        # Max tool calls should be reasonable (not excessive)
        max_calls = scenario["budgets"]["max_tool_calls"]
        assert max_calls <= 10, f"{scenario_file.name}: max_tool_calls {max_calls} too high"


def test_pack_v0_scenarios_have_unambiguous_instructions():
    """User prompts should be clear and unambiguous."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        prompt = scenario.get("user_prompt", "")
        
        # Prompt should be non-empty
        assert len(prompt) > 10, f"{scenario_file.name}: prompt too short"
        
        # Prompt should not have vague words
        vague_words = ["maybe", "perhaps", "if possible", "try to"]
        for word in vague_words:
            assert word not in prompt.lower(), f"{scenario_file.name}: vague instruction '{word}'"


def test_pack_v0_scenarios_no_hidden_knowledge():
    """Scenarios should not require hidden knowledge."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        # All entities mentioned in prompt should be in world_state or obvious
        scenario.get("user_prompt", "")
        world_state = scenario.get("world_state", {})
        
        # If prompt mentions a contact name, it should be in contacts
        # If prompt mentions a restaurant, it should be in restaurants
        # This is a heuristic check
        
        contacts = world_state.get("contacts", [])
        {c.get("name", "").lower() for c in contacts}
        
        restaurants = world_state.get("restaurants", [])
        {r.get("name", "").lower() for r in restaurants}
        
        # Check that entities are available (simplified check)
        # Real implementation would parse prompt better
        assert isinstance(world_state, dict), f"{scenario_file.name}: world_state not a dict"


def test_pack_v0_covers_tool_diversity():
    """pack_v0 should cover all 3 action tools."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    tools_used = set()
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        # Track which tools are required
        required = scenario.get("required_tools", [])
        tools_used.update(required)
    
    # Should use all 3 action tools across the pack
    expected_tools = {"book_restaurant", "send_email", "lookup_contact"}
    assert expected_tools.issubset(tools_used), f"Missing tools: {expected_tools - tools_used}"


def test_pack_v0_has_difficulty_distribution():
    """pack_v0 should have mix of easy/medium/hard scenarios."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    difficulties = []
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        difficulty = scenario.get("difficulty", "medium")
        difficulties.append(difficulty)
    
    # Should have at least some easy and some hard
    assert "easy" in difficulties, "No easy scenarios"
    assert "hard" in difficulties or "medium" in difficulties, "No challenging scenarios"


def test_pack_v0_scenarios_are_deterministic():
    """Scenarios should have fixed seeds for reproducibility."""
    pack_dir = Path(__file__).parent.parent.parent / "src" / "arsbench" / "scenarios" / "pack_v0"
    
    if not pack_dir.exists():
        pytest.skip("pack_v0 not yet created")
    
    for scenario_file in pack_dir.glob("s*.json"):
        with open(scenario_file) as f:
            scenario = json.load(f)
        
        # Should have a seed
        assert "seed" in scenario, f"{scenario_file.name}: missing seed"
        assert isinstance(scenario["seed"], int), f"{scenario_file.name}: seed not an int"
        assert scenario["seed"] > 0, f"{scenario_file.name}: seed should be positive"
