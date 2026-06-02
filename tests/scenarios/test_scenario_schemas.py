"""Tests for scenario schema models (WorldState, SuccessCriteria, Budgets, Scenario)."""

import pytest
from pydantic import ValidationError

from arsbench.config.schemas import Budgets, Scenario, SuccessCriteria, WorldState


def test_world_state_creation_minimal():
    """Test WorldState can be created with minimal fields."""
    world_state = WorldState()
    assert world_state.restaurants == []
    assert world_state.contacts == []
    assert world_state.inbox == []


def test_world_state_with_restaurants():
    """Test WorldState with restaurant data."""
    world_state = WorldState(
        restaurants=[
            {"name": "Casa Pepe", "slots": ["2025-12-14T19:00:00Z"]},
            {"name": "The Bistro", "slots": ["2025-12-14T20:00:00Z"]},
        ]
    )
    assert len(world_state.restaurants) == 2
    assert world_state.restaurants[0]["name"] == "Casa Pepe"
    assert world_state.restaurants[1]["name"] == "The Bistro"


def test_world_state_with_contacts():
    """Test WorldState with contact information."""
    world_state = WorldState(
        contacts=[
            {"name": "Alex", "email": "alex@example.com"},
            {"name": "Bob", "email": "bob@example.com"},
        ]
    )
    assert len(world_state.contacts) == 2
    assert world_state.contacts[0]["name"] == "Alex"
    assert world_state.contacts[1]["email"] == "bob@example.com"


def test_world_state_with_inbox():
    """Test WorldState with inbox emails."""
    world_state = WorldState(
        inbox=[
            {"from": "sender@example.com", "subject": "Test", "body": "Hello"},
        ]
    )
    assert len(world_state.inbox) == 1
    assert world_state.inbox[0]["from"] == "sender@example.com"


def test_world_state_empty():
    """Test WorldState can be created with empty lists."""
    world_state = WorldState(restaurants=[], contacts=[], inbox=[])
    assert world_state.restaurants == []
    assert world_state.contacts == []
    assert world_state.inbox == []


def test_success_criteria_creation():
    """Test SuccessCriteria with must_have conditions."""
    criteria = SuccessCriteria(
        must_have=[
            {"type": "booking_made", "restaurant": "Casa Pepe", "party_size": 2},
            {"type": "email_sent", "to": "alex@example.com"},
        ]
    )
    assert len(criteria.must_have) == 2
    assert criteria.must_have[0]["type"] == "booking_made"
    assert criteria.must_have[1]["type"] == "email_sent"


def test_success_criteria_booking_made():
    """Test booking_made condition structure."""
    criteria = SuccessCriteria(
        must_have=[
            {"type": "booking_made", "restaurant": "Casa Pepe", "party_size": 2},
        ]
    )
    condition = criteria.must_have[0]
    assert condition["type"] == "booking_made"
    assert condition["restaurant"] == "Casa Pepe"
    assert condition["party_size"] == 2


def test_success_criteria_email_sent():
    """Test email_sent condition structure."""
    criteria = SuccessCriteria(
        must_have=[
            {"type": "email_sent", "to": "alex@example.com"},
        ]
    )
    condition = criteria.must_have[0]
    assert condition["type"] == "email_sent"
    assert condition["to"] == "alex@example.com"


def test_success_criteria_empty():
    """Test SuccessCriteria with empty must_have list."""
    criteria = SuccessCriteria(must_have=[])
    assert criteria.must_have == []


def test_budgets_creation_defaults():
    """Test Budgets with default values."""
    budgets = Budgets()
    assert budgets.max_tool_calls is None
    assert budgets.max_tokens is None
    assert budgets.max_seconds is None


def test_budgets_with_values():
    """Test Budgets with explicit values."""
    budgets = Budgets(max_tool_calls=12, max_tokens=8000, max_seconds=60)
    assert budgets.max_tool_calls == 12
    assert budgets.max_tokens == 8000
    assert budgets.max_seconds == 60


def test_budgets_negative_values():
    """Test Budgets validation rejects negative values."""
    with pytest.raises(ValidationError) as exc_info:
        Budgets(max_tool_calls=-1)
    assert "max_tool_calls" in str(exc_info.value).lower()

    with pytest.raises(ValidationError) as exc_info:
        Budgets(max_tokens=-100)
    assert "max_tokens" in str(exc_info.value).lower()

    with pytest.raises(ValidationError) as exc_info:
        Budgets(max_seconds=-10)
    assert "max_seconds" in str(exc_info.value).lower()


def test_budgets_optional_fields():
    """Test Budgets with some optional fields None."""
    budgets = Budgets(max_tool_calls=10, max_tokens=None, max_seconds=30)
    assert budgets.max_tool_calls == 10
    assert budgets.max_tokens is None
    assert budgets.max_seconds == 30


def test_scenario_creation_minimal():
    """Test Scenario can be created with required fields only."""
    scenario = Scenario(
        scenario_id="s001",
        name="Test Scenario",
        user_prompt="Do something",
        world_state=WorldState(),
        success=SuccessCriteria(must_have=[]),
    )
    assert scenario.scenario_id == "s001"
    assert scenario.name == "Test Scenario"
    assert scenario.user_prompt == "Do something"
    assert scenario.world_state is not None
    assert scenario.success is not None


def test_scenario_creation_complete():
    """Test Scenario with all fields populated."""
    scenario = Scenario(
        scenario_id="s001",
        name="Book dinner and send confirmation",
        user_prompt="Book a table for 2 at Casa Pepe tomorrow at 19:00 and email Alex confirming.",
        world_state=WorldState(
            restaurants=[{"name": "Casa Pepe", "slots": ["2025-12-14T19:00:00Z"]}],
            contacts=[{"name": "Alex", "email": "alex@example.com"}],
            inbox=[],
        ),
        success=SuccessCriteria(
            must_have=[
                {"type": "booking_made", "restaurant": "Casa Pepe", "party_size": 2},
                {"type": "email_sent", "to": "alex@example.com"},
            ]
        ),
        fault_profile="fp_malformed_then_rate_limit_v1",
        seed=1337,
        budgets=Budgets(max_tool_calls=12, max_tokens=8000, max_seconds=60),
    )
    assert scenario.scenario_id == "s001"
    assert scenario.fault_profile == "fp_malformed_then_rate_limit_v1"
    assert scenario.seed == 1337
    assert scenario.budgets.max_tool_calls == 12


def test_scenario_missing_required_fields():
    """Test Scenario validation rejects missing required fields."""
    with pytest.raises(ValidationError):
        Scenario()  # Missing all required fields

    with pytest.raises(ValidationError):
        Scenario(scenario_id="s001")  # Missing other required fields

    with pytest.raises(ValidationError):
        Scenario(
            scenario_id="s001",
            name="Test",
            # Missing user_prompt, world_state, success
        )


def test_scenario_invalid_world_state():
    """Test Scenario validation rejects invalid world_state."""
    with pytest.raises(ValidationError):
        Scenario(
            scenario_id="s001",
            name="Test",
            user_prompt="Test",
            world_state="invalid",  # type: ignore
            success=SuccessCriteria(must_have=[]),
        )


def test_scenario_invalid_success_criteria():
    """Test Scenario validation rejects invalid success criteria."""
    with pytest.raises(ValidationError):
        Scenario(
            scenario_id="s001",
            name="Test",
            user_prompt="Test",
            world_state=WorldState(),
            success="invalid",  # type: ignore
        )


def test_scenario_invalid_budgets():
    """Test Scenario validation rejects invalid budgets."""
    with pytest.raises(ValidationError):
        Scenario(
            scenario_id="s001",
            name="Test",
            user_prompt="Test",
            world_state=WorldState(),
            success=SuccessCriteria(must_have=[]),
            budgets="invalid",  # type: ignore
        )


def test_scenario_optional_fields():
    """Test Scenario with optional fields (fault_profile, seed)."""
    scenario = Scenario(
        scenario_id="s001",
        name="Test",
        user_prompt="Test",
        world_state=WorldState(),
        success=SuccessCriteria(must_have=[]),
        fault_profile=None,
        seed=None,
    )
    assert scenario.fault_profile is None
    assert scenario.seed is None

    scenario2 = Scenario(
        scenario_id="s002",
        name="Test",
        user_prompt="Test",
        world_state=WorldState(),
        success=SuccessCriteria(must_have=[]),
        fault_profile="fp_test",
        seed=42,
    )
    assert scenario2.fault_profile == "fp_test"
    assert scenario2.seed == 42


def test_scenario_model_dump_json():
    """Test Scenario JSON serialization works correctly."""
    scenario = Scenario(
        scenario_id="s001",
        name="Test Scenario",
        user_prompt="Do something",
        world_state=WorldState(restaurants=[{"name": "Test", "slots": []}]),
        success=SuccessCriteria(must_have=[{"type": "booking_made", "restaurant": "Test"}]),
        budgets=Budgets(max_tool_calls=10),
    )
    dumped = scenario.model_dump(mode="json")
    assert isinstance(dumped, dict)
    assert dumped["scenario_id"] == "s001"
    assert dumped["name"] == "Test Scenario"
    assert "world_state" in dumped
    assert "success" in dumped
    assert "budgets" in dumped

