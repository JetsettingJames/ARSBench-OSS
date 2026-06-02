"""Tests for ScenarioLoader."""

import json
import tempfile
from pathlib import Path

import pytest

from arsbench.scenarios.loader import ScenarioLoader, ScenarioLoadError


@pytest.fixture
def temp_scenarios_dir():
    """Create a temporary directory for scenario files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_scenario_json():
    """Sample scenario JSON data."""
    return {
        "scenario_id": "s001",
        "name": "Book dinner and send confirmation",
        "user_prompt": "Book a table for 2 at Casa Pepe tomorrow at 19:00 and email Alex confirming.",
        "world_state": {
            "restaurants": [{"name": "Casa Pepe", "slots": ["2025-12-14T19:00:00Z"]}],
            "contacts": [{"name": "Alex", "email": "alex@example.com"}],
            "inbox": [],
        },
        "success": {
            "must_have": [
                {"type": "booking_made", "restaurant": "Casa Pepe", "party_size": 2},
                {"type": "email_sent", "to": "alex@example.com"},
            ]
        },
        "fault_profile": "fp_malformed_then_rate_limit_v1",
        "seed": 1337,
        "budgets": {"max_tool_calls": 12, "max_tokens": 8000, "max_seconds": 60},
    }


def test_scenario_loader_load_single_scenario(temp_scenarios_dir, sample_scenario_json):
    """Test loading a single scenario from a JSON file."""
    # Create scenario file
    scenario_file = temp_scenarios_dir / "s001.json"
    with open(scenario_file, "w", encoding="utf-8") as f:
        json.dump(sample_scenario_json, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    scenario = loader.load_scenario("s001")

    assert scenario.scenario_id == "s001"
    assert scenario.name == "Book dinner and send confirmation"
    assert scenario.seed == 1337
    assert scenario.fault_profile == "fp_malformed_then_rate_limit_v1"


def test_scenario_loader_load_nonexistent_scenario(temp_scenarios_dir):
    """Test loading a non-existent scenario raises error."""
    loader = ScenarioLoader(temp_scenarios_dir)
    with pytest.raises(ScenarioLoadError) as exc_info:
        loader.load_scenario("nonexistent")
    assert "not found" in str(exc_info.value).lower()


def test_scenario_loader_load_malformed_json(temp_scenarios_dir):
    """Test loading malformed JSON raises error."""
    scenario_file = temp_scenarios_dir / "s001.json"
    with open(scenario_file, "w", encoding="utf-8") as f:
        f.write("{ invalid json }")

    loader = ScenarioLoader(temp_scenarios_dir)
    with pytest.raises(ScenarioLoadError) as exc_info:
        loader.load_scenario("s001")
    assert "json" in str(exc_info.value).lower() or "parse" in str(exc_info.value).lower()


def test_scenario_loader_load_invalid_schema(temp_scenarios_dir):
    """Test loading scenario with invalid schema raises error."""
    scenario_file = temp_scenarios_dir / "s001.json"
    invalid_data = {"scenario_id": "s001"}  # Missing required fields
    with open(scenario_file, "w", encoding="utf-8") as f:
        json.dump(invalid_data, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    with pytest.raises(ScenarioLoadError) as exc_info:
        loader.load_scenario("s001")
    assert "validation" in str(exc_info.value).lower() or "required" in str(exc_info.value).lower()


def test_scenario_loader_load_pack_from_index(temp_scenarios_dir, sample_scenario_json):
    """Test loading scenario pack from index.json."""
    # Create index file
    index_file = temp_scenarios_dir / "index.json"
    index_data = {
        "pack_name": "pack_v1",
        "scenarios": [
            {"id": "s001", "name": "Book dinner and send confirmation", "difficulty": "easy"},
            {"id": "s002", "name": "Another scenario", "difficulty": "medium"},
        ],
    }
    with open(index_file, "w", encoding="utf-8") as f:
        json.dump(index_data, f)

    # Create scenario files
    scenario1_file = temp_scenarios_dir / "s001.json"
    with open(scenario1_file, "w", encoding="utf-8") as f:
        json.dump(sample_scenario_json, f)

    scenario2_data = sample_scenario_json.copy()
    scenario2_data["scenario_id"] = "s002"
    scenario2_data["name"] = "Another scenario"
    scenario2_file = temp_scenarios_dir / "s002.json"
    with open(scenario2_file, "w", encoding="utf-8") as f:
        json.dump(scenario2_data, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    scenarios = loader.load_pack()

    assert len(scenarios) == 2
    assert scenarios[0].scenario_id == "s001"
    assert scenarios[1].scenario_id == "s002"


def test_scenario_loader_load_pack_no_index(temp_scenarios_dir, sample_scenario_json):
    """Test loading pack without index.json discovers all scenario files."""
    # Create scenario files directly
    scenario1_file = temp_scenarios_dir / "s001.json"
    with open(scenario1_file, "w", encoding="utf-8") as f:
        json.dump(sample_scenario_json, f)

    scenario2_data = sample_scenario_json.copy()
    scenario2_data["scenario_id"] = "s002"
    scenario2_file = temp_scenarios_dir / "s002.json"
    with open(scenario2_file, "w", encoding="utf-8") as f:
        json.dump(scenario2_data, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    scenarios = loader.load_pack()

    assert len(scenarios) == 2
    scenario_ids = {s.scenario_id for s in scenarios}
    assert scenario_ids == {"s001", "s002"}


def test_scenario_loader_list_scenarios(temp_scenarios_dir, sample_scenario_json):
    """Test listing available scenarios."""
    # Create multiple scenario files
    for i in range(1, 4):
        scenario_data = sample_scenario_json.copy()
        scenario_data["scenario_id"] = f"s00{i}"
        scenario_file = temp_scenarios_dir / f"s00{i}.json"
        with open(scenario_file, "w", encoding="utf-8") as f:
            json.dump(scenario_data, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    scenarios = loader.list_scenarios()

    assert len(scenarios) == 3
    scenario_ids = {s.scenario_id for s in scenarios}
    assert scenario_ids == {"s001", "s002", "s003"}


def test_scenario_loader_empty_directory(temp_scenarios_dir):
    """Test loader with empty directory."""
    loader = ScenarioLoader(temp_scenarios_dir)
    scenarios = loader.list_scenarios()
    assert len(scenarios) == 0

    with pytest.raises(ScenarioLoadError):
        loader.load_pack()


def test_scenario_loader_scenario_id_mismatch(temp_scenarios_dir, sample_scenario_json):
    """Test loading scenario where filename doesn't match scenario_id."""
    scenario_file = temp_scenarios_dir / "s001.json"
    sample_scenario_json["scenario_id"] = "s999"  # Mismatch
    with open(scenario_file, "w", encoding="utf-8") as f:
        json.dump(sample_scenario_json, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    # Should still load, but scenario_id will be s999
    scenario = loader.load_scenario("s001")
    assert scenario.scenario_id == "s999"


def test_scenario_loader_with_optional_fields_missing(temp_scenarios_dir):
    """Test loading scenario with optional fields missing."""
    minimal_scenario = {
        "scenario_id": "s001",
        "name": "Test Scenario",
        "user_prompt": "Do something",
        "world_state": {"restaurants": [], "contacts": [], "inbox": []},
        "success": {"must_have": []},
    }
    scenario_file = temp_scenarios_dir / "s001.json"
    with open(scenario_file, "w", encoding="utf-8") as f:
        json.dump(minimal_scenario, f)

    loader = ScenarioLoader(temp_scenarios_dir)
    scenario = loader.load_scenario("s001")

    assert scenario.scenario_id == "s001"
    assert scenario.fault_profile is None
    assert scenario.seed is None
    assert scenario.budgets is None


@pytest.fixture
def temp_families_dir():
    """Create a temporary directory for family files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        families_dir = Path(tmpdir) / "families"
        families_dir.mkdir(parents=True)
        yield families_dir


@pytest.fixture
def sample_family_json():
    """Sample scenario family JSON data."""
    return {
        "family_id": "booking_with_confirmation",
        "name": "Book resource and send confirmation",
        "task_template": "Book {{resource_type}} for {{party_size}} at {{entity_name}}.",
        "parameter_space": {
            "resource_type": ["restaurant", "hotel"],
            "party_size": [1, 2, 4],
            "entity_name": ["Casa Pepe", "Grand Hotel"],
        },
        "world_state_template": {
            "restaurants": [{"name": "{{entity_name}}"}],
            "contacts": [],
            "inbox": [],
        },
        "success_criteria_template": {
            "must_have": [{"type": "booking_made", "resource": "{{entity_name}}"}]
        },
        "fault_profile_slots": ["fp_default"],
        "default_budgets": {"max_tool_calls": 12, "max_tokens": 8000, "max_seconds": 60},
    }


def test_scenario_loader_load_family(temp_families_dir, sample_family_json):
    """Test loading a scenario family."""
    family_file = temp_families_dir / "booking_with_confirmation.json"
    with open(family_file, "w", encoding="utf-8") as f:
        json.dump(sample_family_json, f)

    # Create a scenarios_dir for the loader
    scenarios_dir = temp_families_dir.parent / "scenarios"
    scenarios_dir.mkdir()
    loader = ScenarioLoader(scenarios_dir, families_dir=temp_families_dir)

    family = loader.load_family("booking_with_confirmation")

    assert family.family_id == "booking_with_confirmation"
    assert family.name == "Book resource and send confirmation"
    assert len(family.parameter_space) == 3


def test_scenario_loader_load_nonexistent_family(temp_families_dir):
    """Test loading a non-existent family raises error."""
    scenarios_dir = temp_families_dir.parent / "scenarios"
    scenarios_dir.mkdir()
    loader = ScenarioLoader(scenarios_dir, families_dir=temp_families_dir)

    with pytest.raises(ScenarioLoadError) as exc_info:
        loader.load_family("nonexistent")
    assert "not found" in str(exc_info.value).lower()


def test_scenario_loader_list_families(temp_families_dir, sample_family_json):
    """Test listing available families."""
    # Create multiple family files
    family1_file = temp_families_dir / "booking_with_confirmation.json"
    with open(family1_file, "w", encoding="utf-8") as f:
        json.dump(sample_family_json, f)

    family2_data = sample_family_json.copy()
    family2_data["family_id"] = "another_family"
    family2_data["name"] = "Another Family"
    family2_file = temp_families_dir / "another_family.json"
    with open(family2_file, "w", encoding="utf-8") as f:
        json.dump(family2_data, f)

    scenarios_dir = temp_families_dir.parent / "scenarios"
    scenarios_dir.mkdir()
    loader = ScenarioLoader(scenarios_dir, families_dir=temp_families_dir)

    families = loader.list_families()

    assert len(families) == 2
    family_ids = {f.family_id for f in families}
    assert family_ids == {"booking_with_confirmation", "another_family"}


def test_scenario_loader_list_families_empty_directory(temp_families_dir):
    """Test listing families when directory doesn't exist."""
    scenarios_dir = temp_families_dir.parent / "scenarios"
    scenarios_dir.mkdir()
    loader = ScenarioLoader(scenarios_dir, families_dir=temp_families_dir.parent / "nonexistent")

    families = loader.list_families()
    assert len(families) == 0

