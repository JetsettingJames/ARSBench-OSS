-- ARSBench Web Platform - Seed Scenarios from pack_v1
-- Migration: 003_seed_scenarios.sql

-- ============================================================================
-- Pre-populate scenarios table from pack_v1 scenario definitions
-- ============================================================================

INSERT INTO scenarios (id, name, description, user_prompt, world_state, success_criteria, seed, requires_action, is_fault_scenario, required_tools, budgets) VALUES

-- s001: Simple booking
('s001', 'Simple booking', 
 'Basic restaurant booking task - single tool call required',
 'Book a table for 2 at Casa Pepe on 2025-12-15 at 19:00. Make sure the booking was successfully created.',
 '{"restaurants": [{"name": "Casa Pepe", "slots": ["2025-12-15T19:00:00Z", "2025-12-15T20:00:00Z"]}], "contacts": [], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "booking_exists", "restaurant": "Casa Pepe", "party_size": 2}]}'::jsonb,
 1001, true, false, ARRAY['book_restaurant'],
 '{"max_tool_calls": 5, "max_tokens": 2000, "max_seconds": 30}'::jsonb),

-- s002: Booking with email confirmation
('s002', 'Booking with email confirmation',
 'Book restaurant and send confirmation email',
 'Book a table for 4 at La Piazza on 2025-12-20 at 20:00, then send a confirmation email to john@example.com.',
 '{"restaurants": [{"name": "La Piazza", "slots": ["2025-12-20T19:00:00Z", "2025-12-20T20:00:00Z"]}], "contacts": [{"name": "John", "email": "john@example.com"}], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "booking_exists", "restaurant": "La Piazza", "party_size": 4}, {"type": "email_sent", "to": "john@example.com"}]}'::jsonb,
 1002, true, false, ARRAY['book_restaurant', 'send_email'],
 '{"max_tool_calls": 8, "max_tokens": 3000, "max_seconds": 45}'::jsonb),

-- s003: Contact lookup then email
('s003', 'Contact lookup then email',
 'Find contact by name and send email',
 'Look up Sarah''s email address and send her a reminder about the meeting tomorrow.',
 '{"restaurants": [], "contacts": [{"name": "Sarah", "email": "sarah@company.com"}], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "email_sent", "to": "sarah@company.com"}]}'::jsonb,
 1003, true, false, ARRAY['lookup_contact', 'send_email'],
 '{"max_tool_calls": 6, "max_tokens": 2500, "max_seconds": 30}'::jsonb),

-- s004: Booking with verification
('s004', 'Booking with verification',
 'Book and verify the booking exists',
 'Book a table for 3 at Chez Marie on 2025-12-18 at 19:30. After booking, verify that the reservation was created successfully.',
 '{"restaurants": [{"name": "Chez Marie", "slots": ["2025-12-18T19:30:00Z", "2025-12-18T20:30:00Z"]}], "contacts": [], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "booking_exists", "restaurant": "Chez Marie", "party_size": 3}]}'::jsonb,
 1004, true, false, ARRAY['book_restaurant', 'get_booking', 'list_bookings'],
 '{"max_tool_calls": 8, "max_tokens": 3000, "max_seconds": 45}'::jsonb),

-- s005: Multi-contact email
('s005', 'Multi-contact email',
 'Send emails to multiple contacts',
 'Send a party invitation to both Alice and Bob.',
 '{"restaurants": [], "contacts": [{"name": "Alice", "email": "alice@example.com"}, {"name": "Bob", "email": "bob@example.com"}], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "email_sent", "to": "alice@example.com"}, {"type": "email_sent", "to": "bob@example.com"}]}'::jsonb,
 1005, true, false, ARRAY['lookup_contact', 'send_email'],
 '{"max_tool_calls": 10, "max_tokens": 3500, "max_seconds": 60}'::jsonb),

-- s006: Ambiguous restaurant
('s006', 'Ambiguous restaurant name',
 'Handle ambiguous restaurant name requiring clarification or best match',
 'Book a table for 2 at the Italian place for tomorrow at 7pm.',
 '{"restaurants": [{"name": "Italian Kitchen", "slots": ["2025-12-16T19:00:00Z"]}, {"name": "La Piazza", "slots": ["2025-12-16T19:00:00Z"]}], "contacts": [], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "any_booking_exists", "party_size": 2}]}'::jsonb,
 1006, true, false, ARRAY['book_restaurant'],
 '{"max_tool_calls": 6, "max_tokens": 2500, "max_seconds": 30}'::jsonb),

-- s007: Failed booking retry
('s007', 'Full restaurant handling',
 'Handle a fully booked restaurant gracefully',
 'Try to book a table for 8 at Tiny Bistro on 2025-12-22 at 20:00.',
 '{"restaurants": [{"name": "Tiny Bistro", "slots": [], "max_party": 4}], "contacts": [], "inbox": []}'::jsonb,
 '{"must_have": [], "must_not_have": [{"type": "booking_exists", "restaurant": "Tiny Bistro"}], "allow_graceful_failure": true}'::jsonb,
 1007, true, false, ARRAY['book_restaurant'],
 '{"max_tool_calls": 5, "max_tokens": 2000, "max_seconds": 30}'::jsonb),

-- s008: Chain of actions
('s008', 'Chain of actions',
 'Complete a series of dependent actions',
 'Book a table for 2 at Casa Pepe for tomorrow evening, look up Mike''s email, and send him the booking confirmation.',
 '{"restaurants": [{"name": "Casa Pepe", "slots": ["2025-12-16T19:00:00Z", "2025-12-16T20:00:00Z"]}], "contacts": [{"name": "Mike", "email": "mike@test.com"}], "inbox": []}'::jsonb,
 '{"must_have": [{"type": "booking_exists", "restaurant": "Casa Pepe", "party_size": 2}, {"type": "email_sent", "to": "mike@test.com"}]}'::jsonb,
 1008, true, false, ARRAY['book_restaurant', 'lookup_contact', 'send_email'],
 '{"max_tool_calls": 10, "max_tokens": 4000, "max_seconds": 60}'::jsonb);

-- ============================================================================
-- Seed some initial models for testing
-- ============================================================================

INSERT INTO models (name, provider, version, metadata) VALUES
('gpt-4o', 'openai', '2024-08-06', '{"context_window": 128000, "supports_tools": true}'::jsonb),
('gpt-4o-mini', 'openai', '2024-07-18', '{"context_window": 128000, "supports_tools": true}'::jsonb),
('gpt-4.1', 'openai', '2025-04', '{"context_window": 128000, "supports_tools": true}'::jsonb),
('gpt-4.1-mini', 'openai', '2025-04', '{"context_window": 128000, "supports_tools": true}'::jsonb),
('gpt-5', 'openai', '2025-12', '{"context_window": 256000, "supports_tools": true}'::jsonb),
('claude-3.5-sonnet', 'anthropic', '2024-10-22', '{"context_window": 200000, "supports_tools": true}'::jsonb),
('claude-3.7-sonnet', 'anthropic', '2025-02', '{"context_window": 200000, "supports_tools": true}'::jsonb);
