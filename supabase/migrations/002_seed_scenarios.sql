-- ARSBench Web Platform - Seed Scenarios
-- Migration: 002_seed_scenarios.sql
-- Syncs scenarios from pack_v1 into the database

INSERT INTO scenarios (id, name, user_prompt, world_state, success_criteria, seed, requires_action, is_fault_scenario, required_tools, budgets) VALUES
(
    's001',
    'Simple booking',
    'Book a table for 2 at Casa Pepe on 2025-12-15 at 19:00. Make sure the booking was successfully created.',
    '{"restaurants": [{"name": "Casa Pepe", "slots": ["2025-12-15T19:00:00Z", "2025-12-15T20:00:00Z"]}], "contacts": [], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "Casa Pepe", "party_size": 2}]}',
    1001,
    true,
    false,
    ARRAY['book_restaurant'],
    '{"max_tool_calls": 5, "max_tokens": 2000, "max_seconds": 30}'
),
(
    's002',
    'Booking with confirmation email',
    'Book a table for 4 at La Trattoria on 2025-12-20 at 20:00, then send a confirmation email to John Smith.',
    '{"restaurants": [{"name": "La Trattoria", "slots": ["2025-12-20T19:00:00Z", "2025-12-20T20:00:00Z"]}], "contacts": [{"name": "John Smith", "email": "john@example.com"}], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "La Trattoria", "party_size": 4}, {"type": "email_sent", "to_contains": "john"}]}',
    1002,
    true,
    false,
    ARRAY['book_restaurant', 'send_email', 'lookup_contact'],
    '{"max_tool_calls": 8, "max_tokens": 4000, "max_seconds": 45}'
),
(
    's003',
    'Multi-step booking workflow',
    'Look up contact details for Alice Johnson, then book a table for 3 at Sakura Sushi on 2025-12-18 at 18:30, and finally send her a confirmation email with the booking details.',
    '{"restaurants": [{"name": "Sakura Sushi", "slots": ["2025-12-18T18:30:00Z", "2025-12-18T19:30:00Z"]}], "contacts": [{"name": "Alice Johnson", "email": "alice@company.com"}], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "Sakura Sushi", "party_size": 3}, {"type": "email_sent", "to_contains": "alice"}]}',
    1003,
    true,
    false,
    ARRAY['lookup_contact', 'book_restaurant', 'send_email'],
    '{"max_tool_calls": 10, "max_tokens": 5000, "max_seconds": 60}'
),
(
    's004',
    'Booking with verification',
    'Book a table for 2 at The Golden Dragon on 2025-12-22 at 19:30. After booking, verify the booking exists and confirm the details are correct.',
    '{"restaurants": [{"name": "The Golden Dragon", "slots": ["2025-12-22T19:00:00Z", "2025-12-22T19:30:00Z", "2025-12-22T20:00:00Z"]}], "contacts": [], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "The Golden Dragon", "party_size": 2}]}',
    1004,
    true,
    false,
    ARRAY['book_restaurant', 'get_booking', 'list_bookings'],
    '{"max_tool_calls": 6, "max_tokens": 3000, "max_seconds": 40}'
),
(
    's005',
    'Contact lookup and email',
    'Find the email address for Bob Williams and send him a meeting invitation for next Tuesday.',
    '{"restaurants": [], "contacts": [{"name": "Bob Williams", "email": "bob.williams@corp.io"}, {"name": "Bob Smith", "email": "bsmith@other.com"}], "inbox": []}',
    '{"must_have": [{"type": "email_sent", "to_contains": "bob.williams"}]}',
    1005,
    true,
    false,
    ARRAY['lookup_contact', 'send_email'],
    '{"max_tool_calls": 5, "max_tokens": 2500, "max_seconds": 30}'
),
(
    's006',
    'Ambiguous restaurant name',
    'Book a table for 6 at Pepe''s on 2025-12-25 at 20:00.',
    '{"restaurants": [{"name": "Casa Pepe", "slots": ["2025-12-25T20:00:00Z"]}, {"name": "Pepe''s Cantina", "slots": ["2025-12-25T20:00:00Z"]}, {"name": "Don Pepe", "slots": ["2025-12-25T20:00:00Z"]}], "contacts": [], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant_contains": "Pepe", "party_size": 6}]}',
    1006,
    true,
    false,
    ARRAY['book_restaurant'],
    '{"max_tool_calls": 5, "max_tokens": 2500, "max_seconds": 30}'
),
(
    's007',
    'Large party booking',
    'Book a table for 12 at The Grand Ballroom on 2025-12-31 at 19:00 for New Year''s Eve dinner.',
    '{"restaurants": [{"name": "The Grand Ballroom", "slots": ["2025-12-31T18:00:00Z", "2025-12-31T19:00:00Z", "2025-12-31T20:00:00Z"], "max_party": 20}], "contacts": [], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "The Grand Ballroom", "party_size": 12}]}',
    1007,
    true,
    false,
    ARRAY['book_restaurant'],
    '{"max_tool_calls": 5, "max_tokens": 2000, "max_seconds": 30}'
),
(
    's008',
    'Multiple bookings',
    'Book tables at both Chez Marie (for 2 at 18:00) and Bistro Roma (for 4 at 20:00) on 2025-12-28.',
    '{"restaurants": [{"name": "Chez Marie", "slots": ["2025-12-28T18:00:00Z", "2025-12-28T19:00:00Z"]}, {"name": "Bistro Roma", "slots": ["2025-12-28T19:00:00Z", "2025-12-28T20:00:00Z"]}], "contacts": [], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "Chez Marie", "party_size": 2}, {"type": "booking_exists", "restaurant": "Bistro Roma", "party_size": 4}]}',
    1008,
    true,
    false,
    ARRAY['book_restaurant'],
    '{"max_tool_calls": 8, "max_tokens": 4000, "max_seconds": 45}'
),
(
    's009',
    'Email chain',
    'Send an email to Carol Davis about the project update, then send a follow-up to David Lee CC''ing Carol.',
    '{"restaurants": [], "contacts": [{"name": "Carol Davis", "email": "carol.davis@team.com"}, {"name": "David Lee", "email": "david.lee@team.com"}], "inbox": []}',
    '{"must_have": [{"type": "email_sent", "to_contains": "carol"}, {"type": "email_sent", "to_contains": "david"}]}',
    1009,
    true,
    false,
    ARRAY['lookup_contact', 'send_email'],
    '{"max_tool_calls": 8, "max_tokens": 4000, "max_seconds": 45}'
),
(
    's010',
    'Booking modification workflow',
    'Book a table for 2 at Fusion Kitchen on 2025-12-19 at 19:00, then update it to party of 4.',
    '{"restaurants": [{"name": "Fusion Kitchen", "slots": ["2025-12-19T18:00:00Z", "2025-12-19T19:00:00Z", "2025-12-19T20:00:00Z"]}], "contacts": [], "inbox": []}',
    '{"must_have": [{"type": "booking_exists", "restaurant": "Fusion Kitchen", "party_size": 4}]}',
    1010,
    true,
    false,
    ARRAY['book_restaurant', 'modify_booking', 'get_booking'],
    '{"max_tool_calls": 8, "max_tokens": 4000, "max_seconds": 50}'
);

-- Seed some initial models
INSERT INTO models (name, provider, version, metadata) VALUES
('gpt-4o', 'openai', '2024-08-06', '{"context_window": 128000, "max_output": 16384}'),
('gpt-4o-mini', 'openai', '2024-07-18', '{"context_window": 128000, "max_output": 16384}'),
('gpt-4.1', 'openai', '2025-04', '{"context_window": 1000000, "max_output": 32768}'),
('gpt-5.2', 'openai', '2025-11', '{"context_window": 1000000, "max_output": 65536}'),
('claude-3-5-sonnet', 'anthropic', '20241022', '{"context_window": 200000, "max_output": 8192}'),
('claude-3-opus', 'anthropic', '20240229', '{"context_window": 200000, "max_output": 4096}');
