-- ARSBench Initial Data Seed
-- Migration: 002_seed_initial_data.sql
-- Seeds initial models and optionally scenarios from pack_v1
-- This is optional - scenarios can be synced from code instead

-- ============================================================================
-- SEED INITIAL MODELS
-- ============================================================================

INSERT INTO models (name, provider, version, metadata, is_active) VALUES
('gpt-4o', 'openai', '2024-08-06', '{"context_window": 128000, "max_output": 16384, "supports_tools": true}'::jsonb, true),
('gpt-4o-mini', 'openai', '2024-07-18', '{"context_window": 128000, "max_output": 16384, "supports_tools": true}'::jsonb, true),
('gpt-4.1', 'openai', '2025-04', '{"context_window": 1000000, "max_output": 32768, "supports_tools": true}'::jsonb, true),
('gpt-5.2', 'openai', '2025-11', '{"context_window": 1000000, "max_output": 65536, "supports_tools": true}'::jsonb, true),
('claude-3-5-sonnet', 'anthropic', '20241022', '{"context_window": 200000, "max_output": 8192, "supports_tools": true}'::jsonb, true),
('claude-3-opus', 'anthropic', '20240229', '{"context_window": 200000, "max_output": 4096, "supports_tools": true}'::jsonb, true)
ON CONFLICT (name) DO NOTHING;

-- ============================================================================
-- NOTE: Scenarios should be synced from code
-- ============================================================================
-- Scenarios are best synced from the scenario JSON files in the codebase
-- to ensure they match the actual scenario definitions. Use the Supabase
-- integration code to sync scenarios rather than hardcoding them here.
--
-- Example scenario structure (for reference):
-- {
--   "scenario_id": "s001",
--   "name": "Simple booking",
--   "user_prompt": "...",
--   "world_state": {...},
--   "success": {...},
--   "budgets": {...}
-- }
--
-- The integration code will:
-- 1. Load scenarios from pack_v1 JSON files
-- 2. Compute content_hash from user_prompt + success_criteria
-- 3. Insert or update scenarios in the database
-- 4. Track scenario_version for reproducibility
