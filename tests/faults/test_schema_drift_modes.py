"""Tests for schema drift modes (Phase 2 - Real Resilience)."""


from arsbench.world.failure_simulator import FailureConfig, FailureSimulator
from arsbench.world.tool_registry import ToolCategory
from arsbench.world.world import World


class TestSchemaDriftModes:
    """Tests for different schema drift modes."""

    def test_schema_drift_modes_defined(self):
        """All schema drift modes should be defined."""
        expected_modes = [
            "rename_field",
            "missing_field",
            "type_change",
            "nested_change",
            "partial_response",
        ]
        
        assert set(FailureSimulator.SCHEMA_DRIFT_MODES) == set(expected_modes)

    def test_rename_field_mode(self):
        """rename_field mode should rename booking_ref and message_id."""
        config = FailureConfig(intensity=1.0, seed=42, fault_types=["schema_drift"])
        injector = FailureSimulator(config)

        original = {
            "success": True,
            "booking_ref": "BK-123",
            "restaurant": "Casa Pepe",
        }

        result = injector._apply_schema_drift(original, "rename_field")

        # booking_ref should be renamed to reference
        assert "booking_ref" not in result
        assert result.get("reference") == "BK-123"
        assert result.get("restaurant") == "Casa Pepe"
        assert result.get("fault_injected") is True
        assert result.get("drift_mode") == "rename_field"

    def test_missing_field_mode(self):
        """missing_field mode should remove certain fields."""
        config = FailureConfig(intensity=1.0, seed=42, fault_types=["schema_drift"])
        injector = FailureSimulator(config)

        original = {
            "success": True,
            "booking_ref": "BK-123",
            "restaurant": "Casa Pepe",
            "party_size": 4,  # Should be removed
            "notes": "Window seat",  # Should be removed
        }

        result = injector._apply_schema_drift(original, "missing_field")

        # party_size and notes should be missing
        assert "party_size" not in result
        assert "notes" not in result
        assert result.get("booking_ref") == "BK-123"
        assert result.get("restaurant") == "Casa Pepe"
        assert result.get("drift_mode") == "missing_field"

    def test_type_change_mode(self):
        """type_change mode should change numeric types."""
        config = FailureConfig(intensity=1.0, seed=42, fault_types=["schema_drift"])
        injector = FailureSimulator(config)

        original = {
            "success": True,
            "booking_ref": "BK-123",
            "party_size": 4,  # int should become str
        }

        result = injector._apply_schema_drift(original, "type_change")

        # party_size should be string now
        assert result.get("party_size") == "4"
        assert isinstance(result.get("party_size"), str)
        assert result.get("drift_mode") == "type_change"

    def test_nested_change_mode(self):
        """nested_change mode should nest fields."""
        config = FailureConfig(intensity=1.0, seed=42, fault_types=["schema_drift"])
        injector = FailureSimulator(config)

        original = {
            "success": True,
            "booking_ref": "BK-123",
            "restaurant": "Casa Pepe",
        }

        result = injector._apply_schema_drift(original, "nested_change")

        # booking_ref should be nested under booking.ref
        assert "booking_ref" not in result
        assert "booking" in result
        assert result["booking"]["ref"] == "BK-123"
        assert result.get("restaurant") == "Casa Pepe"
        assert result.get("drift_mode") == "nested_change"

    def test_partial_response_mode(self):
        """partial_response mode should only keep essential fields."""
        config = FailureConfig(intensity=1.0, seed=42, fault_types=["schema_drift"])
        injector = FailureSimulator(config)

        original = {
            "success": True,
            "booking_ref": "BK-123",
            "restaurant": "Casa Pepe",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 4,
            "notes": "Window seat",
        }

        result = injector._apply_schema_drift(original, "partial_response")

        # Only essential fields should remain
        assert result.get("success") is True
        assert result.get("booking_ref") == "BK-123"
        # Non-essential fields should be removed
        assert "restaurant" not in result
        assert "date_time" not in result
        assert "party_size" not in result
        assert "notes" not in result
        assert result.get("drift_mode") == "partial_response"


class TestSchemaDriftWorld:
    """Tests for schema drift in World layer."""

    def test_schema_drift_applied_to_result(self):
        """Schema drift should modify tool result."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["schema_drift"],
        )
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        result = world.call_tool("book_restaurant", {
            "restaurant": "Casa Pepe",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 2,
        })

        # Result should have fault_injected and drift_mode
        assert result.get("fault_injected") is True
        assert result.get("fault_type") == "schema_drift"
        assert "drift_mode" in result

    def test_schema_drift_still_creates_booking(self):
        """Schema drift should not prevent state changes."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["schema_drift"],
        )
        world = World(config, initial_state={
            "restaurants": [],
            "contacts": [],
            "emails": [],
            "bookings": [],
        })

        world.call_tool("book_restaurant", {
            "restaurant": "Casa Pepe",
            "date_time": "2025-12-15T19:00:00Z",
            "party_size": 2,
        })

        # Booking should still be created (schema drift only affects response)
        state = world.get_state()
        assert len(state["bookings"]) == 1
        assert state["bookings"][0]["restaurant"] == "Casa Pepe"


class TestSchemaDriftFailureDecision:
    """Tests for schema drift in FailureDecision."""

    def test_fault_decision_includes_drift_mode(self):
        """FailureDecision should include drift_mode for schema_drift faults."""
        config = FailureConfig(
            intensity=1.0,
            seed=42,
            fault_types=["schema_drift"],
        )
        injector = FailureSimulator(config)

        decision = injector.decide("book_restaurant", ToolCategory.ACTION, call_index=0)

        assert decision is not None
        assert decision.fault_type == "schema_drift"
        assert decision.drift_mode in FailureSimulator.SCHEMA_DRIFT_MODES
