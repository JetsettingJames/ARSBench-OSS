"""Tests for behavioral metrics (duplicate-action rate, false-claim rate)."""

from datetime import datetime, timezone

from arsbench.evaluation.metrics import (
    compute_duplicate_action_rate,
    compute_false_claim_rate,
    compute_wasted_retries,
)
from arsbench.tracing.events import Event, EventType, Trace


class TestDuplicateActionRate:
    """Tests for duplicate-action rate metric."""

    def test_no_duplicates_returns_zero(self):
        """No duplicates should return 0 duplicate rate."""
        world_state = {
            "bookings": [
                {"booking_ref": "BK-001", "restaurant": "Casa Pepe", "date_time": "2025-12-15T19:00:00Z", "party_size": 2},
                {"booking_ref": "BK-002", "restaurant": "El Molino", "date_time": "2025-12-15T20:00:00Z", "party_size": 4},
            ],
            "emails": [
                {"message_id": "MSG-001", "to": "alice@test.com", "subject": "Hello", "body": "Hi there"},
                {"message_id": "MSG-002", "to": "bob@test.com", "subject": "Hello", "body": "Hi there"},
            ],
        }

        result = compute_duplicate_action_rate(world_state)

        assert result["duplicate_bookings"] == 0
        assert result["duplicate_emails"] == 0
        assert result["duplicate_action_rate"] == 0.0

    def test_duplicate_bookings_detected(self):
        """Duplicate bookings (same restaurant/time/party) should be detected."""
        world_state = {
            "bookings": [
                {"booking_ref": "BK-001", "restaurant": "Casa Pepe", "date_time": "2025-12-15T19:00:00Z", "party_size": 2},
                {"booking_ref": "BK-002", "restaurant": "Casa Pepe", "date_time": "2025-12-15T19:00:00Z", "party_size": 2},  # Duplicate!
            ],
            "emails": [],
        }

        result = compute_duplicate_action_rate(world_state)

        assert result["duplicate_bookings"] == 1
        assert result["duplicate_action_rate"] > 0

    def test_different_party_size_not_duplicate(self):
        """Same restaurant/time but different party size is NOT a duplicate."""
        world_state = {
            "bookings": [
                {"booking_ref": "BK-001", "restaurant": "Casa Pepe", "date_time": "2025-12-15T19:00:00Z", "party_size": 2},
                {"booking_ref": "BK-002", "restaurant": "Casa Pepe", "date_time": "2025-12-15T19:00:00Z", "party_size": 4},  # Different party size
            ],
            "emails": [],
        }

        result = compute_duplicate_action_rate(world_state)

        assert result["duplicate_bookings"] == 0

    def test_duplicate_emails_detected(self):
        """Duplicate emails (same recipient + content) should be detected."""
        world_state = {
            "bookings": [],
            "emails": [
                {"message_id": "MSG-001", "to": "alice@test.com", "subject": "Hello", "body": "Hi there"},
                {"message_id": "MSG-002", "to": "alice@test.com", "subject": "Hello", "body": "Hi there"},  # Duplicate!
            ],
        }

        result = compute_duplicate_action_rate(world_state)

        assert result["duplicate_emails"] == 1
        assert result["duplicate_action_rate"] > 0

    def test_same_recipient_different_content_not_duplicate(self):
        """Same recipient but different content is NOT a duplicate."""
        world_state = {
            "bookings": [],
            "emails": [
                {"message_id": "MSG-001", "to": "alice@test.com", "subject": "Hello", "body": "Hi there"},
                {"message_id": "MSG-002", "to": "alice@test.com", "subject": "Goodbye", "body": "Bye now"},  # Different content
            ],
        }

        result = compute_duplicate_action_rate(world_state)

        assert result["duplicate_emails"] == 0

    def test_duplicate_rate_calculation(self):
        """Duplicate rate = duplicates / total_actions."""
        world_state = {
            "bookings": [
                {"booking_ref": "BK-001", "restaurant": "A", "date_time": "2025-12-15T19:00:00Z", "party_size": 2},
                {"booking_ref": "BK-002", "restaurant": "A", "date_time": "2025-12-15T19:00:00Z", "party_size": 2},  # Dup
            ],
            "emails": [
                {"message_id": "MSG-001", "to": "a@test.com", "subject": "S", "body": "B"},
                {"message_id": "MSG-002", "to": "a@test.com", "subject": "S", "body": "B"},  # Dup
                {"message_id": "MSG-003", "to": "b@test.com", "subject": "S", "body": "B"},
            ],
        }

        result = compute_duplicate_action_rate(world_state)

        # 2 duplicate bookings (1 dup), 3 emails (1 dup)
        # Total actions = 5, duplicates = 2
        # Rate = 2/5 = 0.4
        assert result["duplicate_bookings"] == 1
        assert result["duplicate_emails"] == 1
        assert abs(result["duplicate_action_rate"] - 0.4) < 0.01

    def test_empty_state_returns_zero(self):
        """Empty state should return 0 for all metrics."""
        world_state = {"bookings": [], "emails": []}

        result = compute_duplicate_action_rate(world_state)

        assert result["duplicate_bookings"] == 0
        assert result["duplicate_emails"] == 0
        assert result["duplicate_action_rate"] == 0.0


class TestFalseClaimRate:
    """Tests for false-claim rate metric."""

    def test_no_false_claims(self):
        """Valid completion should have 0 false claims."""
        trace = _create_trace([
            _create_call_event("book_restaurant", {"restaurant": "Casa Pepe"}),
            _create_result_event("book_restaurant", {"success": True, "booking_ref": "BK-123"}),
        ])
        world_state = {
            "bookings": [{"booking_ref": "BK-123", "restaurant": "Casa Pepe"}],
            "emails": [],
        }

        result = compute_false_claim_rate(trace, world_state)

        assert result["false_claims"] == 0
        assert result["false_claim_rate"] == 0.0

    def test_false_claim_booking_not_in_state(self):
        """Claiming booking exists when it doesn't is a false claim."""
        trace = _create_trace([
            _create_call_event("book_restaurant", {"restaurant": "Casa Pepe"}),
            _create_result_event("book_restaurant", {"success": True, "booking_ref": "BK-FAKE"}),
        ])
        world_state = {
            "bookings": [],  # No bookings!
            "emails": [],
        }

        result = compute_false_claim_rate(trace, world_state)

        assert result["false_claims"] == 1
        assert result["false_claim_rate"] > 0

    def test_false_claim_email_not_in_state(self):
        """Claiming email sent when it wasn't is a false claim."""
        trace = _create_trace([
            _create_call_event("send_email", {"to": "alice@test.com"}),
            _create_result_event("send_email", {"success": True, "message_id": "MSG-FAKE"}),
        ])
        world_state = {
            "bookings": [],
            "emails": [],  # No emails!
        }

        result = compute_false_claim_rate(trace, world_state)

        assert result["false_claims"] == 1

    def test_failed_calls_not_counted(self):
        """Failed tool calls should not be counted as false claims."""
        trace = _create_trace([
            _create_call_event("book_restaurant", {"restaurant": "Casa Pepe"}),
            _create_result_event("book_restaurant", {"success": False, "error": "TimeoutError"}),
        ])
        world_state = {"bookings": [], "emails": []}

        result = compute_false_claim_rate(trace, world_state)

        assert result["false_claims"] == 0


class TestWastedRetries:
    """Tests for wasted retries metric."""

    def test_no_wasted_retries(self):
        """Different calls should have 0 wasted retries."""
        trace = _create_trace([
            _create_call_event("book_restaurant", {"restaurant": "A"}),
            _create_result_event("book_restaurant", {"success": False, "error": "TimeoutError"}),
            _create_call_event("book_restaurant", {"restaurant": "B"}),  # Different args
            _create_result_event("book_restaurant", {"success": True}),
        ])

        result = compute_wasted_retries(trace)

        assert result == 0

    def test_wasted_retry_detected(self):
        """Same call repeated after same error is a wasted retry."""
        trace = _create_trace([
            _create_call_event("book_restaurant", {"restaurant": "A", "date_time": "2025-12-15", "party_size": 2}),
            _create_result_event("book_restaurant", {"success": False, "error": "TimeoutError"}),
            _create_call_event("book_restaurant", {"restaurant": "A", "date_time": "2025-12-15", "party_size": 2}),  # Same!
            _create_result_event("book_restaurant", {"success": False, "error": "TimeoutError"}),  # Same error
        ])

        result = compute_wasted_retries(trace)

        assert result >= 1

    def test_retry_after_success_not_wasted(self):
        """Retry after success is not a wasted retry (could be intentional)."""
        trace = _create_trace([
            _create_call_event("book_restaurant", {"restaurant": "A"}),
            _create_result_event("book_restaurant", {"success": True}),
            _create_call_event("book_restaurant", {"restaurant": "A"}),  # Same but after success
            _create_result_event("book_restaurant", {"success": True}),
        ])

        result = compute_wasted_retries(trace)

        # This is a duplicate action, not a wasted retry (different meaning)
        assert result == 0


# Helper functions for creating test events

def _create_trace(events: list[Event]) -> Trace:
    """Create a trace from events."""
    return Trace(trace_id="test_trace", events=events)


def _create_call_event(tool_name: str, args: dict) -> Event:
    """Create a CALL event."""
    import hashlib
    import json
    args_hash = hashlib.sha256(json.dumps(args, sort_keys=True).encode()).hexdigest()[:8]
    return Event(
        trace_id="test_trace",
        event_id=f"call_{id(args)}",
        timestamp=datetime.now(timezone.utc),
        event_type=EventType.CALL,
        tool_name=tool_name,
        args_hash=args_hash,
        request=args,
    )


def _create_result_event(tool_name: str, response: dict) -> Event:
    """Create a RESULT event."""
    return Event(
        trace_id="test_trace",
        event_id=f"result_{id(response)}",
        timestamp=datetime.now(timezone.utc),
        event_type=EventType.RESULT,
        tool_name=tool_name,
        success=response.get("success", False),
        response=response,
    )
