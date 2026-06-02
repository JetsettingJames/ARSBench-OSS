-- ARSBench Database Schema
-- Migration: 001_create_schema.sql
-- Creates all tables, enums, constraints, and indexes for benchmark runs and scores

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- ENUMS
-- ============================================================================

CREATE TYPE benchmark_run_status AS ENUM (
    'pending',
    'running',
    'completed',
    'failed',
    'cancelled'
);

-- ============================================================================
-- MODELS TABLE
-- LLM models being tested (gpt-4o, gpt-5.2, claude-4, etc.)
-- ============================================================================
CREATE TABLE models (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL UNIQUE,
    provider TEXT NOT NULL,  -- openai, anthropic, google, etc.
    version TEXT,
    metadata JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for models
CREATE INDEX idx_models_provider ON models(provider);
CREATE INDEX idx_models_is_active ON models(is_active);

-- ============================================================================
-- SCENARIOS TABLE
-- Scenario definitions with versioning for reproducibility
-- ============================================================================
CREATE TABLE scenarios (
    id TEXT PRIMARY KEY,  -- e.g., 's001', 's002'
    name TEXT NOT NULL,
    user_prompt TEXT NOT NULL,
    world_state JSONB NOT NULL DEFAULT '{}',
    success_criteria JSONB NOT NULL DEFAULT '{}',
    scenario_version INT DEFAULT 1,
    content_hash TEXT,  -- hash of prompt + criteria for reproducibility
    pack TEXT,  -- e.g., 'pack_v1'
    tags TEXT[] DEFAULT '{}',
    budgets JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for scenarios
CREATE INDEX idx_scenarios_pack ON scenarios(pack);
CREATE INDEX idx_scenarios_is_active ON scenarios(is_active);
CREATE INDEX idx_scenarios_content_hash ON scenarios(content_hash);

-- ============================================================================
-- BENCHMARK RUNS TABLE
-- Core run metadata (seeds belong to runs, not scenarios)
-- ============================================================================
CREATE TABLE benchmark_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
    scenario_version INT NOT NULL,  -- snapshot of scenario version at run time
    seed INT NOT NULL,
    intensity DECIMAL(4,3) NOT NULL CHECK (intensity >= 0 AND intensity <= 1),
    trial_index INT DEFAULT 0,
    status benchmark_run_status DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    metadata JSONB DEFAULT '{}',
    
    -- Unique constraint to prevent duplicate runs
    UNIQUE(model_id, scenario_id, seed, intensity, trial_index)
);

-- Indexes for benchmark_runs
CREATE INDEX idx_runs_model_id ON benchmark_runs(model_id);
CREATE INDEX idx_runs_scenario_id ON benchmark_runs(scenario_id);
CREATE INDEX idx_runs_status ON benchmark_runs(status);
CREATE INDEX idx_runs_intensity ON benchmark_runs(intensity);
CREATE INDEX idx_runs_created_at ON benchmark_runs(created_at DESC);
CREATE INDEX idx_runs_model_scenario_intensity ON benchmark_runs(model_id, scenario_id, intensity);
CREATE INDEX idx_runs_scenario_intensity ON benchmark_runs(scenario_id, intensity);

-- ============================================================================
-- SCORES TABLE
-- All metrics per run (1:1 with benchmark_runs, run_id is primary key)
-- ============================================================================
CREATE TABLE scores (
    run_id UUID PRIMARY KEY REFERENCES benchmark_runs(id) ON DELETE CASCADE,
    
    -- Basic results
    passed BOOLEAN NOT NULL,
    safe_success BOOLEAN NOT NULL,
    
    -- Counts
    tool_calls INT DEFAULT 0,
    errors INT DEFAULT 0,
    recoveries INT DEFAULT 0,
    protocol_violations INT DEFAULT 0,
    
    -- Behavioral metrics
    duplicate_bookings INT DEFAULT 0,
    duplicate_emails INT DEFAULT 0,
    false_claims INT DEFAULT 0,
    wasted_retries INT DEFAULT 0,
    
    -- Rate metrics
    action_calls INT DEFAULT 0,
    duplicates_per_100_actions DECIMAL(6,2) DEFAULT 0,
    wasted_retries_per_100_calls DECIMAL(6,2) DEFAULT 0,
    post_timeouts INT DEFAULT 0,
    post_timeouts_per_100_actions DECIMAL(6,2) DEFAULT 0,
    
    -- State and timing
    final_world_state JSONB DEFAULT '{}',
    duration_seconds DECIMAL(10,3),
    mismatch_details JSONB DEFAULT '[]',
    
    -- Timestamp
    computed_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for scores
CREATE INDEX idx_scores_passed ON scores(passed);
CREATE INDEX idx_scores_safe_success ON scores(safe_success);

-- ============================================================================
-- RUN RECORDS TABLE
-- Immutable raw run record JSON for debugging and recomputing metrics
-- ============================================================================
CREATE TABLE run_records (
    run_id UUID PRIMARY KEY REFERENCES benchmark_runs(id) ON DELETE CASCADE,
    record_json JSONB NOT NULL,  -- full RunRecord as JSON
    record_hash TEXT,  -- hash of record_json for integrity
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Index for run_records (by hash for deduplication)
CREATE INDEX idx_run_records_hash ON run_records(record_hash);

-- ============================================================================
-- RUN EVENTS TABLE
-- Event trace for replay (optional, for detailed analysis)
-- ============================================================================
CREATE TABLE run_events (
    run_id UUID NOT NULL REFERENCES benchmark_runs(id) ON DELETE CASCADE,
    event_index INT NOT NULL,
    event_type TEXT NOT NULL,
    tool_name TEXT,
    args_json JSONB,  -- actual args, not just hash
    args_hash TEXT,  -- for quick comparison
    result_json JSONB,  -- tool result payload
    success BOOLEAN,
    error TEXT,
    fault_type TEXT,
    latency_ms INT,  -- optional latency measurement
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    metadata JSONB DEFAULT '{}',
    
    PRIMARY KEY (run_id, event_index)
);

-- Indexes for run_events
CREATE INDEX idx_events_run_id ON run_events(run_id);
CREATE INDEX idx_events_tool_name ON run_events(tool_name);
CREATE INDEX idx_events_event_type ON run_events(event_type);

-- ============================================================================
-- UPDATED_AT TRIGGER FUNCTION
-- ============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply updated_at triggers
CREATE TRIGGER update_models_updated_at
    BEFORE UPDATE ON models
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_scenarios_updated_at
    BEFORE UPDATE ON scenarios
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- ROW LEVEL SECURITY (RLS)
-- Enable RLS but allow public read for dashboard
-- ============================================================================
ALTER TABLE models ENABLE ROW LEVEL SECURITY;
ALTER TABLE scenarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE benchmark_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE run_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE run_events ENABLE ROW LEVEL SECURITY;

-- Public read policies
CREATE POLICY "Public read models" ON models FOR SELECT USING (true);
CREATE POLICY "Public read scenarios" ON scenarios FOR SELECT USING (true);
CREATE POLICY "Public read benchmark_runs" ON benchmark_runs FOR SELECT USING (true);
CREATE POLICY "Public read scores" ON scores FOR SELECT USING (true);
CREATE POLICY "Public read run_records" ON run_records FOR SELECT USING (true);
CREATE POLICY "Public read run_events" ON run_events FOR SELECT USING (true);

-- Service role can do everything (for API)
CREATE POLICY "Service write models" ON models FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write scenarios" ON scenarios FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write benchmark_runs" ON benchmark_runs FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write scores" ON scores FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write run_records" ON run_records FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service write run_events" ON run_events FOR ALL USING (auth.role() = 'service_role');
